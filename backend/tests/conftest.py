# backend/tests/conftest.py
"""Shared fixtures.

Authentication tests exercise the REAL Clerk SDK verification path: tokens are signed with a
locally generated RSA key and the matching public key is supplied as CLERK_JWT_KEY. No network,
Clerk account, or LLM is needed.

API tests build the app with an in-memory SQLite database and an injected job runner
(inline: jobs run immediately; manual: tests decide when jobs run).
"""

import os

# Must be set before importing the app so module-level create_app() uses test settings.
os.environ["APP_ENV"] = "test"
os.environ["LOG_LEVEL"] = "WARNING"

import time  # noqa: E402
import uuid  # noqa: E402
from contextlib import ExitStack  # noqa: E402
from functools import partial  # noqa: E402

import jwt  # noqa: E402
import pytest  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import rsa  # noqa: E402
from cryptography.hazmat.primitives.serialization import (  # noqa: E402
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, event  # noqa: E402
from sqlalchemy.exc import OperationalError  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app import models as _models  # noqa: E402,F401  (registers tables on Base.metadata)
from app.core.config import Settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.ingestion.pipeline import process_document  # noqa: E402
from app.ingestion.runner import InlineJobRunner  # noqa: E402
from app.main import create_app  # noqa: E402
from app.retrieval.faiss_store import CollectionIndexStore  # noqa: E402

TEST_ISSUER = "https://test-instance.clerk.accounts.dev"
TEST_AZP = "http://localhost:3000"


class FakeSession:
    """Stands in for a DB session in readiness tests."""

    def __init__(self, fail: bool = False) -> None:
        self.fail = fail

    def execute(self, *_args, **_kwargs):
        if self.fail:
            raise OperationalError("SELECT 1", {}, Exception("secret-host-details"))
        return None


class ManualJobRunner:
    """Collects queued document IDs. Tests decide when (or whether) they are processed."""

    def __init__(self, process) -> None:
        self._process = process
        self.queued: list[uuid.UUID] = []

    def submit(self, document_id: uuid.UUID) -> None:
        self.queued.append(document_id)

    def run_all(self) -> None:
        jobs, self.queued = self.queued, []
        for document_id in jobs:
            self._process(document_id)

    def shutdown(self) -> None:
        return None


@pytest.fixture(scope="session")
def rsa_keys() -> dict[str, dict[str, str]]:
    """Two RSA key pairs: 'primary' (trusted by the app) and 'other' (an attacker's)."""
    keys: dict[str, dict[str, str]] = {}
    for name in ("primary", "other"):
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        keys[name] = {
            "private": private.private_bytes(
                Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()
            ).decode(),
            "public": private.public_key()
            .public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)
            .decode(),
        }
    return keys


class TokenFactory:
    """Mints Clerk-shaped session tokens for tests."""

    def __init__(self, keys: dict[str, dict[str, str]]) -> None:
        self._keys = keys

    def _payload(self, sub, expires_in, issuer, azp, omit) -> dict:
        now = int(time.time())
        exp = now + expires_in
        iat = min(now, exp) - 60
        payload = {
            "sub": sub,
            "sid": "sess_test",
            "iss": issuer,
            "azp": azp,
            "iat": iat,
            "nbf": iat,
            "exp": exp,
        }
        for key in omit:
            payload.pop(key, None)
        return payload

    def make(
        self,
        sub: str = "user_test_1",
        *,
        expires_in: int = 60,
        issuer: str = TEST_ISSUER,
        azp: str = TEST_AZP,
        signer: str = "primary",
        omit: tuple[str, ...] = (),
    ) -> str:
        payload = self._payload(sub, expires_in, issuer, azp, omit)
        return jwt.encode(
            payload, self._keys[signer]["private"], algorithm="RS256", headers={"kid": "test-key"}
        )

    def make_unsigned(self, sub: str = "user_test_1") -> str:
        """A token with alg=none and no signature."""
        payload = self._payload(sub, 60, TEST_ISSUER, TEST_AZP, ())
        return jwt.encode(payload, None, algorithm="none")


@pytest.fixture
def tokens(rsa_keys) -> TokenFactory:
    return TokenFactory(rsa_keys)


def make_settings(tmp_path, rsa_keys, **overrides) -> Settings:
    values = {
        "app_env": "test",
        "storage_dir": tmp_path / "storage",
        "faiss_dir": tmp_path / "faiss",
        "log_level": "WARNING",
        "embedding_model": "",
        "clerk_secret_key": "sk_test_dummy_not_a_real_key",
        "clerk_jwt_key": rsa_keys["primary"]["public"],
        "clerk_authorized_parties": TEST_AZP,
        "clerk_issuer": TEST_ISSUER,
        
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def settings(tmp_path, rsa_keys) -> Settings:
    return make_settings(tmp_path, rsa_keys)


@pytest.fixture
def session_factory():
    """In-memory SQLite shared across threads (TestClient runs the app in another thread)."""
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, expire_on_commit=False)
    engine.dispose()



@pytest.fixture
def client_factory(tmp_path, rsa_keys, session_factory):
    """Build apps with custom settings.

    inline=False gives a ManualJobRunner (app.state.job_runner).
    embedder=... turns on embedding and search (default: retrieval off).
    """
    stack = ExitStack()

    def build(
    *,
    inline: bool = True,
    embedder=None,
    llm=None,
    **overrides,
) -> TestClient:
        app_settings = make_settings(tmp_path, rsa_keys, **overrides)
        index_store = CollectionIndexStore(app_settings.faiss_dir)
        process = partial(
            process_document,
            session_factory=session_factory,
            settings=app_settings,
            embedder=embedder,
            index_store=index_store,
        )
        runner = InlineJobRunner(process) if inline else ManualJobRunner(process)
        application = create_app(
            app_settings,
            session_factory=session_factory,
            job_runner=runner,
            embedder=embedder,
            index_store=index_store,
            llm=llm,
        )
        return stack.enter_context(TestClient(application))  # runs the app lifespan

    yield build
    stack.close()


@pytest.fixture
def client(client_factory) -> TestClient:
    return client_factory()


@pytest.fixture
def alice(tokens) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens.make('user_alice')}"}


@pytest.fixture
def bob(tokens) -> dict[str, str]:
    return {"Authorization": f"Bearer {tokens.make('user_bob')}"}
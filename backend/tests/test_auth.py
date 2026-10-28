# backend/tests/test_auth.py
"""Authentication behaviour through the real Clerk SDK verification path.

Tokens are signed with a locally generated RSA key (see conftest). Tests that depend on the SDK's
choice of rejection reason accept either 'token_expired' or 'invalid_token' because that detail
belongs to the SDK; the 401 status and secrecy of details are what we guarantee.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.api.dependencies import get_db_session
from app.core.config import Settings
from app.main import create_app
from app.models import User

ME = "/api/v1/me"


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def assert_unauthorized(response, codes=("invalid_token",)):
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"
    error = response.json()["error"]
    assert error["code"] in codes
    assert error["request_id"] == response.headers["X-Request-ID"]


def user_count(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(User))


# ---- Missing / malformed credentials ----


def test_missing_credentials_rejected(client):
    assert_unauthorized(client.get(ME), codes=("authentication_required",))


@pytest.mark.parametrize(
    "header",
    ["Basic dXNlcjpwYXNz", "Bearer", "Bearer ", "token abc.def.ghi", "abc.def.ghi"],
)
def test_malformed_authorization_header_rejected(client, header):
    response = client.get(ME, headers={"Authorization": header})
    assert response.status_code == 401


@pytest.mark.parametrize("token", ["notajwt", "a.b", "a.b.c", "eyJhbGciOiJSUzI1NiJ9.e30.c2ln"])
def test_garbage_tokens_rejected(client, token):
    assert_unauthorized(client.get(ME, headers=bearer(token)))


def test_oversized_token_rejected(client):
    token = "a" * 9000 + ".b.c"
    assert_unauthorized(client.get(ME, headers=bearer(token)))


def test_token_in_query_string_is_ignored(client, tokens):
    response = client.get(ME, params={"token": tokens.make()})
    assert_unauthorized(response, codes=("authentication_required",))


# ---- Verification: signature, expiry, issuer, authorized party ----


def test_valid_token_returns_user_and_creates_row_once(client, tokens, session_factory):
    headers = bearer(tokens.make("user_alice"))
    first = client.get(ME, headers=headers)
    second = client.get(ME, headers=headers)

    assert first.status_code == 200
    body = first.json()
    assert body["clerk_user_id"] == "user_alice"
    assert second.json()["id"] == body["id"]
    assert user_count(session_factory) == 1


def test_different_users_get_different_identities(client, tokens, session_factory):
    alice = client.get(ME, headers=bearer(tokens.make("user_alice"))).json()
    bob = client.get(ME, headers=bearer(tokens.make("user_bob"))).json()
    assert alice["id"] != bob["id"]
    assert user_count(session_factory) == 2


def test_expired_token_rejected(client, tokens, session_factory):
    response = client.get(ME, headers=bearer(tokens.make(expires_in=-120)))
    assert_unauthorized(response, codes=("token_expired", "invalid_token"))
    assert user_count(session_factory) == 0


def test_token_signed_with_untrusted_key_rejected(client, tokens, session_factory):
    response = client.get(ME, headers=bearer(tokens.make(signer="other")))
    assert_unauthorized(response)
    assert user_count(session_factory) == 0


def test_unsigned_token_rejected(client, tokens, session_factory):
    response = client.get(ME, headers=bearer(tokens.make_unsigned()))
    assert_unauthorized(response)
    assert user_count(session_factory) == 0


def test_unauthorized_party_rejected(client, tokens):
    response = client.get(ME, headers=bearer(tokens.make(azp="https://evil.example.com")))
    assert_unauthorized(response)


def test_wrong_issuer_rejected(client, tokens):
    response = client.get(ME, headers=bearer(tokens.make(issuer="https://other.clerk.accounts.dev")))
    assert_unauthorized(response)


def test_missing_subject_rejected(client, tokens):
    response = client.get(ME, headers=bearer(tokens.make(omit=("sub",))))
    assert_unauthorized(response)


# ---- Identity comes only from verified claims ----


def test_client_supplied_user_ids_are_ignored(client, tokens):
    response = client.get(
        ME,
        headers={**bearer(tokens.make("user_alice")), "X-User-Id": "user_bob"},
        params={"user_id": "user_bob", "clerk_user_id": "user_bob"},
    )
    assert response.status_code == 200
    assert response.json()["clerk_user_id"] == "user_alice"


# ---- Safe errors ----


def test_error_responses_never_echo_the_token(client, tokens):
    token = tokens.make(signer="other")
    response = client.get(ME, headers=bearer(token))
    assert token not in response.text
    assert "traceback" not in response.text.lower()


# ---- Fail closed when auth is not configured ----


def test_unconfigured_auth_fails_closed(tmp_path, session_factory, monkeypatch):
    for key in ("CLERK_SECRET_KEY", "CLERK_JWT_KEY", "CLERK_AUTHORIZED_PARTIES", "CLERK_ISSUER"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings(
        _env_file=None,
        app_env="test",
        storage_dir=tmp_path / "storage",
        faiss_dir=tmp_path / "faiss",
        log_level="WARNING",
        clerk_secret_key=None,
        clerk_jwt_key=None,
        clerk_authorized_parties="",
        clerk_issuer=None,
    )
    application = create_app(settings)

    def _session_override():
        with session_factory() as session:
            yield session

    application.dependency_overrides[get_db_session] = _session_override

    with TestClient(application) as unconfigured:
        response = unconfigured.get(ME, headers=bearer("abc.def.ghi"))
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "auth_not_configured"
        # Missing credentials is still a plain 401, and health endpoints stay public.
        assert unconfigured.get(ME).status_code == 401
        assert unconfigured.get("/health/live").status_code == 200
    assert user_count(session_factory) == 0


# ---- Swagger UI ----


def test_openapi_declares_bearer_security_scheme(client):
    schemes = client.get("/openapi.json").json()["components"]["securitySchemes"]
    assert any(scheme.get("scheme") == "bearer" for scheme in schemes.values())
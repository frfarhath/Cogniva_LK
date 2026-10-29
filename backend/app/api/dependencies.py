# backend/app/api/dependencies.py
"""Shared FastAPI dependencies, including authenticated-user resolution."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.clerk import AuthenticationError, ClerkVerifier
from app.core.config import Settings
from app.embeddings.base import Embedder
from app.ingestion.runner import JobRunner
from app.llm.base import LLMClient
from app.models import User
from app.retrieval.faiss_store import CollectionIndexStore
from app.services.users import get_or_create_user
from app.storage.files import DocumentStorage

# auto_error=False so we return our own error envelope. This also adds the
# "Authorize" button to Swagger UI for routes that depend on it.
http_bearer = HTTPBearer(
    auto_error=False,
    bearerFormat="JWT",
    description="Clerk session token (paste the token only, without 'Bearer '). "
    "Tokens expire after about 60 seconds.",
)


def get_app_settings(request: Request) -> Settings:
    """Settings the app was created with (makes tests independent of global state)."""
    return request.app.state.settings


def get_db_session(request: Request) -> Iterator[Session]:
    """One session per request. Services commit explicitly; uncommitted work is rolled back."""
    with request.app.state.session_factory() as session:
        yield session


def get_clerk_verifier(request: Request) -> ClerkVerifier:
    return request.app.state.clerk_verifier


def get_storage(request: Request) -> DocumentStorage:
    return request.app.state.storage


def get_job_runner(request: Request) -> JobRunner:
    return request.app.state.job_runner

def get_embedder(request: Request) -> Embedder | None:
    """The configured embedder, or None when EMBEDDING_MODEL is blank."""
    return request.app.state.embedder

def get_index_store(request: Request) -> CollectionIndexStore:
    return request.app.state.index_store

def get_llm(request: Request) -> LLMClient | None:
    return request.app.state.llm




DbSession = Annotated[Session, Depends(get_db_session)]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
StorageDep = Annotated[DocumentStorage, Depends(get_storage)]
RunnerDep = Annotated[JobRunner, Depends(get_job_runner)]

EmbedderDep = Annotated[Embedder | None, Depends(get_embedder)]
IndexStoreDep = Annotated[CollectionIndexStore, Depends(get_index_store)]
LLMDep = Annotated[LLMClient | None, Depends(get_llm)]

def get_current_user(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(http_bearer)],
    verifier: Annotated[ClerkVerifier, Depends(get_clerk_verifier)],
    db: DbSession,
) -> User:
    """Resolve the caller from a verified Clerk token. Never trusts client-supplied user IDs."""
    if credentials is None:
        raise AuthenticationError("authentication_required")
    principal = verifier.verify(request, credentials.credentials)
    return get_or_create_user(db, principal.clerk_user_id)


CurrentUser = Annotated[User, Depends(get_current_user)]


@dataclass(frozen=True, slots=True)
class Pagination:
    limit: int
    offset: int


def get_pagination(
    limit: Annotated[int, Query(ge=1, le=100, description="Items per page.")] = 20,
    offset: Annotated[int, Query(ge=0, le=1_000_000, description="Items to skip.")] = 0,
) -> Pagination:
    return Pagination(limit=limit, offset=offset)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]
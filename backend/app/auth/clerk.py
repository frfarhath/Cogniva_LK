# backend/app/auth/clerk.py
"""Clerk session-token verification.

This is the only module that imports the Clerk SDK. The rest of the application depends on
AuthenticatedPrincipal, so SDK types never leak into routes or services.

Security rules enforced here:
  * Only session tokens are accepted (accepts_token=["session_token"]).
  * authorized_parties (the azp allow-list) must be configured.
  * Our own checks run on top of the SDK: token shape and size, a usable `sub`,
    the configured issuer, and a valid `exp`.
  * The token is never logged. Clients only see a small set of generic error codes;
    the precise SDK rejection reason is logged server-side.
"""

import logging
import re
import time
from dataclasses import dataclass
from typing import Any

from clerk_backend_api import AuthenticateRequestOptions, authenticate_request
from starlette.requests import Request

from app.core.config import Settings
from app.core.errors import AppError, ServiceUnavailableError

logger = logging.getLogger(__name__)

MAX_TOKEN_LENGTH = 8192
# Three base64url segments; the signature segment may be empty (rejected later by the SDK).
_JWT_SHAPE = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")

_MESSAGES = {
    "authentication_required": "Authentication required. Provide a Bearer session token.",
    "token_expired": "The session token has expired. Obtain a fresh token and retry.",
    "invalid_token": "The session token is invalid.",
}


class AuthenticationError(AppError):
    """401 with a WWW-Authenticate header. The code is one of _MESSAGES' keys."""

    status_code = 401
    code = "authentication_required"
    default_message = _MESSAGES["authentication_required"]

    def __init__(self, code: str = "authentication_required") -> None:
        super().__init__(_MESSAGES[code], headers={"WWW-Authenticate": "Bearer"})
        self.code = code


class AuthNotConfiguredError(ServiceUnavailableError):
    code = "auth_not_configured"
    default_message = "Authentication is not configured on the server."


class AuthServiceError(ServiceUnavailableError):
    code = "auth_unavailable"
    default_message = "Authentication could not be verified right now. Try again shortly."


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    """Identity taken only from verified token claims."""

    clerk_user_id: str
    session_id: str | None = None


def _reveal(secret: Any) -> str | None:
    return secret.get_secret_value() if secret is not None else None


class ClerkVerifier:
    """Verifies a Clerk session token. Construct once per application."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._options: AuthenticateRequestOptions | None = None

    def _get_options(self) -> AuthenticateRequestOptions:
        # Built lazily so an SDK incompatibility fails on first use, not at import time.
        if self._options is None:
            self._options = AuthenticateRequestOptions(
                secret_key=_reveal(self._settings.clerk_secret_key),
                jwt_key=_reveal(self._settings.clerk_jwt_key),
                authorized_parties=self._settings.clerk_authorized_parties_list,
                accepts_token=["session_token"],
            )
        return self._options

    def verify(self, request: Request, token: str) -> AuthenticatedPrincipal:
        """Return the verified principal or raise AuthenticationError / a 503 error."""
        if not self._settings.clerk_configured:
            raise AuthNotConfiguredError()

        if len(token) > MAX_TOKEN_LENGTH or not _JWT_SHAPE.fullmatch(token):
            logger.info("auth_rejected", extra={"reason": "MALFORMED_TOKEN"})
            raise AuthenticationError("invalid_token")

        try:
            state = authenticate_request(request, self._get_options())
        except Exception as exc:  # SDK/network failure: fail closed, never log the token
            logger.error("clerk_verification_error", extra={"error_type": type(exc).__name__})
            raise AuthServiceError() from None

        if not state.is_signed_in:
            reason = getattr(state.reason, "name", None) or str(state.reason)
            logger.info("auth_rejected", extra={"reason": reason})
            if reason == "SESSION_TOKEN_MISSING":
                raise AuthenticationError("authentication_required")
            if reason == "TOKEN_EXPIRED":
                raise AuthenticationError("token_expired")
            raise AuthenticationError("invalid_token")

        return self._principal_from_claims(state.payload or {})

    def _principal_from_claims(self, claims: dict[str, Any]) -> AuthenticatedPrincipal:
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject or len(subject) > 255:
            logger.info("auth_rejected", extra={"reason": "INVALID_SUBJECT"})
            raise AuthenticationError("invalid_token")

        issuer = self._settings.clerk_issuer
        if issuer and str(claims.get("iss", "")).rstrip("/") != issuer:
            logger.info("auth_rejected", extra={"reason": "ISSUER_MISMATCH"})
            raise AuthenticationError("invalid_token")

        expires_at = claims.get("exp")
        if not isinstance(expires_at, int | float):
            logger.info("auth_rejected", extra={"reason": "MISSING_EXPIRY"})
            raise AuthenticationError("invalid_token")
        if expires_at <= time.time():
            logger.info("auth_rejected", extra={"reason": "EXPIRED_SECONDARY_CHECK"})
            raise AuthenticationError("token_expired")

        session_id = claims.get("sid")
        return AuthenticatedPrincipal(
            clerk_user_id=subject,
            session_id=session_id if isinstance(session_id, str) else None,
        )
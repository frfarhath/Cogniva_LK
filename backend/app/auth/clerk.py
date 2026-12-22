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

Latency:
  * Verified tokens are cached until just before they expire.
  * Concurrent requests that carry the SAME new token share one verification (single flight).
  * Signing keys: with CLERK_JWT_KEY the SDK verifies locally. Without it, and when CLERK_ISSUER
    is set, the public signing keys are fetched ONCE from <issuer>/.well-known/jwks.json (https,
    5 s timeout), cached for an hour and handed to the SDK, so verification needs no per-token
    network call. If that fetch fails, the SDK's own network verification is used as before.
"""

import hashlib
import json
import logging
import re
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

import httpx
from clerk_backend_api import AuthenticateRequestOptions, authenticate_request
from starlette.requests import Request

from app.core.config import Settings
from app.core.errors import AppError, ServiceUnavailableError

logger = logging.getLogger(__name__)

MAX_TOKEN_LENGTH = 8192
VERIFIED_CACHE_SIZE = 256
SLOW_VERIFICATION_SECONDS = 0.5
KEYS_TTL_SECONDS = 3600
KEYS_MIN_REFRESH_SECONDS = 60  # never fetch the key set more often than this
KEYS_TIMEOUT_SECONDS = 5.0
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
        # A page load sends many requests with the same short-lived token.
        self._verified: OrderedDict[str, tuple[AuthenticatedPrincipal, float]] = OrderedDict()
        self._verified_lock = threading.Lock()
        # One gate per token being verified right now (single flight).
        self._inflight: dict[str, threading.Lock] = {}
        self._inflight_guard = threading.Lock()
        # Signing keys fetched from the issuer: kid -> PEM public key.
        self._keys: dict[str, str] = {}
        self._options_by_kid: dict[str, AuthenticateRequestOptions] = {}
        self._keys_loaded_at = 0.0
        self._keys_attempt_at = 0.0
        self._keys_lock = threading.Lock()

    # ---- verified-token cache ----

    @staticmethod
    def _cache_key(token: str) -> str:
        return hashlib.sha256(token.encode()).hexdigest()

    def _cache_get(self, token: str) -> AuthenticatedPrincipal | None:
        key = self._cache_key(token)
        with self._verified_lock:
            entry = self._verified.get(key)
            if entry is None:
                return None
            principal, expires_at = entry
            if expires_at <= time.time():
                del self._verified[key]
                return None
            return principal

    def _cache_put(self, token: str, principal: AuthenticatedPrincipal, expires_at: float) -> None:
        with self._verified_lock:
            self._verified[self._cache_key(token)] = (principal, expires_at - 2)
            while len(self._verified) > VERIFIED_CACHE_SIZE:
                self._verified.popitem(last=False)

    # ---- SDK options and signing keys ----

    def _build_options(self, jwt_key: str | None) -> AuthenticateRequestOptions:
        return AuthenticateRequestOptions(
            secret_key=_reveal(self._settings.clerk_secret_key),
            jwt_key=jwt_key,
            authorized_parties=self._settings.clerk_authorized_parties_list,
            accepts_token=["session_token"],
        )

    def _get_options(self) -> AuthenticateRequestOptions:
        # Built lazily so an SDK incompatibility fails on first use, not at import time.
        if self._options is None:
            self._options = self._build_options(_reveal(self._settings.clerk_jwt_key))
        return self._options

    def prefetch_keys(self) -> None:
        """Load the signing keys at startup so the first request needs no network call."""
        issuer = self._settings.clerk_issuer
        if self._settings.clerk_jwt_key is None and issuer:
            self._refresh_keys(issuer, force=True)

    def _refresh_keys(self, issuer: str, *, force: bool = False) -> None:
        with self._keys_lock:
            now = time.monotonic()
            if (
                not force
                and self._keys_attempt_at
                and now - self._keys_attempt_at < KEYS_MIN_REFRESH_SECONDS
            ):
                return
            self._keys_attempt_at = now
            started = time.perf_counter()
            try:
                import jwt
                from cryptography.hazmat.primitives.serialization import (
                    Encoding,
                    PublicFormat,
                )

                response = httpx.get(
                    f"{issuer}/.well-known/jwks.json", timeout=KEYS_TIMEOUT_SECONDS
                )
                response.raise_for_status()
                keys: dict[str, str] = {}
                for jwk in response.json().get("keys", []):
                    kid = jwk.get("kid")
                    if jwk.get("kty") == "RSA" and isinstance(kid, str):
                        public = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk))
                        keys[kid] = public.public_bytes(
                            Encoding.PEM, PublicFormat.SubjectPublicKeyInfo
                        ).decode()
            except Exception as exc:  # never fatal: the SDK's network path still works
                logger.warning("clerk_keys_fetch_failed", extra={"error_type": type(exc).__name__})
                return
            if not keys:
                logger.warning("clerk_keys_fetch_empty")
                return
            self._keys = keys
            self._options_by_kid = {}
            self._keys_loaded_at = now
            logger.info(
                "clerk_keys_loaded",
                extra={
                    "keys": len(keys),
                    "duration_ms": round((time.perf_counter() - started) * 1000, 1),
                },
            )

    def _options_for(self, token: str) -> AuthenticateRequestOptions:
        """Options with a local signing key when one is available, else the default options."""
        issuer = self._settings.clerk_issuer
        if self._settings.clerk_jwt_key is not None or not issuer:
            return self._get_options()
        try:
            import jwt

            kid = jwt.get_unverified_header(token).get("kid")
        except Exception:
            return self._get_options()
        if not isinstance(kid, str):
            return self._get_options()

        stale = time.monotonic() - self._keys_loaded_at > KEYS_TTL_SECONDS
        if kid not in self._keys or stale:
            self._refresh_keys(issuer)
        pem = self._keys.get(kid)
        if pem is None:
            return self._get_options()
        options = self._options_by_kid.get(kid)
        if options is None:
            options = self._build_options(pem)
            self._options_by_kid[kid] = options
        return options

    # ---- verification ----

    def verify(self, request: Request, token: str) -> AuthenticatedPrincipal:
        """Return the verified principal or raise AuthenticationError / a 503 error."""
        if not self._settings.clerk_configured:
            raise AuthNotConfiguredError()

        if len(token) > MAX_TOKEN_LENGTH or not _JWT_SHAPE.fullmatch(token):
            logger.info("auth_rejected", extra={"reason": "MALFORMED_TOKEN"})
            raise AuthenticationError("invalid_token")

        cached = self._cache_get(token)
        if cached is not None:
            return cached

        key = self._cache_key(token)
        with self._inflight_guard:
            gate = self._inflight.setdefault(key, threading.Lock())
        try:
            with gate:
                # Another request may have finished verifying this token while we waited.
                cached = self._cache_get(token)
                if cached is not None:
                    return cached
                return self._verify_uncached(request, token)
        finally:
            with self._inflight_guard:
                self._inflight.pop(key, None)

    def _verify_uncached(self, request: Request, token: str) -> AuthenticatedPrincipal:
        started = time.perf_counter()
        try:
            state = authenticate_request(request, self._options_for(token))
        except Exception as exc:  # SDK/network failure: fail closed, never log the token
            logger.error("clerk_verification_error", extra={"error_type": type(exc).__name__})
            raise AuthServiceError() from None

        elapsed = time.perf_counter() - started
        if elapsed >= SLOW_VERIFICATION_SECONDS:
            logger.warning(
                "auth_verification_slow",
                extra={
                    "duration_ms": round(elapsed * 1000, 1),
                    "local_key": self._settings.clerk_jwt_key is not None or bool(self._keys),
                },
            )

        if not state.is_signed_in:
            reason = getattr(state.reason, "name", None) or str(state.reason)
            logger.info("auth_rejected", extra={"reason": reason})
            if reason == "SESSION_TOKEN_MISSING":
                raise AuthenticationError("authentication_required")
            if reason == "TOKEN_EXPIRED":
                raise AuthenticationError("token_expired")
            raise AuthenticationError("invalid_token")

        claims = state.payload or {}
        principal = self._principal_from_claims(claims)
        self._cache_put(token, principal, float(claims["exp"]))  # exp is validated above
        return principal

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

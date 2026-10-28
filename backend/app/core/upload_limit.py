# backend/app/core/upload_limit.py
"""Reject oversized or length-less upload requests before the body is parsed.

Starlette parses (and spools to disk) a whole multipart body before our route runs, so a size
check inside the route would come too late. This middleware looks only at the Content-Length
header of upload requests. Requests without a usable Content-Length (for example chunked
transfers) are refused with 411.
"""

import logging
import re

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.errors import error_envelope
from app.core.logging import request_id_var

logger = logging.getLogger(__name__)

_UPLOAD_PATH = re.compile(r"^/api/v1/collections/[^/]+/documents/?$")
_MIB = 1024 * 1024


class UploadSizeLimitMiddleware:
    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        is_upload = (
            scope["type"] == "http"
            and scope["method"] == "POST"
            and _UPLOAD_PATH.match(scope["path"]) is not None
        )
        if is_upload:
            rejection = self._check(scope)
            if rejection is not None:
                await rejection(scope, receive, send)
                return
        await self.app(scope, receive, send)

    def _check(self, scope: Scope) -> JSONResponse | None:
        raw = next((value for key, value in scope["headers"] if key == b"content-length"), None)
        try:
            length = int(raw) if raw is not None else -1
        except ValueError:
            length = -1

        if length < 0:
            return self._reject(
                411, "length_required", "A valid Content-Length header is required for uploads."
            )
        if length > self.max_body_bytes:
            logger.info("upload_rejected_too_large", extra={"content_length": length})
            limit_mb = max(1, self.max_body_bytes // _MIB)
            return self._reject(
                413, "payload_too_large", f"The upload exceeds the {limit_mb} MB request limit."
            )
        return None

    @staticmethod
    def _reject(status_code: int, code: str, message: str) -> JSONResponse:
        return JSONResponse(
            status_code=status_code,
            content=error_envelope(code, message, request_id_var.get()),
        )
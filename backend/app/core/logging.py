# backend/app/core/logging.py
"""Structured logging with request IDs and secret redaction."""

import json
import logging
import re
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

from app.core.config import Settings

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# Order matters: the Bearer rule must run before the generic key=value rule.
_REDACTIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+"), r"\1[REDACTED]"),
    (
        re.compile(
            r"(?i)((?:api[_-]?key|secret[_-]?key|secret|token|password|authorization)"
            r"[\"']?\s*[:=]\s*[\"']?)[^\s\"',}&]+"
        ),
        r"\1[REDACTED]",
    ),
    (re.compile(r"\b(?:gsk_|sk_live_|sk_test_)[A-Za-z0-9]+"), "[REDACTED]"),
    (re.compile(r"(://[^:/@\s]+:)[^@/\s]+(@)"), r"\1[REDACTED]\2"),
]

_STANDARD_ATTRS = set(
    vars(logging.LogRecord("x", logging.INFO, "x", 0, "x", None, None)).keys()
) | {"message", "asctime", "taskName"}


def redact_text(text: str) -> str:
    """Mask bearer tokens, API keys, passwords and DB passwords in a string."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _extras(record: logging.LogRecord) -> dict[str, Any]:
    return {
        key: (redact_text(value) if isinstance(value, str) else value)
        for key, value in record.__dict__.items()
        if key not in _STANDARD_ATTRS and not key.startswith("_") and key != "request_id"
    }


class JsonFormatter(logging.Formatter):
    """One JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "request_id": request_id_var.get(),
        }
        payload.update(_extras(record))
        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


class ConsoleFormatter(logging.Formatter):
    """Human-readable single-line format for local development."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)-8s [%(rid)s] %(name)s: %(message)s")

    def format(self, record: logging.LogRecord) -> str:
        record.rid = request_id_var.get()
        text = super().format(record)
        extras = " ".join(f"{k}={v}" for k, v in _extras(record).items())
        if extras:
            text = f"{text} | {extras}"
        return redact_text(text)


def configure_logging(settings: Settings) -> None:
    """Install our handler on the root logger (idempotent)."""
    root = logging.getLogger()
    for handler in list(root.handlers):
        if getattr(handler, "_cogniva", False):
            root.removeHandler(handler)

    handler = logging.StreamHandler(sys.stdout)
    handler._cogniva = True  # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter() if settings.log_format == "json" else ConsoleFormatter())
    root.addHandler(handler)
    root.setLevel(settings.log_level)

    # Uvicorn's access log would duplicate (and not redact) our own request log.
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.db_echo else logging.WARNING
    )
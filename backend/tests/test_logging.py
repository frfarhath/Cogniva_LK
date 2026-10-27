# backend/tests/test_logging.py
"""Secret redaction and JSON log format."""

import json
import logging

from app.core.logging import JsonFormatter, redact_text


def test_bearer_token_is_redacted():
    text = redact_text("Authorization: Bearer abc.def.ghi")
    assert "abc.def.ghi" not in text


def test_api_key_and_provider_keys_are_redacted():
    assert "abc123" not in redact_text("api_key=abc123")
    assert "gsk_SECRETVALUE" not in redact_text("using key gsk_SECRETVALUE now")


def test_database_password_is_redacted():
    text = redact_text("postgresql://user:hunter2@localhost/db")
    assert "hunter2" not in text
    assert "user" in text


def test_json_formatter_outputs_valid_redacted_json():
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "token=abc123 done", None, None)
    record.document_id = "doc-1"
    payload = json.loads(JsonFormatter().format(record))
    assert payload["level"] == "INFO"
    assert payload["document_id"] == "doc-1"
    assert "abc123" not in payload["message"]
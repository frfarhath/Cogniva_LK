"""Privacy-preserving LangSmith tracing for Cogniva's answer pipeline."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import dotenv_values
from langsmith import Client, traceable

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_DOTENV = dotenv_values(_BACKEND_ROOT / ".env")


def _config_value(name: str, default: str = "") -> str:
    """Read process environment first, then .env, without mutating os.environ."""
    value = os.environ.get(name)
    if value is None:
        value = _DOTENV.get(name)
    return str(value if value is not None else default).strip()


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


_API_KEY = _config_value("LANGSMITH_API_KEY")
_ENDPOINT = _config_value(
    "LANGSMITH_ENDPOINT", "https://api.smith.langchain.com"
)
_PROJECT = _config_value("LANGSMITH_PROJECT", "cogniva-ai") or "cogniva-ai"

TRACE_ENABLED = (
    _truthy(_config_value("LANGSMITH_TRACING"))
    and _config_value("APP_ENV", "development").lower() != "test"
    and bool(_API_KEY)
)

_client = (
    Client(api_key=_API_KEY, api_url=_ENDPOINT)
    if TRACE_ENABLED
    else None
)


def safe_trace_inputs(inputs: dict[str, Any]) -> dict[str, Any]:
    """Return aggregate request metadata only; never serialize user content or IDs."""
    values = inputs.get("kwargs")
    if not isinstance(values, dict):
        values = inputs

    question = values.get("question")
    history = values.get("history")
    search_query = values.get("search_query")

    return {
        "question_chars": len(question) if isinstance(question, str) else 0,
        "top_k": values.get("top_k") if isinstance(values.get("top_k"), int) else None,
        "history_turns": len(history) if isinstance(history, (list, tuple)) else 0,
        "topic_filter_enabled": values.get("topic_id") is not None,
        "document_filter_enabled": values.get("document_id") is not None,
        "search_query_override": bool(search_query),
    }


def safe_trace_outputs(output: Any) -> dict[str, Any]:
    """Expose answer-quality signals without recording the answer or source content."""
    evidence = getattr(output, "evidence", None)
    citations = getattr(output, "citations", None)
    faithfulness = getattr(output, "faithfulness", None)
    sources = getattr(output, "sources", None) or []

    top_score = getattr(evidence, "top_score", None)
    supported_ratio = getattr(faithfulness, "supported_ratio", None)

    return {
        "status": getattr(output, "status", "unknown"),
        "model": getattr(output, "model", None),
        "source_count": len(sources),
        "evidence_sufficient": getattr(evidence, "sufficient", None),
        "evidence_reason": getattr(evidence, "reason", None),
        "evidence_usable_hits": getattr(evidence, "usable_hits", None),
        "evidence_top_score": (
            round(top_score, 4) if isinstance(top_score, (int, float)) else None
        ),
        "citations_valid": getattr(citations, "ok", None),
        "invalid_citation_count": len(getattr(citations, "invalid_ids", []) or []),
        "faithfulness_valid": getattr(faithfulness, "ok", None),
        "faithfulness_supported_ratio": (
            round(supported_ratio, 4)
            if isinstance(supported_ratio, (int, float))
            else None
        ),
        "faithfulness_checked": getattr(faithfulness, "checked", None),
        "faithfulness_unsupported": len(
            getattr(faithfulness, "unsupported", []) or []
        ),
    }


trace_answer = traceable(
    name="Cogniva Answer",
    run_type="chain",
    project_name=_PROJECT,
    client=_client,
    enabled=TRACE_ENABLED,
    process_inputs=safe_trace_inputs,
    process_outputs=safe_trace_outputs,
    # Avoid uploading exception messages or tracebacks that could contain request data.
    exceptions_to_handle=(Exception,),
)

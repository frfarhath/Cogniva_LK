from types import SimpleNamespace

from app.observability.langsmith import (
    TRACE_ENABLED,
    safe_trace_inputs,
    safe_trace_outputs,
)


def test_trace_inputs_exclude_question_history_and_identifiers():
    question = "PRIVATE QUESTION MUST NOT APPEAR"
    history = [("user", "PRIVATE HISTORY"), ("assistant", "PRIVATE ANSWER")]
    result = safe_trace_inputs(
        {
            "question": question,
            "history": history,
            "top_k": 5,
            "topic_id": "private-topic-id",
            "document_id": "private-document-id",
            "search_query": "PRIVATE SEARCH QUERY",
            "user": "private-user",
            "collection_id": "private-collection-id",
        }
    )

    serialized = repr(result)
    for secret in (
        question,
        "PRIVATE HISTORY",
        "PRIVATE ANSWER",
        "PRIVATE SEARCH QUERY",
        "private-topic-id",
        "private-document-id",
        "private-user",
        "private-collection-id",
    ):
        assert secret not in serialized

    assert result == {
        "question_chars": len(question),
        "top_k": 5,
        "history_turns": 2,
        "topic_filter_enabled": True,
        "document_filter_enabled": True,
        "search_query_override": True,
    }


def test_trace_outputs_exclude_answer_and_source_text():
    output = SimpleNamespace(
        status="answered",
        answer="PRIVATE GENERATED ANSWER",
        model="fake-llm",
        sources=[("S1", SimpleNamespace(content="PRIVATE SOURCE TEXT"))],
        evidence=SimpleNamespace(
            sufficient=True,
            reason=None,
            usable_hits=1,
            top_score=0.91,
        ),
        citations=SimpleNamespace(ok=True, invalid_ids=[]),
        faithfulness=SimpleNamespace(
            ok=True,
            supported_ratio=1.0,
            checked=1,
            unsupported=[],
        ),
    )

    result = safe_trace_outputs(output)
    serialized = repr(result)

    assert "PRIVATE GENERATED ANSWER" not in serialized
    assert "PRIVATE SOURCE TEXT" not in serialized
    assert result["status"] == "answered"
    assert result["source_count"] == 1
    assert result["citations_valid"] is True
    assert result["faithfulness_valid"] is True
    assert result["faithfulness_supported_ratio"] == 1.0


def test_langsmith_tracing_is_disabled_in_test_environment():
    assert TRACE_ENABLED is False

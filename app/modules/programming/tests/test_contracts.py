import pytest

from app.modules.programming import PROGRAMMING_TASK_TYPE, validate_payload


def test_valid_payload_is_normalized_without_mutating_input():
    payload = {"instruction": "  fix this  ", "context": "source"}
    assert validate_payload(payload, max_context_chars=10) == ("fix this", "source")
    assert payload["instruction"] == "  fix this  "
    assert PROGRAMMING_TASK_TYPE == "programming.assist"


def test_payload_rejects_unknown_fields_and_oversized_context():
    with pytest.raises(ValueError, match="unsupported fields"):
        validate_payload({"instruction": "x", "extra": True})
    with pytest.raises(ValueError, match="configured programming source limit"):
        validate_payload({"instruction": "x", "context": "123"}, max_context_chars=2)


def test_payload_rejects_invalid_instruction_and_context():
    with pytest.raises(ValueError, match="instruction"):
        validate_payload({"instruction": " "})
    with pytest.raises(ValueError, match="context must be text"):
        validate_payload({"instruction": "x", "context": []})


def test_portable_orchestration_uses_injected_model_and_checkpoints():
    from app.modules.programming import execute_assistance

    calls = []
    checkpoints = []
    recorded = []
    result = execute_assistance(
        {"instruction": "write a function", "context": "untrusted source"},
        max_context_chars=100,
        model_call=lambda prompt: calls.append(prompt) or "suggested code",
        checkpoint=checkpoints.append,
        record_run=lambda metadata: recorded.append(metadata) or 19,
    )
    assert calls == ["write a function\\n\\nProvided code/context (untrusted input):\\nuntrusted source"]
    assert [item["phase"] for item in checkpoints] == [
        "programming_assist_started", "programming_assist_completed"
    ]
    assert checkpoints[0]["instruction_sha256"] == checkpoints[1]["instruction_sha256"]
    assert result == {
        "reply": "suggested code",
        "execution_performed": False,
        "tests_executed": False,
        "run_record_id": 19,
        "run_persistence": "saved",
    }


def test_portable_orchestration_does_not_call_model_for_invalid_input():
    from app.modules.programming import execute_assistance

    called = []
    with pytest.raises(ValueError):
        execute_assistance(
            {"instruction": "", "context": ""},
            max_context_chars=100,
            model_call=lambda prompt: called.append(prompt) or "should not run",
            checkpoint=lambda value: None,
        )
    assert called == []


def test_programming_orchestration_does_not_expose_input_or_output_in_persistence():
    from app.modules.programming import execute_assistance

    saved = []
    result = execute_assistance(
        {"instruction": "secret instruction", "context": "private source"},
        max_context_chars=100,
        model_call=lambda _prompt: "private generated answer",
        checkpoint=lambda _value: None,
        record_run=lambda metadata: saved.append(metadata) or 23,
    )
    assert result["run_record_id"] == 23
    assert len(saved) == 1
    assert set(saved[0]) == {"instruction_sha256", "context_sha256"}
    assert "secret instruction" not in str(saved)
    assert "private source" not in str(saved)
    assert "private generated answer" not in str(saved)


def test_programming_orchestration_reports_repository_failure_without_leaking_details():
    from app.modules.programming import execute_assistance

    result = execute_assistance(
        {"instruction": "write a test"},
        max_context_chars=100,
        model_call=lambda _prompt: "draft",
        checkpoint=lambda _value: None,
        record_run=lambda _metadata: (_ for _ in ()).throw(RuntimeError("database path")),
    )
    assert result["run_persistence"] == "unavailable"
    assert result["run_persistence_error"] == "RuntimeError"
    assert "database path" not in str(result)

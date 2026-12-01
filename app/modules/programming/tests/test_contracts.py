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
    result = execute_assistance(
        {"instruction": "write a function", "context": "untrusted source"},
        max_context_chars=100,
        model_call=lambda prompt: calls.append(prompt) or "suggested code",
        checkpoint=checkpoints.append,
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

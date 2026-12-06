import pytest

from app.modules.programming import PROGRAMMING_TASK_TYPE, validate_payload
from app.modules.programming.application import orchestration
from app.modules.programming.adapters.llm_runtime import LLMRuntimeClient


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


def test_portable_orchestration_uses_module_owned_llm_client_and_redacted_repository(monkeypatch):
    calls = []
    recorded = []
    monkeypatch.setattr(
        LLMRuntimeClient,
        "chat",
        lambda self, prompt, *, system_prompt: calls.append((prompt, system_prompt)) or "suggested code",
    )
    monkeypatch.setattr(
        orchestration.repository,
        "record_run",
        lambda metadata: recorded.append(metadata) or 19,
    )
    result = orchestration.execute_assistance(
        {"instruction": "write a function", "context": "untrusted source"},
        max_context_chars=100,
    )
    assert calls[0][0] == "write a function\n\nProvided code/context (untrusted input):\nuntrusted source"
    assert "do not execute code" in calls[0][1]
    assert result == {
        "reply": "suggested code",
        "execution_performed": False,
        "tests_executed": False,
        "run_record_id": 19,
        "run_persistence": "saved",
    }
    assert set(recorded[0]) == {"instruction_sha256", "context_sha256"}


def test_portable_orchestration_does_not_call_model_for_invalid_input(monkeypatch):
    def forbidden(*_args, **_kwargs):
        raise AssertionError("invalid input must not cross the model boundary")
    monkeypatch.setattr(LLMRuntimeClient, "chat", forbidden)
    with pytest.raises(ValueError):
        orchestration.execute_assistance(
            {"instruction": "", "context": ""},
            max_context_chars=100,
        )


def test_programming_orchestration_does_not_expose_input_or_output_in_persistence(monkeypatch):
    saved = []
    monkeypatch.setattr(LLMRuntimeClient, "chat", lambda *_args, **_kwargs: "private generated answer")
    monkeypatch.setattr(orchestration.repository, "record_run", lambda metadata: saved.append(metadata) or 23)
    result = orchestration.execute_assistance(
        {"instruction": "secret instruction", "context": "private source"},
        max_context_chars=100,
    )
    assert result["run_record_id"] == 23
    assert len(saved) == 1
    assert set(saved[0]) == {"instruction_sha256", "context_sha256"}
    assert "secret instruction" not in str(saved)
    assert "private source" not in str(saved)
    assert "private generated answer" not in str(saved)


def test_programming_orchestration_reports_repository_failure_without_leaking_details(monkeypatch):
    monkeypatch.setattr(LLMRuntimeClient, "chat", lambda *_args, **_kwargs: "draft")
    monkeypatch.setattr(
        orchestration.repository,
        "record_run",
        lambda _metadata: (_ for _ in ()).throw(RuntimeError("database path")),
    )
    result = orchestration.execute_assistance(
        {"instruction": "write a test"},
        max_context_chars=100,
    )
    assert result["run_persistence"] == "unavailable"
    assert result["run_persistence_error"] == "RuntimeError"
    assert "database path" not in str(result)

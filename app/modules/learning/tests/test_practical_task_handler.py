from __future__ import annotations

import json

import pytest

from app.modules.learning.application import practical
from app.modules.learning.infrastructure import task_runtime_client


def _task_record(task_id, worker_id, lease_epoch, payload):
    return {
        "id": task_id,
        "task_type": practical.LEARNING_PRACTICAL_TASK_TYPE,
        "payload": payload,
        "worker_id": worker_id,
        "lease_epoch": lease_epoch,
        "status": "running",
    }


def _enable_sandbox(monkeypatch):
    monkeypatch.setattr(
        practical,
        "sandbox_execution_status",
        lambda: {
            "available": True,
            "consent_enabled": True,
            "runtime_configured": True,
            "execution_enabled": True,
        },
    )


def test_practical_task_uses_learning_owned_sandbox_and_task_runtime_clients(monkeypatch):
    payload = {
        "job_id": 7,
        "exercise_id": practical.EXERCISE_ID,
        "source_code": "import json,sys\nprint(sum(json.load(sys.stdin)['values']))",
        "timeout_seconds": 15,
        "max_output_bytes": 8192,
    }
    task = _task_record(42, "learning-worker-1", 3, payload)
    checkpoints = []
    calls = []

    monkeypatch.setattr(task_runtime_client, "get_task", lambda task_id: dict(task))
    monkeypatch.setattr(
        task_runtime_client,
        "save_checkpoint",
        lambda task_id, worker_id, lease_epoch, value: (
            checkpoints.append(value) or {**task, "checkpoint": value}
        ),
    )
    monkeypatch.setattr(practical, "validate_practical_job", lambda *_args: {})
    _enable_sandbox(monkeypatch)
    monkeypatch.setattr(practical, "grade_case_output", lambda *_args: True)

    def fake_execute(source_code, **kwargs):
        calls.append({"source_code": source_code, **kwargs})
        return {
            "execution_status": "succeeded",
            "exit_code": 0,
            "stdout": "42\n",
            "stderr": "",
            "duration_ms": 3,
        }

    monkeypatch.setattr(practical.sandbox_client, "execute_test", fake_execute)
    expected_result = {
        "attempt_id": 91,
        "job_id": 7,
        "exercise_id": practical.EXERCISE_ID,
        "score": 100.0,
        "passed_tests": 4,
        "total_tests": 4,
    }
    recorded = {}

    def fake_record(*args, **kwargs):
        recorded["args"] = args
        recorded["kwargs"] = kwargs
        return expected_result

    monkeypatch.setattr(practical, "record_practical_attempt", fake_record)

    result = practical.handle_practical_task(
        payload,
        None,
        task_id=42,
        worker_id="learning-worker-1",
        lease_epoch=3,
    )

    assert result == expected_result
    assert len(calls) == 4
    assert len({call["request_id"] for call in calls}) == 4
    assert all(call["timeout_seconds"] == 15 for call in calls)
    assert all(call["max_output_bytes"] == 8192 for call in calls)
    assert [json.loads(call["input_data"]) for call in calls] == [
        case["input"] for case in practical.get_test_cases(practical.EXERCISE_ID)
    ]
    assert all("expected" not in call["input_data"] for call in calls)
    assert recorded["kwargs"]["idempotency_key"] == "learning-practical-task:42"
    assert recorded["kwargs"]["expected_task_type"] == practical.LEARNING_PRACTICAL_TASK_TYPE
    assert recorded["kwargs"]["expected_payload"] == payload
    assert len(checkpoints) >= 5
    assert checkpoints[-1]["phase"] == "practical_assessment_recorded"


def test_practical_task_degrades_when_optional_sandbox_is_disabled(monkeypatch):
    payload = {
        "job_id": 7,
        "exercise_id": practical.EXERCISE_ID,
        "source_code": "print(1)",
    }
    task = _task_record(42, "learning-worker-1", 3, payload)
    monkeypatch.setattr(task_runtime_client, "get_task", lambda _task_id: dict(task))
    monkeypatch.setattr(practical, "validate_practical_job", lambda *_args: {})
    monkeypatch.setattr(
        practical,
        "sandbox_execution_status",
        lambda: {
            "available": True,
            "consent_enabled": False,
            "runtime_configured": False,
            "execution_enabled": False,
        },
    )
    called = []
    monkeypatch.setattr(
        practical.sandbox_client,
        "execute_test",
        lambda *_args, **_kwargs: called.append(True),
    )

    with pytest.raises(RuntimeError, match="Sandbox consent or execution runtime is unavailable"):
        practical.handle_practical_task(
            payload,
            None,
            task_id=42,
            worker_id="learning-worker-1",
            lease_epoch=3,
        )
    assert called == []


def test_practical_task_fails_closed_when_task_runtime_lease_is_unavailable(monkeypatch):
    monkeypatch.setattr(task_runtime_client, "get_task", lambda _task_id: None)
    with pytest.raises(practical.PracticalTaskRuntimeUnavailable):
        practical.handle_practical_task(
            {
                "job_id": 7,
                "exercise_id": practical.EXERCISE_ID,
                "source_code": "print(1)",
            },
            None,
            task_id=42,
            worker_id="learning-worker-1",
            lease_epoch=3,
        )


def test_enqueue_practical_task_uses_versioned_task_runtime_contract(monkeypatch):
    payloads = []
    monkeypatch.setattr(practical, "validate_practical_job", lambda *_args: {})
    _enable_sandbox(monkeypatch)

    def fake_create(task_type, payload, **kwargs):
        payloads.append((task_type, payload, kwargs))
        return {"id": 71, "task_type": task_type, "status": "queued", "payload": payload}

    monkeypatch.setattr(task_runtime_client, "create_managed_task", fake_create)
    result = practical.enqueue_practical_task(7, practical.EXERCISE_ID, "print(1)")

    assert result["id"] == 71
    task_type, payload, kwargs = payloads[0]
    assert task_type == practical.LEARNING_PRACTICAL_TASK_TYPE
    assert set(payload) == {
        "job_id", "exercise_id", "source_code", "timeout_seconds", "max_output_bytes"
    }
    assert payload["job_id"] == 7
    assert kwargs["max_attempts"] == 1
    assert kwargs["dedupe_key"].startswith("learning-practical:7:")

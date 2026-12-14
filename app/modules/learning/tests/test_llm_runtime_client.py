import json

from learning_module.infrastructure.llm_runtime_client import list_usage_events


def _event(event_id: int, task_id: int) -> dict:
    return {
        "id": event_id, "task_id": task_id, "purpose": "learning",
        "model_name": "local-model", "prompt_tokens": 12, "completion_tokens": 7,
        "total_duration_ns": 1000, "load_duration_ns": 100,
        "prompt_eval_duration_ns": 200, "eval_duration_ns": 300,
        "estimated_cost_microusd": None, "created_at": "2026-12-04T00:00:00Z",
    }


def test_learning_client_reads_only_requested_events_from_versioned_exchange(tmp_path, monkeypatch):
    path = tmp_path / "usage.json"
    monkeypatch.setenv("LLM_USAGE_EXPORT_PATH", str(path))
    path.write_text(json.dumps({
        "format": "llm-usage-export", "version": 1, "sequence": 2,
        "records": [_event(1, 100), _event(2, 200)],
    }), encoding="utf-8")

    assert [row["task_id"] for row in list_usage_events([200])] == [200]


def test_learning_client_fails_closed_for_missing_or_invalid_exchange(tmp_path, monkeypatch):
    path = tmp_path / "missing.json"
    monkeypatch.setenv("LLM_USAGE_EXPORT_PATH", str(path))
    assert list_usage_events([100]) == []
    path.write_text('{"format":"llm-usage-export","version":2,"records":[],"sequence":0}', encoding="utf-8")
    assert list_usage_events([100]) == []


def test_learning_client_rejects_malformed_records_as_a_whole(tmp_path, monkeypatch):
    path = tmp_path / "usage.json"
    monkeypatch.setenv("LLM_USAGE_EXPORT_PATH", str(path))
    row = _event(1, 100)
    row["prompt_tokens"] = True
    path.write_text(json.dumps({
        "format": "llm-usage-export", "version": 1, "sequence": 1, "records": [row],
    }), encoding="utf-8")
    assert list_usage_events([100]) == []

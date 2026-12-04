from llm_runtime import usage_metrics
from llm_runtime import database


def test_usage_metrics_uses_private_db_and_external_task_correlation(tmp_path, monkeypatch):
    path = tmp_path / "llm_runtime.sqlite3"
    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(path))
    response = {
        "prompt_eval_count": 12,
        "eval_count": 7,
        "total_duration": 1000,
        "load_duration": 100,
        "prompt_eval_duration": 200,
        "eval_duration": 300,
        "message": {"content": "must not be persisted"},
    }

    assert usage_metrics.record_ollama_response(
        purpose="chat", model="local-model", response=response
    ) is False
    with usage_metrics.capture_task(987654):
        assert usage_metrics.current_task_id() == 987654
        assert usage_metrics.record_ollama_response(
            purpose="chat", model="local-model", response=response,
            estimated_cost_microusd=25,
        ) is True
    assert usage_metrics.current_task_id() is None

    with database.connection() as connection:
        row = connection.execute(
            "SELECT * FROM model_usage_events WHERE task_id=?", (987654,)
        ).fetchone()
        assert row["prompt_tokens"] == 12
        assert row["completion_tokens"] == 7
        assert row["estimated_cost_microusd"] == 25
        assert "must not be persisted" not in str(dict(row))
        assert connection.execute("PRAGMA foreign_key_list(model_usage_events)").fetchall() == []
    assert path.is_file()


def test_usage_metrics_accepts_explicit_external_task_id(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(tmp_path / "explicit.sqlite3"))
    assert usage_metrics.record_ollama_response(
        task_id=321,
        purpose="factual_review",
        model="review-model",
        response={"eval_count": 3},
    ) is True
    with database.connection() as connection:
        assert connection.execute(
            "SELECT task_id FROM model_usage_events"
        ).fetchone()["task_id"] == 321


def test_usage_metrics_rejects_invalid_or_sensitive_values(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(tmp_path / "invalid.sqlite3"))
    usage_metrics.initialize_store()
    with usage_metrics.capture_task(12):
        assert usage_metrics.record_ollama_response(
            purpose="unknown", model="model", response={"eval_count": 2}
        ) is False
        assert usage_metrics.record_ollama_response(
            purpose="chat", model="model", response={"eval_count": -1, "prompt_eval_count": True}
        ) is False
        assert usage_metrics.record_ollama_response(
            purpose="chat", model="model", response={"eval_count": 2},
            estimated_cost_microusd=-1,
        ) is True
    with database.connection() as connection:
        row = connection.execute("SELECT estimated_cost_microusd FROM model_usage_events").fetchone()
        assert row["estimated_cost_microusd"] is None


def test_usage_metrics_imports_versioned_external_export_idempotently(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(tmp_path / "llm_runtime.sqlite3"))
    export_path = tmp_path / "llm-usage-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "llm-usage-export",
        "version": 1,
        "sequence": 12,
        "records": [{
            "id": 12,
            "task_id": 321,
            "purpose": "chat",
            "model_name": "legacy-model",
            "prompt_tokens": 5,
            "completion_tokens": 7,
            "total_duration_ns": 1000,
            "load_duration_ns": 100,
            "prompt_eval_duration_ns": 200,
            "eval_duration_ns": 300,
            "estimated_cost_microusd": 25,
            "created_at": "2026-01-03T10:00:00Z",
        }],
    }), encoding="utf-8")

    assert usage_metrics.import_usage_export(str(export_path)) == 1
    assert usage_metrics.import_usage_export(str(export_path)) == 1
    rows = usage_metrics.list_usage_events([321])
    assert len(rows) == 1
    assert rows[0]["id"] == 12
    assert rows[0]["model_name"] == "legacy-model"



def test_usage_metrics_publishes_atomic_versioned_exchange_when_configured(tmp_path, monkeypatch):
    import json

    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(tmp_path / "llm_runtime.sqlite3"))
    export_path = tmp_path / "exchange" / "usage.json"
    monkeypatch.setenv("LLM_USAGE_EXPORT_PATH", str(export_path))
    with usage_metrics.capture_task(654321):
        assert usage_metrics.record_ollama_response(
            purpose="learning", model="exchange-model",
            response={"prompt_eval_count": 21, "eval_count": 9, "total_duration": 2000},
        ) is True

    payload = json.loads(export_path.read_text(encoding="utf-8"))
    assert payload["format"] == "llm-usage-export"
    assert payload["version"] == 1
    assert payload["sequence"] == 1
    assert payload["records"][0]["task_id"] == 654321
    assert payload["records"][0]["model_name"] == "exchange-model"

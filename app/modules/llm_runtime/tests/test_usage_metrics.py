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

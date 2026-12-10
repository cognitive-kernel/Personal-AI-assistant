import sqlite3

from app import db, task_manager


def _init_stores(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning-legacy.db"))
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.db"))
    monkeypatch.setenv("SANDBOX_DB_PATH", str(tmp_path / "sandbox.db"))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.db"))
    db.init_databases()
    task_manager.initialize_task_store()


def test_current_sqlite_schema_contracts(tmp_path, monkeypatch):
    _init_stores(tmp_path, monkeypatch)

    with db.settings_connection() as conn:
        settings_tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name != 'schema_migrations'"
            )
        }
        settings_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(settings)")
        }

    with db.learning_connection() as conn:
        learning_tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        columns = {
            table: {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for table in learning_tables
        }
        foreign_key_violations = conn.execute("PRAGMA foreign_key_check").fetchall()

    from app.modules.task_runtime.infrastructure import database as task_runtime_database
    with task_runtime_database.connection() as conn:
        task_runtime_tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        task_runtime_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(task_queue)")
        }
        task_runtime_indexes = {
            row["name"] for row in conn.execute("PRAGMA index_list(task_queue)")
        }

    assert settings_tables == {
        "settings",
        "chat_conversations",
        "chat_messages",
        "chat_message_feedback",
    }
    assert {"key", "value_json", "updated_at"} <= settings_columns
    assert "chat_research_runs" not in learning_tables
    assert not {"learning_experience_source_checks", "learning_experience_feedback", "learning_experience_embeddings", "learning_experiences", "learning_experience_versions", "factual_source_revalidation_history"} & learning_tables
    assert {
        "learning_jobs",
        "learning_evidence",
        "learning_source_text",
        "knowledge_items",
        "assessment_attempts",
        "assessment_semantic_reviews",
        "learning_review_schedule",
        "learning_review_events",
        "lesson_reviews",
        "learning_paths",
        "learning_path_topics",
    } <= learning_tables
    assert {"quality_json", "path_topic_id"} <= columns["learning_jobs"]
    assert not {"self_improvement_proposals", "self_improvement_events"} & learning_tables
    assert "task_queue" in task_runtime_tables
    assert {"dedupe_key", "lease_owner", "lease_expires_at", "checkpoint_json"} <= task_runtime_columns
    assert {
        "idx_task_runtime_ready",
        "idx_task_runtime_lease",
        "idx_task_runtime_dedupe_key",
    } <= task_runtime_indexes
    assert foreign_key_violations == []


def test_learning_children_cascade_when_job_is_deleted(tmp_path, monkeypatch):
    _init_stores(tmp_path, monkeypatch)

    with db.learning_connection() as conn:
        job_id = conn.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES (?, 'queued', ?)",
            ("Cascade contract", "user_provided_text"),
        ).lastrowid
        conn.execute(
            """INSERT INTO learning_evidence(job_id, evidence_type, source_ref, note)
               VALUES (?, 'user_text', 'test-source', 'fixture')""",
            (job_id,),
        )
        conn.execute(
            "INSERT INTO learning_source_text(job_id, content) VALUES (?, ?)",
            (job_id, "private source text"),
        )
        conn.execute(
            """INSERT INTO knowledge_items(topic, content, source_kind, version, job_id)
               VALUES (?, ?, ?, 1, ?)""",
            ("Cascade contract", "unverified fixture", "user_provided_text", job_id),
        )
        attempt_id = conn.execute(
            """INSERT INTO assessment_attempts(
                   job_id, answers_json, score, correct_count, question_count
               ) VALUES (?, '[]', 0, 0, 0)""",
            (job_id,),
        ).lastrowid
        conn.execute(
            """INSERT INTO assessment_semantic_reviews(attempt_id, job_id, model, review_json, created_at)
               VALUES (?, ?, 'test-model', '{}', '2026-10-16T00:00:00Z')""",
            (attempt_id, job_id),
        )
        conn.execute(
            """INSERT INTO lesson_reviews(job_id, outcomes_json, value_rating)
               VALUES (?, '[]', 3)""",
            (job_id,),
        )
        conn.execute("DELETE FROM learning_jobs WHERE id=?", (job_id,))
        for table in (
            "learning_evidence",
            "learning_source_text",
            "knowledge_items",
            "assessment_attempts",
            "assessment_semantic_reviews",
            "lesson_reviews",
        ):
            assert conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE job_id=?", (job_id,)
            ).fetchone()[0] == 0


def test_database_initialization_is_idempotent_and_preserves_user_settings(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("CHAT_OLLAMA_MODEL", raising=False)
    _init_stores(tmp_path, monkeypatch)
    db.update_settings({
        "ollama_model": "user-selected-model",
        "chat_ollama_model": "custom-chat-model:latest",
    })

    db.init_databases()
    task_manager.initialize_task_store()

    assert db.get_settings()["ollama_model"] == "user-selected-model"
    assert db.get_settings()["chat_ollama_model"] == "custom-chat-model:latest"
    with db.learning_connection() as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"



def test_spaced_repetition_history_cascades_when_topic_is_deleted(tmp_path, monkeypatch):
    _init_stores(tmp_path, monkeypatch)
    with db.learning_connection() as conn:
        path_id = conn.execute(
            "INSERT INTO learning_paths(curriculum_slug, title) VALUES (?, ?)",
            ("review-test", "Review test"),
        ).lastrowid
        topic_id = conn.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position) VALUES (?, ?, 1)",
            (path_id, "Spaced repetition topic"),
        ).lastrowid
        conn.execute(
            """INSERT INTO learning_review_schedule(
                   topic_id, repetitions, interval_days, ease_factor, due_at,
                   last_reviewed_at, last_rating, updated_at
               ) VALUES (?, 1, 6, 2.5, '2026-10-17T00:00:00Z',
                         '2026-10-16T00:00:00Z', 4, '2026-10-16T00:00:00Z')""",
            (topic_id,),
        )
        conn.execute(
            """INSERT INTO learning_review_events(
                   topic_id, rating, previous_interval_days, interval_days,
                   previous_ease_factor, ease_factor, repetitions, due_at, reviewed_at
               ) VALUES (?, 4, 0, 6, 2.5, 2.5, 1,
                         '2026-10-17T00:00:00Z', '2026-10-16T00:00:00Z')""",
            (topic_id,),
        )
        conn.execute("DELETE FROM learning_path_topics WHERE id=?", (topic_id,))
        assert conn.execute(
            "SELECT COUNT(*) FROM learning_review_schedule WHERE topic_id=?", (topic_id,)
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM learning_review_events WHERE topic_id=?", (topic_id,)
        ).fetchone()[0] == 0


def test_existing_temporary_codex_chat_model_is_normalized_to_its_base_tag(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("CHAT_OLLAMA_MODEL", raising=False)
    _init_stores(tmp_path, monkeypatch)
    db.update_settings({
        "ollama_model": "legacy-model-choice",
        "chat_ollama_model": "qwen2.5:7b-codex-ctx2048",
        "programming_ollama_model": "gpt-oss:20b",
    })

    db.init_databases()

    settings = db.get_settings()
    assert settings["chat_ollama_model"] == "qwen2.5:7b"
    assert settings["ollama_model"] == "legacy-model-choice"
    assert settings["programming_ollama_model"] == "gpt-oss:20b"


def test_temporary_chat_model_is_normalized_even_without_legacy_generic_model_key(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("CHAT_OLLAMA_MODEL", raising=False)
    _init_stores(tmp_path, monkeypatch)
    with db.settings_connection() as conn:
        conn.execute("DELETE FROM settings WHERE key='ollama_model'")
    db.update_settings({"chat_ollama_model": "qwen2.5:7b-codex-ctx2048"})

    db.init_databases()

    assert db.get_settings()["chat_ollama_model"] == "qwen2.5:7b"


def test_ephemeral_chat_model_is_normalized_even_when_environment_model_is_set(
    tmp_path, monkeypatch
):
    monkeypatch.delenv("CHAT_OLLAMA_MODEL", raising=False)
    _init_stores(tmp_path, monkeypatch)
    db.update_settings({"chat_ollama_model": "qwen2.5:7b-codex-ctx2048"})
    monkeypatch.setenv("CHAT_OLLAMA_MODEL", "operator-selected:latest")

    db.init_databases()

    assert db.get_settings()["chat_ollama_model"] == "qwen2.5:7b"


def test_settings_updates_publish_plain_data_to_llm_runtime(tmp_path, monkeypatch):
    _init_stores(tmp_path, monkeypatch)
    from app.modules.llm_runtime import ollama as llm_runtime
    try:
        db.update_settings({"ollama_base_url": "http://127.0.0.1:11435"})
        assert llm_runtime.get_settings()["ollama_base_url"] == "http://127.0.0.1:11435"

        db.update_runtime_settings({"ollama_base_url": "http://127.0.0.1:11436"})
        assert llm_runtime.get_settings()["ollama_base_url"] == "http://127.0.0.1:11436"
    finally:
        llm_runtime.configure_runtime()

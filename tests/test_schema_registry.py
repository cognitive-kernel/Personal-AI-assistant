import json
import sqlite3
from contextlib import closing

import pytest

from app import db, task_manager
from app.modules.learning.infrastructure.migrations import (
    LEARNING_MIGRATIONS as MODULE_LEARNING_MIGRATIONS,
)
from app.schema_migrations import MigrationError, MigrationRunner, UntrackedSchemaError, schema_fingerprint
from app.schema_registry import (
    LEARNING_MIGRATIONS,
    LEGACY_LEARNING_SCHEMA_FINGERPRINT,
    SETTINGS_MIGRATIONS,
    fingerprint_for_version,
    initialize_connection,
    initialize_database_file,
    restore_database_backup,
)


def test_settings_schema_can_be_created_from_versioned_migrations():
    with sqlite3.connect(":memory:") as connection:
        runner = MigrationRunner(SETTINGS_MIGRATIONS)
        assert runner.apply(connection) == 7
        assert runner.apply(connection) == 7
        columns = {row[1] for row in connection.execute("PRAGMA table_info(settings)")}
        assert {"key", "value_json", "updated_at"} <= columns
        settings_tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {"sandbox_execution_consent", "sandbox_execution_consent_events"} & settings_tables
        assert not {
            "experience_auto_capture_consent",
            "experience_auto_capture_consent_events",
        } & settings_tables
        conversation_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(chat_conversations)")
        }
        message_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(chat_messages)")
        }
        assert {"id", "title", "created_at", "updated_at"} <= conversation_columns
        assert {"id", "conversation_id", "role", "content", "task_id"} <= message_columns
        assert connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(1,), (2,), (3,), (4,), (5,), (6,), (7,)]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"



def test_settings_v3_upgrade_preserves_preferences_and_adds_chat_history():
    with sqlite3.connect(":memory:") as connection:
        assert MigrationRunner(SETTINGS_MIGRATIONS[:3]).apply(connection) == 3
        connection.execute(
            "INSERT INTO settings(key, value_json) VALUES (?, ?)",
            ("ollama_model", '"custom-local-model"'),
        )
        connection.commit()
        assert MigrationRunner(SETTINGS_MIGRATIONS).apply(connection) == 7
        assert connection.execute(
            "SELECT value_json FROM settings WHERE key='ollama_model'"
        ).fetchone() == ('"custom-local-model"',)
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"chat_conversations", "chat_messages", "chat_message_feedback"} <= tables
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_settings_v4_upgrade_preserves_messages_and_adds_feedback_storage():
    with sqlite3.connect(":memory:") as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        assert MigrationRunner(SETTINGS_MIGRATIONS[:4]).apply(connection) == 4
        conversation_id = connection.execute(
            "INSERT INTO chat_conversations(title) VALUES (?)", ("preserve",)
        ).lastrowid
        message_id = connection.execute(
            "INSERT INTO chat_messages(conversation_id, role, content) VALUES (?, 'assistant', ?)",
            (conversation_id, "answer to preserve"),
        ).lastrowid
        connection.commit()

        assert MigrationRunner(SETTINGS_MIGRATIONS).apply(connection) == 7
        assert connection.execute(
            "SELECT content FROM chat_messages WHERE id=?", (message_id,)
        ).fetchone() == ("answer to preserve",)
        connection.execute(
            "INSERT INTO chat_message_feedback(message_id, rating) VALUES (?, 1)",
            (message_id,),
        )
        assert connection.execute(
            "SELECT rating FROM chat_message_feedback WHERE message_id=?", (message_id,)
        ).fetchone() == (1,)
        connection.execute("DELETE FROM chat_conversations WHERE id=?", (conversation_id,))
        assert connection.execute(
            "SELECT COUNT(*) FROM chat_message_feedback WHERE message_id=?", (message_id,)
        ).fetchone() == (0,)
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_versioned_settings_database_moves_sandbox_and_experience_consent_to_modules(tmp_path, monkeypatch):
    settings_path = tmp_path / "settings.db"
    sandbox_path = tmp_path / "sandbox.db"
    experience_path = tmp_path / "experience.db"
    monkeypatch.setenv("SANDBOX_DB_PATH", str(sandbox_path))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(experience_path))
    with sqlite3.connect(settings_path) as connection:
        assert MigrationRunner(SETTINGS_MIGRATIONS[:-2]).apply(connection) == 5
        connection.execute(
            """UPDATE sandbox_execution_consent
               SET enabled=1,policy_version='sandbox-execution-v1',
                   consented_at='2026-11-30T07:00:00+00:00',revoked_at=NULL,
                   updated_at='2026-11-30T07:00:00+00:00' WHERE id=1"""
        )
        connection.execute(
            """INSERT INTO sandbox_execution_consent_events(
                   event_type,policy_version,created_at
               ) VALUES ('consent_granted','sandbox-execution-v1','2026-11-30T07:00:00+00:00')"""
        )
        connection.execute(
            """UPDATE experience_auto_capture_consent
               SET enabled=1,policy_version='experience-auto-capture-v1',
                   consented_at='2026-11-30T07:01:00+00:00',revoked_at=NULL,
                   updated_at='2026-11-30T07:01:00+00:00' WHERE id=1"""
        )
        connection.execute(
            """INSERT INTO experience_auto_capture_consent_events(
                   event_type,policy_version,created_at
               ) VALUES ('consent_granted','experience-auto-capture-v1','2026-11-30T07:01:00+00:00')"""
        )

    assert initialize_database_file(settings_path, SETTINGS_MIGRATIONS) == 7
    with sqlite3.connect(settings_path) as settings:
        names = {
            row[0] for row in settings.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {
            "sandbox_execution_consent", "sandbox_execution_consent_events",
            "experience_auto_capture_consent", "experience_auto_capture_consent_events",
        } & names
        assert "settings" in names
    with sqlite3.connect(sandbox_path) as sandbox_db:
        assert sandbox_db.execute(
            "SELECT enabled,consented_at FROM sandbox_execution_consent WHERE id=1"
        ).fetchone() == (1,"2026-11-30T07:00:00+00:00")
        assert sandbox_db.execute(
            "SELECT event_type FROM sandbox_execution_consent_events ORDER BY id"
        ).fetchall() == [("consent_granted",)]
    with sqlite3.connect(experience_path) as experience_db:
        assert experience_db.execute(
            "SELECT enabled,consented_at FROM experience_auto_capture_consent WHERE id=1"
        ).fetchone() == (1,"2026-11-30T07:01:00+00:00")
        assert experience_db.execute(
            "SELECT event_type FROM experience_auto_capture_consent_events ORDER BY id"
        ).fetchall() == [("consent_granted",)]



def test_learning_schema_migrates_from_v1_without_losing_rows():
    with sqlite3.connect(":memory:") as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        assert MigrationRunner(LEARNING_MIGRATIONS[:1]).apply(connection) == 1
        job_id = connection.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES ('retained', 'queued', 'user_text')"
        ).lastrowid
        evidence_id = connection.execute(
            """INSERT INTO learning_evidence(
                   job_id, evidence_type, source_ref, content_hash, note
               ) VALUES (?, 'user_text', 'file://lesson.md', 'sha256:abc123', 'source retained')""",
            (job_id,),
        ).lastrowid
        connection.execute(
            "INSERT INTO learning_source_text(job_id, content) VALUES (?, ?)",
            (job_id, "original source text"),
        )
        knowledge_id = connection.execute(
            """INSERT INTO knowledge_items(
                   topic, content, source_kind, version, status, job_id
               ) VALUES ('retained', 'canonical lesson', 'user_text', 1, 'unverified', ?)""",
            (job_id,),
        ).lastrowid
        assessment_id = connection.execute(
            """INSERT INTO assessment_attempts(
                   job_id, answers_json, score, correct_count, question_count
               ) VALUES (?, '["a"]', 100, 1, 1)""",
            (job_id,),
        ).lastrowid
        review_id = connection.execute(
            """INSERT INTO lesson_reviews(
                   job_id, outcomes_json, value_rating, takeaway, issues
               ) VALUES (?, '["useful"]', 5, 'keep this insight', '')""",
            (job_id,),
        ).lastrowid
        path_id = connection.execute(
            "INSERT INTO learning_paths(curriculum_slug, title) VALUES ('retained-path', 'Retained path')"
        ).lastrowid
        path_topic_id = connection.execute(
            """INSERT INTO learning_path_topics(path_id, topic, position, status)
               VALUES (?, 'retained', 0, 'completed')""",
            (path_id,),
        ).lastrowid
        task_id = connection.execute(
            "INSERT INTO task_queue(task_type, payload_json) VALUES ('learning.run_job', ?)",
            (json.dumps({"job_id": job_id}),),
        ).lastrowid
        connection.commit()

        assert MigrationRunner(LEARNING_MIGRATIONS).apply(connection) == LEARNING_MIGRATIONS[-1].version
        assert MigrationRunner(LEARNING_MIGRATIONS).apply(connection) == LEARNING_MIGRATIONS[-1].version
        assert LEARNING_MIGRATIONS[-1].version == 60
        retired_tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        graph_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_knowledge_graph_edges)")}
        browser_columns = {row[1] for row in connection.execute("PRAGMA table_info(browser_learning_courses)")}
        topic_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_path_topics)")}
        release_watch_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_release_watch)")}
        chat_candidate_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_chat_candidates)")}
        research_source_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_research_source_text)")}
        path_coverage_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_path_coverage)")}
        candidate_review_columns = {row[1] for row in connection.execute("PRAGMA table_info(knowledge_candidate_reviews)")}
        assert not {"model_usage_events", "chat_research_runs", "knowledge_sources", "knowledge_chunks"} & retired_tables
        assert {"candidate_id", "candidate_sha256", "review_kind", "verdict", "reviewer_id", "note"} <= candidate_review_columns
        assert not {"learning_experiences", "learning_experience_versions"} & retired_tables
        assert not {"factual_knowledge", "factual_evidence", "factual_tests", "knowledge_relations", "factual_claim_revisions", "factual_knowledge_review_events", "factual_knowledge_manual_reviews", "factual_source_checks", "factual_oracle_reviews", "factual_review_cache"} & retired_tables
        assert {"source_knowledge_id", "target_knowledge_id", "relation_type", "source_url", "source_sha256", "status"} <= graph_columns
        assert {"topic", "cdp_url", "max_lessons", "status"} <= browser_columns
        assert {"applicability_json", "source_urls_json", "hierarchy_path", "depth"} <= topic_columns
        assert {"path_id", "status", "last_checked_at", "next_check_at", "last_source_fingerprint", "last_task_id"} <= release_watch_columns
        assert {"conversation_id", "message_id", "user_message_id", "source_kind", "topic_hint", "content", "content_sha256", "provenance_json", "status"} <= chat_candidate_columns
        assert {"task_id", "path_id", "source_url", "content_sha256", "content", "provenance_json"} <= research_source_columns
        assert {"path_id", "subject_map_json", "release_ledger_json", "unresolved_gaps_json", "coverage_audit_json"} <= path_coverage_columns
        connection.execute(
            """INSERT INTO learning_path_research(
                   path_id, requested_topic, outline_json, outline_sha256, model_name,
                   model_selection_json, source_count, sources_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (path_id, "retained path", "{}", "b" * 64, "gpt-oss:20b", "{}", 3, "[]"),
        )
        connection.execute(
            """INSERT INTO learning_path_coverage(
                   path_id, subject_map_json, release_ledger_json,
                   unresolved_gaps_json, coverage_audit_json
               ) VALUES (?, ?, ?, ?, ?)""",
            (path_id, '["SQL Server"]', "[]", '["missing patch history"]', '{"status":"partial"}'),
        )
        connection.execute(
            """INSERT INTO learning_research_source_text(
                   task_id, path_id, source_url, content_sha256, content, provenance_json
               ) VALUES (?, ?, ?, ?, ?, ?)""",
            (task_id, path_id, "https://archive.example.test/source", "a" * 64, "full source body", "{}"),
        )
        assert connection.execute(
            "SELECT content, path_id FROM learning_research_source_text WHERE task_id=?",
            (task_id,),
        ).fetchone() == ("full source body", path_id)
        assert connection.execute(
            "SELECT subject_map_json, unresolved_gaps_json FROM learning_path_coverage WHERE path_id=?",
            (path_id,),
        ).fetchone() == ('["SQL Server"]', '["missing patch history"]')
        assert connection.execute("SELECT applicability_json, source_urls_json, hierarchy_path, depth FROM learning_path_topics WHERE id=?", (path_topic_id,)).fetchone() == ("{}", "[]", "", 0)
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

        job_columns = {row[1] for row in connection.execute("PRAGMA table_info(learning_jobs)")}
        task_columns = {row[1] for row in connection.execute("PRAGMA table_info(task_queue)")}
        assert {"quality_json", "path_topic_id", "lesson_review_json"} <= job_columns
        assert "dedupe_key" in task_columns
        assert connection.execute(
            "SELECT topic, status, source_kind FROM learning_jobs WHERE id=?", (job_id,)
        ).fetchone() == ("retained", "queued", "user_text")
        assert connection.execute(
            """SELECT evidence_type, source_ref, content_hash, note
               FROM learning_evidence WHERE id=?""",
            (evidence_id,),
        ).fetchone() == ("user_text", "file://lesson.md", "sha256:abc123", "source retained")
        assert connection.execute(
            "SELECT content FROM learning_source_text WHERE job_id=?", (job_id,)
        ).fetchone() == ("original source text",)
        assert connection.execute(
            "SELECT id, content, source_kind, version, status, job_id FROM knowledge_items WHERE id=?",
            (knowledge_id,),
        ).fetchone() == (knowledge_id, "canonical lesson", "user_text", 1, "unverified", job_id)
        assert connection.execute(
            "SELECT id, answers_json, score, correct_count, question_count FROM assessment_attempts WHERE id=?",
            (assessment_id,),
        ).fetchone() == (assessment_id, '["a"]', 100.0, 1, 1)
        assert connection.execute(
            "SELECT id, outcomes_json, value_rating, takeaway, issues FROM lesson_reviews WHERE id=?",
            (review_id,),
        ).fetchone() == (review_id, '["useful"]', 5, "keep this insight", "")
        assert connection.execute(
            "SELECT id, curriculum_slug, title FROM learning_paths WHERE id=?", (path_id,)
        ).fetchone() == (path_id, "retained-path", "Retained path")
        assert connection.execute(
            "SELECT id, path_id, topic, position, status FROM learning_path_topics WHERE id=?",
            (path_topic_id,),
        ).fetchone() == (path_topic_id, path_id, "retained", 0, "completed")
        assert connection.execute(
            "SELECT task_type, payload_json FROM task_queue WHERE id=?", (task_id,)
        ).fetchone() == ("learning.run_job", json.dumps({"job_id": job_id}))
        indexes = {row[1] for row in connection.execute("PRAGMA index_list(task_queue)")}
        assert "idx_task_queue_dedupe_key" in indexes
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(version,) for version in range(1, LEARNING_MIGRATIONS[-1].version + 1)]


def test_registry_exposes_reviewable_canonical_fingerprints():
    settings_fingerprint = fingerprint_for_version(SETTINGS_MIGRATIONS, 1)
    settings_v2 = fingerprint_for_version(SETTINGS_MIGRATIONS, 2)
    settings_v3 = fingerprint_for_version(SETTINGS_MIGRATIONS, 3)
    settings_v4 = fingerprint_for_version(SETTINGS_MIGRATIONS, 4)
    settings_v5 = fingerprint_for_version(SETTINGS_MIGRATIONS, 5)
    learning_v1 = fingerprint_for_version(LEARNING_MIGRATIONS, 1)
    learning_v2 = fingerprint_for_version(LEARNING_MIGRATIONS, 2)
    learning_v3 = fingerprint_for_version(LEARNING_MIGRATIONS, 3)
    learning_v4 = fingerprint_for_version(LEARNING_MIGRATIONS, 4)
    learning_v5 = fingerprint_for_version(LEARNING_MIGRATIONS, 5)
    learning_v6 = fingerprint_for_version(LEARNING_MIGRATIONS, 6)
    learning_v7 = fingerprint_for_version(LEARNING_MIGRATIONS, 7)
    learning_v8 = fingerprint_for_version(LEARNING_MIGRATIONS, 8)
    learning_v9 = fingerprint_for_version(LEARNING_MIGRATIONS, 9)
    learning_v10 = fingerprint_for_version(LEARNING_MIGRATIONS, 10)
    learning_v11 = fingerprint_for_version(LEARNING_MIGRATIONS, 11)
    learning_v12 = fingerprint_for_version(LEARNING_MIGRATIONS, 12)
    learning_v13 = fingerprint_for_version(LEARNING_MIGRATIONS, 13)
    learning_v14 = fingerprint_for_version(LEARNING_MIGRATIONS, 14)
    learning_v15 = fingerprint_for_version(LEARNING_MIGRATIONS, 15)
    learning_v16 = fingerprint_for_version(LEARNING_MIGRATIONS, 16)
    learning_v17 = fingerprint_for_version(LEARNING_MIGRATIONS, 17)
    learning_v18 = fingerprint_for_version(LEARNING_MIGRATIONS, 18)
    learning_v19 = fingerprint_for_version(LEARNING_MIGRATIONS, 19)
    learning_v20 = fingerprint_for_version(LEARNING_MIGRATIONS, 20)
    learning_v21 = fingerprint_for_version(LEARNING_MIGRATIONS, 21)
    learning_v22 = fingerprint_for_version(LEARNING_MIGRATIONS, 22)
    learning_v23 = fingerprint_for_version(LEARNING_MIGRATIONS, 23)
    learning_v24 = fingerprint_for_version(LEARNING_MIGRATIONS, 24)
    learning_v25 = fingerprint_for_version(LEARNING_MIGRATIONS, 25)
    learning_v26 = fingerprint_for_version(LEARNING_MIGRATIONS, 26)
    learning_v27 = fingerprint_for_version(LEARNING_MIGRATIONS, 27)
    learning_v28 = fingerprint_for_version(LEARNING_MIGRATIONS, 28)
    learning_v29 = fingerprint_for_version(LEARNING_MIGRATIONS, 29)
    learning_v30 = fingerprint_for_version(LEARNING_MIGRATIONS, 30)
    learning_v31 = fingerprint_for_version(LEARNING_MIGRATIONS, 31)
    learning_v32 = fingerprint_for_version(LEARNING_MIGRATIONS, 32)
    learning_v33 = fingerprint_for_version(LEARNING_MIGRATIONS, 33)
    learning_v34 = fingerprint_for_version(LEARNING_MIGRATIONS, 34)
    learning_v35 = fingerprint_for_version(LEARNING_MIGRATIONS, 35)
    learning_v36 = fingerprint_for_version(LEARNING_MIGRATIONS, 36)
    learning_v37 = fingerprint_for_version(LEARNING_MIGRATIONS, 37)
    learning_v38 = fingerprint_for_version(LEARNING_MIGRATIONS, 38)
    learning_v39 = fingerprint_for_version(LEARNING_MIGRATIONS, 39)
    learning_v40 = fingerprint_for_version(LEARNING_MIGRATIONS, 40)

    assert len(settings_fingerprint) == len(settings_v2) == len(settings_v3) == len(settings_v4) == len(settings_v5) == 64
    assert len({settings_fingerprint, settings_v2, settings_v3, settings_v4, settings_v5}) == 5
    assert len(learning_v1) == len(learning_v2) == len(learning_v3) == len(learning_v4) == len(learning_v5) == len(learning_v6) == len(learning_v7) == 64
    assert len(learning_v20) == len(learning_v21) == len(learning_v22) == len(learning_v23) == len(learning_v24) == len(learning_v25) == len(learning_v26) == len(learning_v27) == len(learning_v28) == len(learning_v29) == len(learning_v30) == len(learning_v31) == len(learning_v32) == len(learning_v33) == len(learning_v34) == len(learning_v35) == len(learning_v36) == len(learning_v37) == len(learning_v38) == len(learning_v39) == len(learning_v40) == 64
    # Versions 39 and 40 add distinct schema changes; all 40 canonical states must differ.
    assert len({learning_v1, learning_v2, learning_v3, learning_v4, learning_v5, learning_v6, learning_v7, learning_v8, learning_v9, learning_v10, learning_v11, learning_v12, learning_v13, learning_v14, learning_v15, learning_v16, learning_v17, learning_v18, learning_v19, learning_v20, learning_v21, learning_v22, learning_v23, learning_v24, learning_v25, learning_v26, learning_v27, learning_v28, learning_v29, learning_v30, learning_v31, learning_v32, learning_v33, learning_v34, learning_v35, learning_v36, learning_v37, learning_v38, learning_v39, learning_v40}) == 40



def _create_untracked_schema(migrations, version):
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    for migration in migrations:
        if migration.version > version:
            break
        for statement in migration.statements:
            connection.execute(statement)
    connection.commit()
    return connection


def test_known_legacy_v1_schema_is_baselined_then_upgraded():
    with _create_untracked_schema(LEARNING_MIGRATIONS, 1) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None
        assert initialize_connection(connection, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
        history = connection.execute(
            "SELECT version, baseline_fingerprint FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert [row[0] for row in history] == list(range(1, LEARNING_MIGRATIONS[-1].version + 1))
        assert len(history[0][1]) == 64
        assert all(row[1] is None for row in history[1:])
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_known_v4_schema_is_baselined_then_upgraded():
    with _create_untracked_schema(LEARNING_MIGRATIONS, 4) as connection:
        expected_v4 = fingerprint_for_version(LEARNING_MIGRATIONS, 4)
        assert schema_fingerprint(connection) == expected_v4
        assert initialize_connection(connection, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
        history = connection.execute(
            "SELECT version, baseline_fingerprint FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert history == [(4, expected_v4)] + [(version, None) for version in range(5, LEARNING_MIGRATIONS[-1].version + 1)]


def test_known_v5_schema_is_baselined_then_upgraded():
    with _create_untracked_schema(LEARNING_MIGRATIONS, 5) as connection:
        expected_v5 = fingerprint_for_version(LEARNING_MIGRATIONS, 5)
        assert initialize_connection(connection, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
        history = connection.execute(
            "SELECT version, baseline_fingerprint FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert history == [(5, expected_v5)] + [(version, None) for version in range(6, LEARNING_MIGRATIONS[-1].version + 1)]


def test_known_v6_schema_is_baselined_then_upgraded():
    with _create_untracked_schema(LEARNING_MIGRATIONS, 6) as connection:
        expected_v6 = fingerprint_for_version(LEARNING_MIGRATIONS, 6)
        assert initialize_connection(connection, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
        history = connection.execute(
            "SELECT version, baseline_fingerprint FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert history == [(6, expected_v6)] + [(version, None) for version in range(7, LEARNING_MIGRATIONS[-1].version + 1)]


def test_known_v7_schema_is_baselined_then_upgraded():
    with _create_untracked_schema(LEARNING_MIGRATIONS, 7) as connection:
        expected_v7 = fingerprint_for_version(LEARNING_MIGRATIONS, 7)
        assert initialize_connection(connection, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
        history = connection.execute(
            "SELECT version, baseline_fingerprint FROM schema_migrations ORDER BY version"
        ).fetchall()
        assert history == [(7, expected_v7)] + [(version, None) for version in range(8, LEARNING_MIGRATIONS[-1].version + 1)]


def test_unknown_schema_is_not_mutated_or_auto_adopted():
    with sqlite3.connect(":memory:") as connection:
        connection.execute("CREATE TABLE unknown_table (id INTEGER PRIMARY KEY)")
        connection.commit()
        with pytest.raises(UntrackedSchemaError, match="does not match"):
            initialize_connection(connection, LEARNING_MIGRATIONS)
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='unknown_table'"
        ).fetchone() == ("unknown_table",)


def test_schema_fingerprint_ignores_column_order_but_preserves_constraints():
    with sqlite3.connect(":memory:") as first, sqlite3.connect(":memory:") as second:
        first.execute(
            "CREATE TABLE sample (id INTEGER PRIMARY KEY, left_value TEXT, "
            "right_value INTEGER, CHECK(right_value >= 0))"
        )
        second.execute(
            "CREATE TABLE IF NOT EXISTS sample (right_value INTEGER, left_value TEXT, "
            "id INTEGER PRIMARY KEY, CHECK (right_value >= 0))"
        )
        assert schema_fingerprint(first) == schema_fingerprint(second)

    with sqlite3.connect(":memory:") as different:
        different.execute(
            "CREATE TABLE sample (id INTEGER PRIMARY KEY, left_value TEXT, "
            "right_value INTEGER, CHECK(right_value > 0))"
        )
        with sqlite3.connect(":memory:") as reference:
            reference.execute(
                "CREATE TABLE sample (id INTEGER PRIMARY KEY, left_value TEXT, "
                "right_value INTEGER, CHECK(right_value >= 0))"
            )
            assert schema_fingerprint(different) != schema_fingerprint(reference)



def test_current_application_schema_matches_registered_baseline(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    task_manager.initialize_task_store()

    with db.settings_connection() as connection:
        assert schema_fingerprint(connection) == fingerprint_for_version(
            SETTINGS_MIGRATIONS, SETTINGS_MIGRATIONS[-1].version
        )
    with db.learning_connection() as connection:
        applied = [
            (int(row["version"]), str(row["migration_name"]), str(row["checksum"]))
            for row in connection.execute(
                "SELECT version, migration_name, checksum FROM module_schema_migrations ORDER BY version"
            ).fetchall()
        ]
        expected = [
            (migration.version, migration.name, migration.checksum)
            for migration in MODULE_LEARNING_MIGRATIONS
        ]
        assert applied == expected
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []



def test_file_initializer_backs_up_legacy_database_before_upgrade(tmp_path):
    path = tmp_path / "learning.db"
    with sqlite3.connect(path) as connection:
        for statement in LEARNING_MIGRATIONS[0].statements:
            connection.execute(statement)
        connection.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES (?, ?, ?)",
            ("preserve me", "queued", "test"),
        )

    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    backups = list(tmp_path.glob("learning.db.pre-migration-*.bak"))
    assert len(backups) == 1

    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute(
            "SELECT topic, status FROM learning_jobs"
        ).fetchone() == ("preserve me", "queued")
        assert backup.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None

    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT topic, status FROM learning_jobs"
        ).fetchone() == ("preserve me", "queued")
        assert connection.execute(
            "SELECT MAX(version) FROM schema_migrations"
        ).fetchone()[0] == LEARNING_MIGRATIONS[-1].version


def test_browser_learning_retry_migration_preserves_existing_courses():
    with sqlite3.connect(":memory:") as connection:
        assert MigrationRunner(LEARNING_MIGRATIONS[:40]).apply(connection) == 40
        connection.execute(
            """INSERT INTO browser_learning_courses(topic, cdp_url, max_lessons, status)
               VALUES (?, ?, ?, ?)""",
            ("preserve during retry migration", "http://127.0.0.1:9222", 2, "interrupted"),
        )
        connection.commit()

        assert MigrationRunner(LEARNING_MIGRATIONS).apply(connection) == LEARNING_MIGRATIONS[-1].version

        row = connection.execute(
            """SELECT topic, status, retry_count, next_retry_at
               FROM browser_learning_courses"""
        ).fetchone()
        assert row == ("preserve during retry migration", "interrupted", 0, None)
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_file_initializer_does_not_make_backup_after_migration_is_current(tmp_path):
    path = tmp_path / "learning.db"
    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    assert list(tmp_path.glob("learning.db.pre-migration-*.bak")) == []


def test_file_initializer_backs_up_but_does_not_adopt_unknown_schema(tmp_path):
    path = tmp_path / "unknown.db"
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE unknown_table (id INTEGER PRIMARY KEY)")
        connection.execute("INSERT INTO unknown_table(id) VALUES (42)")

    with pytest.raises(UntrackedSchemaError, match="does not match") as error:
        initialize_database_file(path, LEARNING_MIGRATIONS)

    assert f"Database path: {path.resolve()}" in str(error.value)
    assert "The existing database was not migrated or modified." in str(error.value)
    assert "Verified pre-migration backup:" in str(error.value)
    assert "Observed schema fingerprint:" in str(error.value)
    assert "scripts/inspect_sqlite_schema.py" in str(error.value)
    assert "--kind learning" in str(error.value)
    assert "Do not reset" in str(error.value)
    backups = list(tmp_path.glob("unknown.db.pre-migration-*.bak"))
    assert len(backups) == 1
    assert str(backups[0].resolve()) in str(error.value)
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT id FROM unknown_table").fetchone() == (42,)
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None



def test_migration_runner_rejects_out_of_band_schema_drift():
    with sqlite3.connect(":memory:") as connection:
        runner = MigrationRunner(LEARNING_MIGRATIONS)
        assert runner.apply(connection) == LEARNING_MIGRATIONS[-1].version
        connection.execute("DROP INDEX idx_task_queue_ready")
        with pytest.raises(MigrationError, match="does not match the registered migration history"):
            runner.apply(connection)



def test_restore_backup_requires_opt_in_to_replace_and_restores_verified_file(tmp_path):
    path = tmp_path / "learning.db"
    with sqlite3.connect(path) as connection:
        for statement in LEARNING_MIGRATIONS[0].statements:
            connection.execute(statement)
        connection.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES (?, ?, ?)",
            ("restore me", "queued", "test"),
        )
    # sqlite3.Connection's context manager commits but does not close the handle.
    # Windows cannot replace a database file while this connection remains open.
    connection.close()

    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    backup = next(tmp_path.glob("learning.db.pre-migration-*.bak"))
    with pytest.raises(FileExistsError, match="overwrite=True"):
        restore_database_backup(backup, path)

    restored = restore_database_backup(backup, path, overwrite=True)
    assert restored == path
    with sqlite3.connect(path) as connection:
        assert connection.execute(
            "SELECT topic, status FROM learning_jobs"
        ).fetchone() == ("restore me", "queued")
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def _create_observed_legacy_learning_database(path, *, invalid_experience_status=None):
    """Reconstruct the reviewed target-host schema shape for migration regression tests."""
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = OFF")
        MigrationRunner(LEARNING_MIGRATIONS[:5]).apply(connection)
        connection.execute("DROP TABLE learning_experience_versions")
        connection.execute("DROP TABLE learning_experiences")
        connection.execute("DROP TABLE task_queue")
        connection.execute("DROP TABLE schema_migrations")
        connection.execute(
            """CREATE TABLE learning_experiences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                problem TEXT NOT NULL,
                hypothesis TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'identified',
                source_evidence_json TEXT NOT NULL DEFAULT '[]',
                test_plan_json TEXT NOT NULL DEFAULT '[]',
                test_results_json TEXT NOT NULL DEFAULT '[]',
                takeaway TEXT NOT NULL DEFAULT '',
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_learning_experiences_topic ON learning_experiences(topic, id DESC)"
        )
        connection.execute(
            "CREATE INDEX idx_learning_experiences_status ON learning_experiences(status, id DESC)"
        )
        connection.execute(
            """CREATE TABLE learning_experience_versions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                experience_id INTEGER NOT NULL REFERENCES learning_experiences(id) ON DELETE CASCADE,
                version INTEGER NOT NULL, topic TEXT NOT NULL, problem TEXT NOT NULL,
                hypothesis TEXT NOT NULL, status TEXT NOT NULL,
                source_evidence_json TEXT NOT NULL, test_plan_json TEXT NOT NULL,
                test_results_json TEXT NOT NULL, takeaway TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(experience_id, version)
            )"""
        )
        connection.execute(
            "CREATE INDEX idx_experience_versions_lookup ON learning_experience_versions(experience_id, version DESC)"
        )
        connection.execute(
            """CREATE TABLE chat_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                answer TEXT NOT NULL,
                rating TEXT NOT NULL CHECK(rating IN ('helpful','unhelpful')),
                correction TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE knowledge_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL UNIQUE, title TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                license_note TEXT NOT NULL DEFAULT 'Reuse terms not independently reviewed; retain source attribution.',
                status TEXT NOT NULL DEFAULT 'indexed',
                fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        connection.execute(
            """CREATE TABLE knowledge_chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
                chunk_index INTEGER NOT NULL, content TEXT NOT NULL,
                embedding_json TEXT, embedding_model TEXT,
                UNIQUE(source_id, chunk_index)
            )"""
        )
        connection.execute("CREATE VIRTUAL TABLE knowledge_chunks_fts USING fts5(content)")
        connection.execute("CREATE INDEX idx_chat_feedback_rating ON chat_feedback(rating, id DESC)")
        connection.execute(
            "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)"
        )
        if invalid_experience_status is not None:
            connection.execute(
                "INSERT INTO learning_experiences(topic, problem, status) VALUES (?, ?, ?)",
                ("legacy status fixture", "test migration rollback", invalid_experience_status),
            )
        connection.commit()
    connection.close()
    return path


def _seed_observed_legacy_learning_data(path):
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        path_id = connection.execute(
            "INSERT INTO learning_paths(curriculum_slug, title) VALUES ('legacy-path', 'Legacy path')"
        ).lastrowid
        topic_id = connection.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position, status) VALUES (?, 'legacy topic', 0, 'completed')",
            (path_id,),
        ).lastrowid
        job_id = connection.execute(
            """INSERT INTO learning_jobs(topic, status, source_kind, quality_json, path_topic_id, lesson_review_json)
               VALUES ('legacy topic', 'succeeded', 'user_text', '{}', ?, '{}')""",
            (topic_id,),
        ).lastrowid
        connection.execute(
            "INSERT INTO learning_evidence(job_id, evidence_type, source_ref, content_hash, note) VALUES (?, 'url', 'https://example.test/source', 'abc', 'retained')",
            (job_id,),
        )
        connection.execute(
            "INSERT INTO learning_source_text(job_id, content) VALUES (?, 'legacy source body')",
            (job_id,),
        )
        connection.execute(
            "INSERT INTO knowledge_items(topic, content, source_kind, version, status, job_id) VALUES ('legacy topic', 'legacy lesson', 'user_text', 1, 'unverified', ?)",
            (job_id,),
        )
        connection.execute(
            "INSERT INTO assessment_attempts(job_id, answers_json, score, correct_count, question_count) VALUES (?, '[\"a\"]', 100, 1, 1)",
            (job_id,),
        )
        connection.execute(
            "INSERT INTO lesson_reviews(job_id, outcomes_json, value_rating, takeaway, issues) VALUES (?, '[\"useful\"]', 5, 'retain review', '')",
            (job_id,),
        )
        experience_id = connection.execute(
            "INSERT INTO learning_experiences(topic, problem, status, takeaway) VALUES ('legacy experience', 'legacy problem', 'verified', 'keep')"
        ).lastrowid
        connection.execute(
            """INSERT INTO learning_experience_versions(
                   experience_id, version, topic, problem, hypothesis, status,
                   source_evidence_json, test_plan_json, test_results_json, takeaway
               ) VALUES (?, 1, 'legacy experience', 'legacy problem', '', 'verified', '[]', '[]', '[]', 'keep')""",
            (experience_id,),
        )
        connection.execute(
            "INSERT INTO chat_feedback(query, answer, rating, correction) VALUES ('q', 'a', 'unhelpful', 'corrected')"
        )
        # Simulate deleted tail rows so migration must preserve the sequence high-water mark.
        connection.execute(
            "UPDATE sqlite_sequence SET seq = 80 WHERE name = 'chat_feedback'"
        )
        source_id = connection.execute(
            "INSERT INTO knowledge_sources(url, title, content_hash) VALUES ('https://example.test/knowledge', 'Legacy source', 'sha256-test')"
        ).lastrowid
        connection.execute(
            "INSERT INTO knowledge_chunks(source_id, chunk_index, content, embedding_json, embedding_model) VALUES (?, 0, 'legacychunk searchable text', NULL, NULL)",
            (source_id,),
        )
        connection.commit()
    connection.close()


def test_observed_legacy_learning_fixture_matches_reviewed_fingerprint(tmp_path):
    path = _create_observed_legacy_learning_database(tmp_path / "learning.db")
    with sqlite3.connect(path) as connection:
        assert schema_fingerprint(connection) == LEGACY_LEARNING_SCHEMA_FINGERPRINT
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []


def test_observed_legacy_learning_schema_migrates_with_backup_and_row_preservation(tmp_path, monkeypatch):
    from app.modules.experience import records
    path = _create_observed_legacy_learning_database(tmp_path / "learning.db")
    _seed_observed_legacy_learning_data(path)
    knowledge_path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    experience_path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(experience_path))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))

    version = initialize_database_file(path, LEARNING_MIGRATIONS)

    assert version == LEARNING_MIGRATIONS[-1].version
    backups = list(tmp_path.glob("learning.db.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert schema_fingerprint(backup) == LEGACY_LEARNING_SCHEMA_FINGERPRINT
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with sqlite3.connect(path) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert connection.execute("SELECT content FROM knowledge_items").fetchone() == ("legacy lesson",)
        assert connection.execute("SELECT correction FROM chat_feedback").fetchone() == ("corrected",)
        assert connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'chat_feedback'"
        ).fetchone() == (80,)
        remaining_tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {"knowledge_sources", "knowledge_chunks", "knowledge_chunks_fts"} & remaining_tables
        remaining = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {"learning_experiences", "learning_experience_versions"} & remaining
        assert connection.execute(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).fetchall() == [(migration_version,) for migration_version in range(1, version + 1)]
    with sqlite3.connect(knowledge_path) as knowledge:
        assert knowledge.execute("SELECT content FROM knowledge_chunks").fetchone() == ("legacychunk searchable text",)
        assert knowledge.execute(
            "SELECT content FROM knowledge_chunks_fts WHERE knowledge_chunks_fts MATCH 'legacychunk'"
        ).fetchone() == ("legacychunk searchable text",)
    experience_record = records.get_experience(1)
    assert experience_record["topic"] == "legacy experience"
    assert experience_record["takeaway"] == "keep"


def test_versioned_learning_database_moves_source_index_before_dropping_legacy_tables(tmp_path, monkeypatch):
    path = tmp_path / "learning-versioned.db"
    knowledge_path = tmp_path / "knowledge-versioned.db"
    llm_runtime_path = tmp_path / "llm-runtime-versioned.db"
    chat_audit_path = tmp_path / "chat-audit-versioned.db"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    monkeypatch.setenv("LLM_RUNTIME_DB_PATH", str(llm_runtime_path))
    monkeypatch.setenv("CHAT_MODULE_AUDIT_DB_PATH", str(chat_audit_path))
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        assert MigrationRunner(LEARNING_MIGRATIONS[:-12]).apply(connection) == LEARNING_MIGRATIONS[-13].version
        source_id = connection.execute(
            "INSERT INTO knowledge_sources(url,title,content_hash) VALUES (?,?,?)",
            ("https://example.test/versioned", "Versioned source", "versioned-hash"),
        ).lastrowid
        chunk_id = connection.execute(
            "INSERT INTO knowledge_chunks(source_id,chunk_index,content) VALUES (?,?,?)",
            (source_id, 0, "versioned source chunk"),
        ).lastrowid
        connection.execute(
            "INSERT INTO knowledge_chunks_fts(rowid,content) VALUES (?,?)",
            (chunk_id, "versioned source chunk"),
        )
        task_id = connection.execute(
            "INSERT INTO task_queue(task_type,payload_json) VALUES ('test.telemetry','{}')"
        ).lastrowid
        connection.execute(
            """INSERT INTO model_usage_events(
                   task_id,purpose,model_name,prompt_tokens,completion_tokens,
                   total_duration_ns,estimated_cost_microusd
               ) VALUES (?,?,?,?,?,?,?)""",
            (task_id,"chat","legacy-model",11,7,123456,19),
        )
        connection.execute(
            """INSERT INTO chat_research_runs(
                   query_sha256,answer_sha256,route,source_count,sources_json,
                   review_status,review_summary_json,memory_refs_json,duration_ms
               ) VALUES (?,?,?,?,?,?,?,?,?)""",
            ("a" * 64,"b" * 64,"technical_research",1,"[]","passed_model_assisted","{}","[]",25),
        )

    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    with sqlite3.connect(path) as learning:
        names = {
            row[0] for row in learning.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert not {"knowledge_sources", "knowledge_chunks", "knowledge_chunks_fts", "model_usage_events", "chat_research_runs"} & names
    with sqlite3.connect(knowledge_path) as knowledge:
        assert knowledge.execute(
            "SELECT title FROM knowledge_sources WHERE url=?",
            ("https://example.test/versioned",),
        ).fetchone() == ("Versioned source",)
        assert knowledge.execute(
            "SELECT content FROM knowledge_chunks_fts WHERE knowledge_chunks_fts MATCH 'versioned'",
        ).fetchone() == ("versioned source chunk",)
    with sqlite3.connect(llm_runtime_path) as llm_runtime:
        assert llm_runtime.execute(
            "SELECT task_id,model_name,prompt_tokens,completion_tokens,estimated_cost_microusd FROM model_usage_events"
        ).fetchone() == (task_id,"legacy-model",11,7,19)
        assert llm_runtime.execute("PRAGMA foreign_key_list(model_usage_events)").fetchall() == []
    with sqlite3.connect(chat_audit_path) as chat_audit:
        assert chat_audit.execute(
            "SELECT query_sha256,answer_sha256,review_status,duration_ms FROM chat_research_runs"
        ).fetchone() == ("a" * 64,"b" * 64,"passed_model_assisted",25)



def test_legacy_learning_migration_failure_preserves_original_database_bytes(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    path = _create_observed_legacy_learning_database(
        tmp_path / "learning.db", invalid_experience_status="unknown-status"
    )
    before = path.read_bytes()

    with pytest.raises(UntrackedSchemaError, match="verified backup") as error:
        initialize_database_file(path, LEARNING_MIGRATIONS)

    assert str(path) in str(error.value)
    assert path.read_bytes() == before
    backups = list(tmp_path.glob("learning.db.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(path) as connection:
        assert schema_fingerprint(connection) == LEGACY_LEARNING_SCHEMA_FINGERPRINT
        assert connection.execute("SELECT status FROM learning_experiences").fetchone() == ("unknown-status",)
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None


def test_application_database_initializer_migrates_observed_legacy_learning_store(tmp_path, monkeypatch):
    from app.modules.experience import records
    """Exercise the exact db.init_databases() startup path with a disposable legacy DB."""
    settings_path = tmp_path / "settings.db"
    learning_path = _create_observed_legacy_learning_database(tmp_path / "learning.db")
    _seed_observed_legacy_learning_data(learning_path)
    monkeypatch.setattr(db.defaults, "settings_db_path", str(settings_path))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(learning_path))
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))

    db.init_databases()

    with sqlite3.connect(learning_path) as connection:
        assert connection.execute(
            "SELECT MAX(version) FROM schema_migrations"
        ).fetchone()[0] == LEARNING_MIGRATIONS[-1].version
        assert connection.execute(
            "SELECT content FROM knowledge_items"
        ).fetchone() == ("legacy lesson",)
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []

    assert list(tmp_path.glob("learning.db.pre-migration-*.bak"))
    assert records.get_experience(1)["topic"] == "legacy experience"
    assert db.get_settings()



def test_release_watch_migration_seeds_existing_researched_curricula_without_changing_them():
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        assert MigrationRunner(LEARNING_MIGRATIONS[:43]).apply(connection) == 43
        path_id = connection.execute(
            "INSERT INTO learning_paths(curriculum_slug, title) VALUES ('legacy-course', 'Legacy course')"
        ).lastrowid
        outline = json.dumps({"title": "Legacy course", "topics": ["Old lesson"]})
        connection.execute(
            """INSERT INTO learning_path_research(
                   path_id, requested_topic, outline_json, outline_sha256,
                   model_name, model_selection_json, source_count, sources_json
               ) VALUES (?, 'Python', ?, ?, 'gpt-oss:20b', '{}', 3, '[]')""",
            (path_id, outline, "a" * 64),
        )
        connection.commit()

        assert MigrationRunner(LEARNING_MIGRATIONS).apply(connection) == LEARNING_MIGRATIONS[-1].version
        watch = connection.execute(
            "SELECT status, last_source_fingerprint, last_task_id FROM learning_release_watch WHERE path_id=?",
            (path_id,),
        ).fetchone()
        saved = connection.execute(
            "SELECT requested_topic, outline_json, outline_sha256 FROM learning_path_research WHERE path_id=?",
            (path_id,),
        ).fetchone()
        assert tuple(watch) == ("active", "", None)
        assert saved["requested_topic"] == "Python"
        assert saved["outline_json"] == outline
        assert saved["outline_sha256"] == "a" * 64
    finally:
        connection.close()



def test_learning_module_private_database_no_longer_owns_self_improvement_tables(tmp_path, monkeypatch):
    from app.modules.learning.infrastructure.database import connect, initialize_store
    from app.modules.learning.infrastructure.migrations import (
        LEARNING_MIGRATIONS as PRIVATE_LEARNING_MIGRATIONS,
    )

    monkeypatch.setenv(
        "LEARNING_MODULE_DB_PATH", str(tmp_path / "learning-module.sqlite3")
    )
    initialize_store(PRIVATE_LEARNING_MIGRATIONS)
    with closing(connect()) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert "self_improvement_proposals" not in tables
    assert "self_improvement_events" not in tables


def test_versioned_learning_database_moves_all_experience_data_before_drop(tmp_path, monkeypatch):
    from app.modules.experience import embedding_cache, feedback, records, source_checks

    learning_path = tmp_path / "learning.sqlite3"
    experience_path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(experience_path))
    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS[:-9]) == LEARNING_MIGRATIONS[-10].version

    with closing(sqlite3.connect(learning_path)) as connection:
        with connection:
            experience_id = connection.execute(
                """INSERT INTO learning_experiences(
                       topic,problem,hypothesis,status,source_evidence_json,
                       test_plan_json,test_results_json,takeaway
                   ) VALUES ('module migration','preserve all evidence','testable hypothesis',
                             'failed','[]','[]','[]','legacy warning')"""
            ).lastrowid
            connection.execute(
                """INSERT INTO learning_experience_versions(
                       id,experience_id,version,topic,problem,hypothesis,status,
                       source_evidence_json,test_plan_json,test_results_json,takeaway
                   ) VALUES (12,?,1,'module migration','preserve all evidence',
                             'testable hypothesis','identified','[]','[]','[]','old snapshot')""",
                (experience_id,),
            )
            connection.execute(
                """INSERT INTO learning_experience_embeddings(
                       experience_id, experience_version, model, dimensions, embedding_json
                   ) VALUES (?, 1, 'legacy-model', 2, '[0.25,0.75]')""",
                (experience_id,),
            )
            connection.execute(
                """INSERT INTO learning_experience_source_checks(
                       experience_id,experience_version,source_url,outcome,
                       content_sha256,title,checked_at
                   ) VALUES (?,1,'https://docs.example.org/source','baseline',?,'Guide','2026-01-01T00:00:00Z')""",
                (experience_id, "a" * 64),
            )
            connection.execute(
                """INSERT INTO learning_experience_feedback(experience_id,rating,updated_at)
                   VALUES (?,1,'2026-01-01T00:00:00Z')""",
                (experience_id,),
            )

    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version

    with closing(sqlite3.connect(learning_path)) as connection:
        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert not {
        "learning_experiences", "learning_experience_versions",
        "learning_experience_embeddings", "learning_experience_source_checks",
        "learning_experience_feedback",
    } & tables
    assert records.get_experience(int(experience_id))["problem"] == "preserve all evidence"
    assert records.list_experience_versions(int(experience_id))[0]["version"] == 1
    assert embedding_cache.get_cached_embeddings(
        [(int(experience_id), 1)], "legacy-model"
    ) == {(int(experience_id), 1): [0.25, 0.75]}
    assert source_checks.list_source_checks(int(experience_id))[0]["outcome"] == "baseline"
    assert feedback.get_feedback_map([int(experience_id)])[int(experience_id)]["rating"] == 1


def test_versioned_learning_database_moves_factual_source_history_to_knowledge(tmp_path, monkeypatch):
    from app import factual_knowledge
    from app.modules.knowledge import database as knowledge_database
    from app.modules.knowledge import source_checks as knowledge_source_checks

    learning_path = tmp_path / "learning.sqlite3"
    knowledge_path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS[:-4]) == LEARNING_MIGRATIONS[-5].version

    with closing(sqlite3.connect(learning_path)) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            knowledge_id = factual_knowledge.create_claim(
                connection, "A factual claim with source evidence", environment_version="3.12"
            )
            connection.execute(
                """INSERT INTO factual_source_revalidation_history(
                       knowledge_id,source_ref,outcome,current_content_sha256,
                       evidence_excerpt_sha256,error_kind,checked_at
                   ) VALUES (?,?,'baseline',?,?, '', '2026-01-01T00:00:00Z')""",
                (knowledge_id, "https://docs.example.org/reference", "a" * 64, "b" * 64),
            )

    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version

    with closing(sqlite3.connect(learning_path)) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='factual_source_revalidation_history'"
        ).fetchone() is None

    history = knowledge_source_checks.list_source_checks(int(knowledge_id))
    assert len(history) == 1
    assert history[0]["outcome"] == "baseline"
    assert history[0]["current_content_sha256"] == "a" * 64
    with knowledge_database.connection() as connection:
        assert connection.execute("PRAGMA foreign_key_list(knowledge_source_revalidation_history)").fetchall() == []



def test_learning_escalation_migration_removes_cross_database_task_foreign_key_without_data_loss(tmp_path):
    path = tmp_path / "learning.sqlite3"
    assert initialize_database_file(path, LEARNING_MIGRATIONS[:-1]) == LEARNING_MIGRATIONS[-2].version

    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            connection.execute(
                """INSERT INTO learning_jobs(id, topic, status, source_kind)
                   VALUES (1, 'migration preservation', 'failed', 'model_knowledge_no_external_source')"""
            )
            connection.execute(
                """INSERT INTO task_queue(
                       id, task_type, payload_json, status
                   ) VALUES (1, 'learning.run_job', '{"job_id":1}', 'failed')"""
            )
            connection.execute(
                """INSERT INTO learning_escalations(
                       id, task_id, job_id, reason, attempts, max_attempts, error_summary
                   ) VALUES (7, 1, 1, 'permanent_failure', 1, 3, 'preserve this record')"""
            )

    assert initialize_database_file(path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version
    with closing(sqlite3.connect(path)) as connection:
        connection.row_factory = sqlite3.Row
        saved = connection.execute(
            "SELECT * FROM learning_escalations WHERE id=7"
        ).fetchone()
        foreign_keys = connection.execute(
            "PRAGMA foreign_key_list(learning_escalations)"
        ).fetchall()
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()

    assert dict(saved)["task_id"] == 1
    assert saved["error_summary"] == "preserve this record"
    assert {row["table"] for row in foreign_keys} == {"learning_jobs"}
    assert violations == []

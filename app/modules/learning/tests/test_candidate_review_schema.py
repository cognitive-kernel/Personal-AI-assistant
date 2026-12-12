from app.modules.learning.infrastructure.database import connection
from app.modules.learning.infrastructure.migrations import LEARNING_MIGRATIONS, initialize_learning_store


def test_candidate_review_tables_are_owned_by_learning_module(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    initialize_learning_store()

    with connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {
            "temporary_knowledge_candidates",
            "learning_candidate_channel_runs",
            "knowledge_review_evidence",
            "knowledge_peer_consultations",
            "knowledge_review_attempts",
            "knowledge_candidate_reviews",
        } <= tables
        candidate_columns = {
            row["name"] for row in conn.execute(
                "PRAGMA table_info(temporary_knowledge_candidates)"
            ).fetchall()
        }
        assert {
            "trust_level", "learning_status", "supersedes_candidate_id",
            "replaced_by_candidate_id",
        } <= candidate_columns
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_candidate_review_schema_migration_is_repeatable(tmp_path, monkeypatch):
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(tmp_path / "learning.sqlite3"))
    initialize_learning_store()
    initialize_learning_store()
    with connection() as conn:
        version = conn.execute(
            "SELECT MAX(version) FROM module_schema_migrations"
        ).fetchone()[0]
    assert version == LEARNING_MIGRATIONS[-1].version

from __future__ import annotations

import sqlite3
import tomllib
from pathlib import Path

try:
    from learning_module.infrastructure.migrations import (
        LEARNING_MIGRATIONS,
        initialize_learning_store,
    )
except ModuleNotFoundError:
    # The repository-level schema audit imports this test before the module is installed.
    from app.modules.learning.infrastructure.migrations import (
        LEARNING_MIGRATIONS,
        initialize_learning_store,
    )

LEARNING_TABLES = {
    "assessment_attempts",
    "assessment_semantic_reviews",
    "browser_learning_courses",
    "browser_learning_lessons",
    "browser_learning_worker_lease",
    "curriculum_update_proposals",
    "learning_candidate_channel_runs",
    "learning_chat_candidates",
    "learning_escalations",
    "learning_evidence",
    "learning_global_budget_reservations",
    "learning_global_daily_budgets",
    "learning_jobs",
    "knowledge_items",
    "temporary_knowledge_candidates",
    "knowledge_review_evidence",
    "knowledge_peer_consultations",
    "knowledge_review_attempts",
    "knowledge_candidate_reviews",
    "knowledge_items",
    "temporary_knowledge_candidates",
    "knowledge_review_evidence",
    "knowledge_peer_consultations",
    "knowledge_review_attempts",
    "knowledge_candidate_reviews",
    "learning_knowledge_graph_edges",
    "learning_path_coverage",
    "learning_path_research",
    "learning_path_topics",
    "learning_paths",
    "learning_pipeline_budget_reservations",
    "learning_pipeline_budgets",
    "learning_release_watch",
    "learning_research_source_text",
    "learning_review_events",
    "learning_review_schedule",
    "learning_source_snapshots",
    "learning_source_sync_events",
    "learning_source_text",
    "learning_topic_prerequisites",
    "lesson_reviews",
}


def test_learning_private_store_owns_all_module_tables_without_external_foreign_keys(
    tmp_path, monkeypatch
):
    path = tmp_path / "learning.sqlite3"
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(path))

    assert [migration.version for migration in LEARNING_MIGRATIONS] == [1, 2, 3, 4, 5, 6]
    initialize_learning_store()

    with sqlite3.connect(path) as connection:
        actual = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        assert actual == LEARNING_TABLES | {"module_schema_migrations"}
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        for table in LEARNING_TABLES:
            foreign_keys = connection.execute(
                f"PRAGMA foreign_key_list({table})"
            ).fetchall()
            assert all(foreign_key[2] in LEARNING_TABLES for foreign_key in foreign_keys), table



def test_learning_manifest_schema_version_matches_latest_migration():
    manifest_path = Path(__file__).resolve().parents[1] / "module.toml"
    manifest = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["database"]["schema_version"] == LEARNING_MIGRATIONS[-1].version == 6

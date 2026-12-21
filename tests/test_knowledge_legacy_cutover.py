from __future__ import annotations

import sqlite3

import pytest

from app import factual_knowledge
from app.schema_registry import LEARNING_MIGRATIONS, initialize_database_file
from app.modules.knowledge import repository as knowledge_repository


_FACTUAL_TABLES = {
    "factual_knowledge",
    "factual_evidence",
    "factual_tests",
    "knowledge_relations",
    "factual_review_cache",
    "factual_claim_revisions",
    "factual_knowledge_review_events",
    "factual_knowledge_manual_reviews",
    "factual_source_checks",
    "factual_oracle_reviews",
}


def _create_pre_cutover_learning_database(path):
    # Version 58 retains both the Self-improvement and Knowledge legacy tables.
    assert initialize_database_file(path, LEARNING_MIGRATIONS[:-2]) == LEARNING_MIGRATIONS[-3].version
    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with connection:
            claim_id = factual_knowledge.create_claim(
                connection,
                "The startup transfer preserves factual claims.",
                environment_version="1",
            )
            factual_knowledge.add_evidence(
                connection,
                claim_id,
                source_type="official_docs",
                source_ref="https://example.org/transfer",
                source_hash="a" * 64,
                excerpt="The source row is copied before the legacy tables are retired.",
            )
    return claim_id


def test_learning_startup_transfers_factual_domain_before_retiring_legacy_tables(
    tmp_path, monkeypatch,
):
    learning_path = tmp_path / "learning.sqlite3"
    knowledge_path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    claim_id = _create_pre_cutover_learning_database(learning_path)

    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version

    with knowledge_repository.connection() as owned:
        claim = owned.execute(
            "SELECT claim FROM factual_knowledge WHERE id=?", (claim_id,)
        ).fetchone()
        evidence_count = owned.execute(
            "SELECT COUNT(*) FROM factual_evidence WHERE knowledge_id=?", (claim_id,)
        ).fetchone()[0]
        revision_count = owned.execute(
            "SELECT COUNT(*) FROM factual_claim_revisions WHERE knowledge_id=?", (claim_id,)
        ).fetchone()[0]

    with sqlite3.connect(learning_path) as legacy:
        remaining = {
            row[0] for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }

    backups = list(tmp_path.glob("learning.sqlite3.pre-migration-*.bak"))
    assert backups, "a verified pre-migration backup must remain available for rollback"
    with sqlite3.connect(backups[-1]) as backup:
        assert backup.execute(
            "SELECT COUNT(*) FROM factual_knowledge WHERE id=?", (claim_id,)
        ).fetchone()[0] == 1

    assert claim["claim"] == "The startup transfer preserves factual claims."
    assert evidence_count == 1
    assert revision_count == 1
    assert not (_FACTUAL_TABLES & remaining)


def test_failed_knowledge_transfer_keeps_legacy_source_and_can_retry(
    tmp_path, monkeypatch,
):
    from app.modules.knowledge import factual_knowledge as knowledge_factual_knowledge

    learning_path = tmp_path / "learning.sqlite3"
    knowledge_path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    claim_id = _create_pre_cutover_learning_database(learning_path)

    def fail_transfer(_source_path):
        raise RuntimeError("simulated Knowledge import failure")

    monkeypatch.setattr(
        knowledge_factual_knowledge,
        "import_legacy_learning_store",
        fail_transfer,
    )
    with pytest.raises(RuntimeError, match="simulated Knowledge import failure"):
        initialize_database_file(learning_path, LEARNING_MIGRATIONS)

    with sqlite3.connect(learning_path) as legacy:
        version = legacy.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
        source_count = legacy.execute(
            "SELECT COUNT(*) FROM factual_knowledge WHERE id=?", (claim_id,)
        ).fetchone()[0]
        source_tables = {
            row[0] for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert version == LEARNING_MIGRATIONS[-2].version
    assert source_count == 1
    assert _FACTUAL_TABLES <= source_tables

    monkeypatch.undo()
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))
    assert initialize_database_file(learning_path, LEARNING_MIGRATIONS) == LEARNING_MIGRATIONS[-1].version

    with knowledge_repository.connection() as owned:
        assert owned.execute(
            "SELECT COUNT(*) FROM factual_knowledge WHERE id=?", (claim_id,)
        ).fetchone()[0] == 1
    with sqlite3.connect(learning_path) as legacy:
        remaining = {
            row[0] for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert not (_FACTUAL_TABLES & remaining)

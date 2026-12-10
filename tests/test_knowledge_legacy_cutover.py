from __future__ import annotations

import sqlite3

from app import db, factual_knowledge
from app.schema_registry import LEARNING_MIGRATIONS, initialize_database_file
from app.modules.knowledge import repository as knowledge_repository


def test_learning_startup_copies_factual_domain_to_knowledge_without_deleting_legacy_rows(
    tmp_path, monkeypatch,
):
    learning_path = tmp_path / "learning.sqlite3"
    knowledge_path = tmp_path / "knowledge.sqlite3"
    monkeypatch.setattr(db.defaults, "learning_db_path", str(learning_path))
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.sqlite3"))
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge_path))

    db.init_databases()
    with sqlite3.connect(learning_path) as legacy:
        legacy.row_factory = sqlite3.Row
        legacy.execute("PRAGMA foreign_keys = ON")
        claim_id = factual_knowledge.create_claim(
            legacy,
            "The startup transfer preserves factual claims.",
            environment_version="1",
        )
        factual_knowledge.add_evidence(
            legacy,
            claim_id,
            source_type="official_docs",
            source_ref="https://example.org/transfer",
            source_hash="a" * 64,
            excerpt="The source row is copied without being removed.",
        )

    initialize_database_file(learning_path, LEARNING_MIGRATIONS)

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
        legacy_count = legacy.execute(
            "SELECT COUNT(*) FROM factual_knowledge WHERE id=?", (claim_id,)
        ).fetchone()[0]

    assert claim["claim"] == "The startup transfer preserves factual claims."
    assert evidence_count == 1
    assert revision_count == 1
    assert legacy_count == 1

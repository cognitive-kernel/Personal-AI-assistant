from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import sys

import pytest

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from knowledge import factual_knowledge
from knowledge import database, schema


TABLES = (
    "factual_knowledge", "factual_evidence", "factual_tests",
    "knowledge_relations", "factual_review_cache", "factual_claim_revisions",
    "factual_knowledge_review_events", "factual_knowledge_manual_reviews",
    "factual_source_checks", "factual_oracle_reviews",
)


def _legacy_learning_database(path: Path) -> None:
    with sqlite3.connect(path) as connection:
        for statement in schema.MIGRATIONS[2].statements:
            connection.execute(statement)
        connection.execute("""
            INSERT INTO factual_knowledge(
                id, claim, normalized_claim, claim_hash, environment_version,
                lifecycle_status, evidence_level, domain_name
            ) VALUES (11, 'Claim A', 'Claim A', ?, '3.12', 'unverified', 'L0_raw', 'python')
        """, ("a" * 64,))
        connection.execute("""
            INSERT INTO factual_knowledge(
                id, claim, normalized_claim, claim_hash, environment_version,
                lifecycle_status, evidence_level, domain_name
            ) VALUES (12, 'Claim B', 'Claim B', ?, '3.12', 'unverified', 'L0_raw', 'python')
        """, ("b" * 64,))
        connection.execute("""
            INSERT INTO factual_evidence(
                id, knowledge_id, source_type, source_ref, excerpt, source_hash
            ) VALUES (21, 11, 'official_docs', 'https://example.org/a', 'Excerpt', ?)
        """, ("c" * 64,))
        connection.execute("""
            INSERT INTO factual_tests(
                id, knowledge_id, test_kind, test_name, environment_name,
                environment_version, outcome
            ) VALUES (31, 11, 'unit', 'test-a', 'python', '3.12', 'passed')
        """)
        connection.execute("""
            INSERT INTO knowledge_relations(knowledge_id, related_knowledge_id, relation_type)
            VALUES (11, 12, 'contradicts')
        """)
        connection.execute("""
            INSERT INTO factual_review_cache(
                cache_key, claim_hash, source_hash, model_version, prompt_version,
                scope_hash, result_json, expires_at
            ) VALUES ('cache-a', ?, ?, 'model-v1', 'prompt-v1', ?, '{}', '2099-01-01')
        """, ("a" * 64, "c" * 64, "d" * 64))
        connection.execute("""
            INSERT INTO factual_knowledge_review_events(
                id, knowledge_id, event_type, status_before, status_after, due_at, reason
            ) VALUES (41, 11, 'reverification_due', 'active', 'needs_review', '2025-01-01', 'deadline')
        """)
        connection.execute("""
            INSERT INTO factual_knowledge_manual_reviews(
                id, knowledge_id, reviewer, action, evidence_level_before,
                evidence_level_after, lifecycle_before, lifecycle_after, review_note
            ) VALUES (51, 11, 'local_user', 'source_approved', 'L0_raw',
                      'L1_sourced', 'unverified', 'active', 'Reviewed against official source.')
        """)
        connection.execute("""
            INSERT INTO factual_source_checks(
                id, knowledge_id, evidence_id, claim_hash, source_ref,
                expected_source_hash, outcome
            ) VALUES (61, 11, 21, ?, 'https://example.org/a', ?, 'unchanged')
        """, ("a" * 64, "c" * 64))
        connection.execute("""
            INSERT INTO factual_oracle_reviews(
                id, knowledge_id, claim_hash, test_source_hash, oracle_source_url,
                oracle_source_hash, reviewer, review_note
            ) VALUES (71, 11, ?, ?, 'https://example.org/oracle', ?,
                      'local_user', 'Independent oracle review with sufficient detail.')
        """, ("a" * 64, "e" * 64, "f" * 64))


def _export_factual_database(source_path: Path, export_path: Path) -> None:
    with sqlite3.connect(source_path) as source:
        source.row_factory = sqlite3.Row
        available = {
            str(row[0]) for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        exported = {}
        for table in TABLES:
            if table not in available:
                continue
            info = source.execute(f"PRAGMA table_info({table})").fetchall()
            columns = [str(row["name"]) for row in info]
            primary = [str(row["name"]) for row in info if int(row["pk"]) > 0]
            rows = [
                list(row) for row in source.execute(
                    "SELECT " + ",".join('"' + name + '"' for name in columns) + f" FROM {table} ORDER BY rowid"
                )
            ]
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
            ).fetchone() if "sqlite_sequence" in available else None
            exported[table] = {
                "columns": columns,
                "primary_key": primary[0] if len(primary) == 1 else None,
                "rows": rows,
                "sequence": int(sequence_row[0]) if sequence_row else 0,
            }
    export_path.write_text(json.dumps({
        "format": "knowledge-factual-export",
        "version": 1,
        "tables": exported,
    }), encoding="utf-8")


def test_factual_knowledge_transfer_copies_all_owned_tables_and_is_idempotent(tmp_path, monkeypatch):
    legacy = tmp_path / "learning.sqlite3"
    knowledge = tmp_path / "knowledge.sqlite3"
    _legacy_learning_database(legacy)
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge))

    export_path = tmp_path / "knowledge-factual-export-v1.json"
    _export_factual_database(legacy, export_path)
    first = factual_knowledge.import_factual_knowledge_export(str(export_path))
    second = factual_knowledge.import_factual_knowledge_export(str(export_path))

    assert set(first) == set(TABLES)
    assert first["factual_knowledge"] == 2
    assert first["factual_evidence"] == 1
    assert first["factual_claim_revisions"] == 2
    assert first["factual_source_checks"] == 1
    assert first["factual_oracle_reviews"] == 1
    assert second == first

    with database.connection() as connection:
        assert connection.execute(
            "SELECT claim FROM factual_knowledge WHERE id=11"
        ).fetchone()[0] == "Claim A"
        assert connection.execute(
            "SELECT COUNT(*) FROM factual_claim_revisions WHERE knowledge_id=11"
        ).fetchone()[0] == 1
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
        assert {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }.issuperset(TABLES)

    with sqlite3.connect(legacy) as source:
        assert source.execute("SELECT COUNT(*) FROM factual_knowledge").fetchone()[0] == 2
        assert source.execute("SELECT COUNT(*) FROM factual_evidence").fetchone()[0] == 1


def test_factual_knowledge_transfer_rejects_partial_legacy_schema(tmp_path, monkeypatch):
    legacy = tmp_path / "partial.sqlite3"
    with sqlite3.connect(legacy) as connection:
        connection.execute("CREATE TABLE factual_knowledge(id INTEGER PRIMARY KEY)")
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))

    export_path = tmp_path / "partial-factual-export-v1.json"
    _export_factual_database(legacy, export_path)
    with pytest.raises(RuntimeError, match="schema is incomplete"):
        factual_knowledge.import_factual_knowledge_export(str(export_path))


def test_factual_knowledge_transfer_rolls_back_on_identifier_conflict(tmp_path, monkeypatch):
    legacy = tmp_path / "learning.sqlite3"
    knowledge = tmp_path / "knowledge.sqlite3"
    _legacy_learning_database(legacy)
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(knowledge))
    schema.initialize_store()
    with database.connection() as destination:
        destination.execute("""
            INSERT INTO factual_knowledge(
                id, claim, normalized_claim, claim_hash, environment_version
            ) VALUES (11, 'Different claim', 'Different claim', ?, '3.12')
        """, ("9" * 64,))

    export_path = tmp_path / "conflicting-factual-export-v1.json"
    _export_factual_database(legacy, export_path)
    with pytest.raises(RuntimeError, match="conflicts at ID 11"):
        factual_knowledge.import_factual_knowledge_export(str(export_path))

    with database.connection() as destination:
        assert destination.execute(
            "SELECT claim FROM factual_knowledge WHERE id=11"
        ).fetchone()[0] == "Different claim"
        assert destination.execute(
            "SELECT COUNT(*) FROM factual_evidence"
        ).fetchone()[0] == 0


def test_knowledge_factual_schema_enforces_lifecycle_and_revision_guards(tmp_path, monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_DB_PATH", str(tmp_path / "knowledge.sqlite3"))
    schema.initialize_store()

    with database.connection() as connection:
        connection.execute("""
            INSERT INTO factual_knowledge(
                claim, normalized_claim, claim_hash, environment_version
            ) VALUES ('Guarded claim', 'Guarded claim', ?, '3.12')
        """, ("1" * 64,))
        knowledge_id = int(connection.execute(
            "SELECT id FROM factual_knowledge WHERE claim_hash=?", ("1" * 64,)
        ).fetchone()[0])
        assert connection.execute(
            "SELECT revision_number FROM factual_claim_revisions WHERE knowledge_id=?",
            (knowledge_id,),
        ).fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError, match="raw knowledge cannot become active"):
            connection.execute(
                "UPDATE factual_knowledge SET lifecycle_status='active' WHERE id=?",
                (knowledge_id,),
            )
        with pytest.raises(sqlite3.IntegrityError, match="immutable"):
            connection.execute(
                "UPDATE factual_claim_revisions SET claim='tampered' WHERE knowledge_id=?",
                (knowledge_id,),
            )

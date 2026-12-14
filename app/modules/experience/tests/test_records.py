import json
import sqlite3
from contextlib import closing, contextmanager

import pytest

from experience import records


def _verified_payload():
    return {
        "source_evidence": [{"url": "https://docs.example.org/source", "claim": "A verified claim."}],
        "test_plan": [{"test": "repeatable check"}],
        "test_results": [{"test": "repeatable check", "passed": True, "actual": "passed"}],
    }


def test_records_and_immutable_versions_are_owned_by_experience_database(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = records.create_experience("Database", "A measured issue", "A falsifiable hypothesis")
    updated = records.update_experience(
        item["id"], status="verified", **_verified_payload(), controlled_run=True
    )
    assert updated["version"] == 2
    assert records.get_experience(item["id"])["status"] == "verified"
    assert [row["version"] for row in records.list_experience_versions(item["id"])] == [2, 1]
    evolution = records.list_experience_evolution(item["id"])
    assert evolution["current_version"] == 2
    assert evolution["changes"][0]["status_transition"] == {
        "from": "identified", "to": "verified"
    }

    from experience.database import connection
    with connection() as conn:
        assert conn.execute("PRAGMA foreign_key_list(experience_records)").fetchall() == []
        version_fks = conn.execute("PRAGMA foreign_key_list(experience_versions)").fetchall()
        assert len(version_fks) == 1
        assert version_fks[0]["table"] == "experience_records"


def test_controlled_mutation_holds_injected_fencing_guard_through_commit(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = records.create_experience("Fencing", "Prevent stale writes")
    events = []

    @contextmanager
    def guard():
        events.append("enter")
        checks = {"count": 0}

        def assert_current():
            checks["count"] += 1
            events.append(f"assert-{checks['count']}")

        try:
            yield assert_current
        finally:
            events.append("exit")

    updated = records.update_experience(
        item["id"], status="verified", **_verified_payload(),
        controlled_run=True, task_guard=guard,
    )
    assert updated["status"] == "verified"
    assert events == ["enter", "assert-1", "assert-2", "exit"]


def test_stale_fencing_guard_rolls_back_experience_mutation(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = records.create_experience("Fencing rollback", "Do not commit stale mutation")
    checks = {"count": 0}

    @contextmanager
    def stale_guard():
        def assert_current():
            checks["count"] += 1
            if checks["count"] == 2:
                raise RuntimeError("stale task epoch")
        yield assert_current

    with pytest.raises(RuntimeError, match="stale task epoch"):
        records.update_experience(
            item["id"], status="verified", **_verified_payload(),
            controlled_run=True, task_guard=stale_guard,
        )
    current = records.get_experience(item["id"])
    assert current["status"] == "identified"
    assert current["version"] == 1


def test_rollback_restores_an_older_snapshot_as_a_new_version(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    item = records.create_experience("Rollback", "Version one")
    second = records.update_experience(item["id"], takeaway="Version two")
    assert second["version"] == 2
    restored = records.rollback_experience(item["id"], 1, controlled_run=True)
    assert restored["version"] == 3
    assert restored["problem"] == "Version one"


def test_legacy_records_and_snapshots_import_idempotently(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    legacy = tmp_path / "learning.sqlite3"
    with closing(sqlite3.connect(legacy)) as conn:
        with conn:
            conn.execute(
                """CREATE TABLE learning_experiences (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT NOT NULL,
                    problem TEXT NOT NULL, hypothesis TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL, source_evidence_json TEXT NOT NULL,
                    test_plan_json TEXT NOT NULL, test_results_json TEXT NOT NULL,
                    takeaway TEXT NOT NULL, version INTEGER NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
                    related_knowledge_id INTEGER, related_consensus_id INTEGER,
                    originating_knowledge_id INTEGER
                )"""
            )
            conn.execute(
                """CREATE TABLE learning_experience_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, experience_id INTEGER NOT NULL,
                    version INTEGER NOT NULL, topic TEXT NOT NULL, problem TEXT NOT NULL,
                    hypothesis TEXT NOT NULL, status TEXT NOT NULL,
                    source_evidence_json TEXT NOT NULL, test_plan_json TEXT NOT NULL,
                    test_results_json TEXT NOT NULL, takeaway TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )"""
            )
            conn.execute(
                """INSERT INTO learning_experiences VALUES (
                    9,'Legacy topic','Legacy problem','Legacy hypothesis','failed',
                    '[]','[]','[]','Legacy warning',2,'2026-01-01','2026-01-02',17,18,19
                )"""
            )
            conn.execute(
                """INSERT INTO learning_experience_versions VALUES (
                    12,9,1,'Legacy topic','Legacy problem','Legacy hypothesis','identified',
                    '[]','[]','[]','Old snapshot','2025-12-31'
                )"""
            )

    with closing(sqlite3.connect(legacy)) as source:
        source.row_factory = sqlite3.Row
        exported_records = [
            dict(row) for row in source.execute(
                """SELECT id,topic,problem,hypothesis,status,source_evidence_json,
                          test_plan_json,test_results_json,takeaway,version,created_at,
                          updated_at,related_knowledge_id,related_consensus_id,
                          originating_knowledge_id FROM learning_experiences ORDER BY id"""
            )
        ]
        exported_versions = [
            dict(row) for row in source.execute(
                """SELECT id,experience_id,version,topic,problem,hypothesis,status,
                          source_evidence_json,test_plan_json,test_results_json,takeaway,created_at
                   FROM learning_experience_versions ORDER BY id"""
            )
        ]
        record_seq = source.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='learning_experiences'"
        ).fetchone()
        version_seq = source.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='learning_experience_versions'"
        ).fetchone()
    export_path = tmp_path / "experience-records-export-v1.json"
    export_path.write_text(json.dumps({
        "format": "experience-records-export",
        "version": 1,
        "records": exported_records,
        "versions": exported_versions,
        "sequences": {
            "experience_records": int(record_seq[0]) if record_seq else 0,
            "experience_versions": int(version_seq[0]) if version_seq else 0,
        },
    }), encoding="utf-8")

    expected = {"experiences": 1, "versions": 1}
    assert records.import_records_export(str(export_path)) == expected
    assert records.import_records_export(str(export_path)) == expected
    item = records.get_experience(9)
    assert item["related_knowledge_id"] == 17
    assert item["related_consensus_id"] == 18
    assert item["originating_knowledge_id"] == 19
    assert records.list_experience_versions(9)[-1]["version"] == 1

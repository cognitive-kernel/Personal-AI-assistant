import hashlib
import json
import sqlite3

from app import db, learning
from scripts.repair_legacy_rejected_candidates import repair_legacy_rejected_candidates
from app.schema_registry import LEARNING_MIGRATIONS, initialize_database_file


def _legacy_learning_connection():
    connection = sqlite3.connect(db.defaults.learning_db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _create_legacy_job(job):
    with _legacy_learning_connection() as connection:
        connection.execute(
            "INSERT INTO learning_jobs(id, topic, status, source_kind) VALUES (?, ?, 'queued', 'user_text')",
            (job["id"], job["topic"]),
        )


def _seed_legacy_candidate(job_id: int, *, content_hash: str, lesson: str, source_url: str):
    quality = {"lesson_retained": True, "retention_policy": "legacy-recovery-test"}
    test_results = [{"name": "old-result", "passed": False}]
    with _legacy_learning_connection() as connection:
        connection.execute(
            "UPDATE learning_jobs SET lesson=?, quality_json=?, assessment_json=NULL WHERE id=?",
            (lesson, json.dumps(quality), job_id),
        )
        connection.execute(
            """INSERT INTO learning_evidence(job_id, evidence_type, source_ref, content_hash, note)
               VALUES (?, 'web_page', ?, ?, ?)""",
            (
                job_id,
                source_url,
                hashlib.sha256(b"preserved source evidence").hexdigest(),
                "Preserved source evidence metadata for exact recovery testing.",
            ),
        )
        candidate_id = int(connection.execute(
            """INSERT INTO temporary_knowledge_candidates(
                   job_id, topic, content, source_kind, source_urls_json, content_sha256,
                   quality_report_json, status, test_plan_json, test_results_json, failure_reason
               ) VALUES (?, ?, '', 'web_retrieved', '[]', ?, '{}', 'failed', '[]', ?, ?)""",
            (
                job_id,
                "Legacy rejected candidate",
                content_hash,
                json.dumps(test_results),
                "rejected_after_review: legacy candidate scrubbed by previous implementation.",
            ),
        ).lastrowid)
    return candidate_id, quality, test_results


def test_legacy_repair_is_dry_run_by_default_and_restores_only_verified_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    initialize_database_file(db.defaults.learning_db_path, LEARNING_MIGRATIONS)

    lesson = "Exact original candidate content retained in the durable learning job."
    job = learning.create_job("Legacy rejected candidate")
    _create_legacy_job(job)
    candidate_id, quality, test_results = _seed_legacy_candidate(
        job["id"],
        content_hash=hashlib.sha256(lesson.encode("utf-8")).hexdigest(),
        lesson=lesson,
        source_url="https://docs.example.org/legacy-source",
    )

    dry_run = repair_legacy_rejected_candidates()
    assert dry_run["mode"] == "dry_run"
    assert dry_run["updated"] == 0
    assert dry_run["candidates"][0]["recovered_fields"] == [
        "content",
        "source_urls",
        "quality_report",
    ]
    with _legacy_learning_connection() as connection:
        before = connection.execute(
            """SELECT content, source_urls_json, quality_report_json, test_results_json
               FROM temporary_knowledge_candidates WHERE id=?""",
            (candidate_id,),
        ).fetchone()
    assert before["content"] == ""
    assert before["source_urls_json"] == "[]"
    assert before["quality_report_json"] == "{}"

    applied = repair_legacy_rejected_candidates(apply=True)
    assert applied["mode"] == "apply"
    assert applied["updated"] == 1
    with _legacy_learning_connection() as connection:
        row = connection.execute(
            """SELECT status, content, source_urls_json, quality_report_json,
                      test_plan_json, test_results_json, failure_reason
               FROM temporary_knowledge_candidates WHERE id=?""",
            (candidate_id,),
        ).fetchone()
        job_row = connection.execute(
            "SELECT assessment_json FROM learning_jobs WHERE id=?",
            (job["id"],),
        ).fetchone()
        source_text_exists = connection.execute(
            "SELECT 1 FROM learning_source_text WHERE job_id=?",
            (job["id"],),
        ).fetchone()
        knowledge_item_exists = connection.execute(
            "SELECT 1 FROM knowledge_items WHERE job_id=?",
            (job["id"],),
        ).fetchone()

    assert row["status"] == "failed"
    assert row["content"] == lesson
    assert json.loads(row["source_urls_json"]) == ["https://docs.example.org/legacy-source"]
    assert json.loads(row["quality_report_json"]) == quality
    assert json.loads(row["test_plan_json"]) == []
    assert json.loads(row["test_results_json"]) == test_results
    assert "legacy_recovery:" in row["failure_reason"]
    assert job_row["assessment_json"] is None
    assert source_text_exists is None
    assert knowledge_item_exists is None

    # Legacy repair is deliberately isolated from the module-owned Learning store.
    with learning.learning_connection() as module_connection:
        assert module_connection.execute(
            "SELECT 1 FROM temporary_knowledge_candidates WHERE id=?", (candidate_id,)
        ).fetchone() is None

    repeated = repair_legacy_rejected_candidates(apply=True)
    assert repeated["updated"] == 0


def test_legacy_repair_never_restores_content_when_job_hash_does_not_match(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()

    expected = "Expected candidate text whose hash was retained."
    job = learning.create_job("Legacy hash mismatch")
    _create_legacy_job(job)
    candidate_id, _quality, _test_results = _seed_legacy_candidate(
        job["id"],
        content_hash=hashlib.sha256(expected.encode("utf-8")).hexdigest(),
        lesson="Different lesson content must never be substituted.",
        source_url="https://docs.example.org/verified-source",
    )

    result = repair_legacy_rejected_candidates(apply=True)
    assert result["updated"] == 1
    assert result["candidates"][0]["content_hash_verified"] is False
    assert "content" not in result["candidates"][0]["recovered_fields"]

    with _legacy_learning_connection() as connection:
        row = connection.execute(
            "SELECT content, source_urls_json, quality_report_json FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
    assert row["content"] == ""
    assert json.loads(row["source_urls_json"]) == ["https://docs.example.org/verified-source"]
    assert json.loads(row["quality_report_json"])["lesson_retained"] is True


def test_repair_refuses_to_create_or_initialize_a_missing_database(tmp_path, monkeypatch):
    missing = tmp_path / "does-not-exist" / "learning.db"
    monkeypatch.setattr(db.defaults, "learning_db_path", str(missing))

    import pytest

    with pytest.raises(FileNotFoundError, match="refusing to create or initialize"):
        repair_legacy_rejected_candidates()

    assert not missing.exists()


def test_legacy_repair_supports_relative_database_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(db.defaults, "learning_db_path", "learning.db")
    result = repair_legacy_rejected_candidates()

    assert result["mode"] == "dry_run"
    assert result["scanned"] == 0
    assert result["updated"] == 0

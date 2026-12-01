from __future__ import annotations

import sqlite3

from answer_quality.repository import get_report, list_reports, save_report


def test_report_history_persists_redacted_metadata_and_uses_private_schema(tmp_path, monkeypatch):
    database = tmp_path / "quality.sqlite3"
    monkeypatch.setenv("QUALITY_DB_PATH", str(database))
    report = {
        "dataset_version": "v1",
        "dataset_sha256": "a" * 64,
        "run_status": "completed",
        "model": {"configured_name": "local-model"},
        "results": [
            {
                "case_id": "case-1",
                "prompt": "private question",
                "answer": "private answer",
                "generation_status": "completed",
            }
        ],
    }

    report_id = save_report(report)
    stored = get_report(report_id)

    assert stored is not None
    assert stored["dataset_version"] == "v1"
    assert stored["model_name"] == "local-model"
    assert stored["report"]["results"] == [
        {"case_id": "case-1", "generation_status": "completed"}
    ]
    assert [item["id"] for item in list_reports(limit=10)] == [report_id]

    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT version,migration_name FROM module_schema_migrations"
        ).fetchall() == [(1, "quality-run-history")]
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_report_repository_rejects_invalid_report_hash(tmp_path, monkeypatch):
    monkeypatch.setenv("QUALITY_DB_PATH", str(tmp_path / "quality.sqlite3"))
    try:
        save_report({
            "dataset_version": "v1",
            "dataset_sha256": "z" * 64,
            "model": {"configured_name": "local-model"},
            "run_status": "completed",
        })
    except ValueError:
        pass
    else:
        raise AssertionError("invalid dataset hash must be rejected")

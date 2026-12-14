from pathlib import Path


def test_startup_recovery_skips_when_no_persisted_store_exists(monkeypatch, tmp_path):
    database = tmp_path / "not-created" / "ai_learning.sqlite3"
    monkeypatch.setenv("AI_LEARNING_DB_PATH", str(database))

    from ai_learning import browser_automation

    result = browser_automation.recover_pending_runs()

    assert result == {
        "status": "idle",
        "run_id": None,
        "recovered_run_ids": [],
    }
    assert browser_automation.watchdog_has_work() is False
    assert browser_automation.recover_orphaned_runs() == {
        "status": "idle",
        "active": False,
    }
    assert not database.exists()
    assert not database.parent.exists()

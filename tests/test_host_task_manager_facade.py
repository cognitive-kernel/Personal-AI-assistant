"""Regression coverage for the Host facade's Task Runtime startup boundary."""

import sqlite3


def test_task_manager_facade_initializes_private_store_on_first_use(tmp_path, monkeypatch):
    from app import task_manager

    database = tmp_path / "task-runtime.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(database))

    created = task_manager.create_task(
        "host.facade.initialization",
        {"source": "compatibility-test"},
    )

    assert task_manager.get_task(created["id"])["payload"] == {
        "source": "compatibility-test"
    }
    with sqlite3.connect(database) as connection:
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_queue'"
        ).fetchone() is not None
        assert connection.execute(
            "SELECT COUNT(*) FROM task_queue"
        ).fetchone()[0] == 1

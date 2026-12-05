from __future__ import annotations

import sqlite3

import pytest

from app.modules.task_runtime import database, migrations


def test_task_runtime_schema_is_private_and_versioned(tmp_path, monkeypatch):
    path = tmp_path / "isolated" / "task-runtime.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(path))

    migrations.initialize_store()

    assert path.is_file()
    with database.connection() as conn:
        tables = {
            row["name"]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert {"module_schema_migrations", "task_queue", "task_events"} <= tables
        history = conn.execute(
            "SELECT version, migration_name FROM module_schema_migrations"
        ).fetchall()
        assert [(row["version"], row["migration_name"]) for row in history] == [
            (1, "durable-task-queue-and-events")
        ]


def test_task_runtime_queue_events_are_local_and_triggered(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    migrations.initialize_store()

    with database.connection() as conn:
        cursor = conn.execute(
            "INSERT INTO task_queue(task_type, payload_json) VALUES (?, ?)",
            ("test.noop", "{}"),
        )
        task_id = cursor.lastrowid
        event = conn.execute(
            "SELECT task_id, event_type, new_status FROM task_events"
        ).fetchone()
        assert tuple(event) == (task_id, "created", "queued")

        conn.execute(
            "UPDATE task_queue SET status='running', lease_epoch=1 WHERE id=?",
            (task_id,),
        )
        changed = conn.execute(
            "SELECT event_type, old_status, new_status FROM task_events ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert tuple(changed) == ("status_changed", "queued", "running")


def test_unknown_untracked_schema_fails_closed(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(path))
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE unexpected_data(id INTEGER PRIMARY KEY)")

    with pytest.raises(database.UntrackedSchemaError):
        migrations.initialize_store()

    with sqlite3.connect(path) as conn:
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='unexpected_data'"
        ).fetchone()
        assert conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='module_schema_migrations'"
        ).fetchone() is None

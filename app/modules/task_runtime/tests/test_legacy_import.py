from __future__ import annotations

from app.modules.task_runtime.database import connection
from app.modules.task_runtime.legacy_import import import_legacy_learning_database
from app.modules.task_runtime.migrations import initialize_store
from app.modules.task_runtime.manager import create_task, claim_next_task, complete_task, get_task


def test_legacy_import_preserves_queue_and_events_idempotently(tmp_path, monkeypatch):
    source = tmp_path / "legacy-learning.sqlite3"
    target = tmp_path / "new-task-runtime.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(source))
    initialize_store()
    created = create_task("legacy.example", {"value": "preserve"}, dedupe_key="legacy-1")
    claimed = claim_next_task("legacy-worker", lease_seconds=60)
    complete_task(created["id"], "legacy-worker", {"finished": True}, lease_epoch=claimed["lease_epoch"])

    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(target))
    first = import_legacy_learning_database(source)
    second = import_legacy_learning_database(source)

    assert first["tasks_imported_or_verified"] == 1
    assert first["task_events_imported_or_verified"] == 3
    assert first["task_sha256"] == second["task_sha256"]
    assert first["task_events_sha256"] == second["task_events_sha256"]
    assert first["source_modified"] is False
    assert get_task(created["id"])["result"] == {"finished": True}
    with connection() as conn:
        assert conn.execute("SELECT COUNT(*) FROM task_queue").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM task_events").fetchone()[0] == 3

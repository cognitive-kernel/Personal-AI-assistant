from app.modules.task_runtime.migrations import initialize_store
from app.modules.task_runtime.manager import create_task, claim_next_task
from app.task_worker import TaskContext


def test_host_task_context_guards_mutations_with_private_task_runtime_database(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    initialize_store()
    payload = {"record_id": 17, "revision": 3}
    task = create_task("domain.write", payload)
    claimed = claim_next_task("host-worker", lease_seconds=60)

    context = TaskContext(
        task_id=task["id"],
        worker_id="host-worker",
        lease_epoch=claimed["lease_epoch"],
    )
    with context.mutation_guard(
        expected_task_type="domain.write",
        expected_payload=payload,
    ) as assert_current:
        assert assert_current()["lease_owner"] == "host-worker"

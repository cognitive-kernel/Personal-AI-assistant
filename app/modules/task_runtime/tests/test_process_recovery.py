from __future__ import annotations

import multiprocessing
import os
import time

import pytest

from task_runtime import (
    TaskManagerError,
    claim_next_task,
    create_task,
    get_task,
    initialize_task_store,
    save_checkpoint,
)


def _crash_after_checkpoint(database_path: str, lock_path: str, task_id: int, sender) -> None:
    """Claim and checkpoint in a fresh interpreter, then exit without cleanup."""
    os.environ["TASK_RUNTIME_DB_PATH"] = database_path
    os.environ["TASK_RUNTIME_LOCK_PATH"] = lock_path

    from task_runtime import claim_next_task as child_claim
    from task_runtime import save_checkpoint as child_checkpoint

    claimed = child_claim("worker-before-crash", lease_seconds=1)
    if claimed is None or claimed["id"] != task_id:
        os._exit(71)

    child_checkpoint(
        task_id,
        "worker-before-crash",
        {"phase": "source_review", "cursor": 4},
        lease_epoch=claimed["lease_epoch"],
    )
    sender.send((claimed["id"], claimed["lease_epoch"]))
    sender.close()
    os._exit(23)


def test_abrupt_external_process_exit_recovers_checkpoint_and_fences_old_worker(
    tmp_path, monkeypatch
):
    database_path = str(tmp_path / "task-runtime.sqlite3")
    lock_path = str(tmp_path / "task-runtime.lock")
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", database_path)
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", lock_path)
    initialize_task_store()

    task = create_task(
        "research.answer",
        {"question": "SQLite crash recovery"},
        max_attempts=2,
    )

    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(
        target=_crash_after_checkpoint,
        args=(database_path, lock_path, task["id"], sender),
    )
    process.start()
    sender.close()
    process.join(timeout=15)

    if process.is_alive():
        process.terminate()
        process.join(timeout=5)
        pytest.fail("The crash-simulation worker did not exit within 15 seconds.")

    assert process.exitcode == 23
    assert receiver.poll(5), "The child did not persist its checkpoint evidence."
    claimed_id, old_epoch = receiver.recv()
    receiver.close()
    assert claimed_id == task["id"]

    crashed = get_task(task["id"])
    assert crashed is not None
    assert crashed["status"] == "running"
    assert crashed["lease_owner"] == "worker-before-crash"
    assert crashed["lease_epoch"] == old_epoch
    assert crashed["checkpoint"] == {"phase": "source_review", "cursor": 4}

    # Wait beyond the real one-second lease: the child process is already dead.
    time.sleep(1.1)
    recovered = claim_next_task("worker-after-restart", lease_seconds=30)

    assert recovered is not None
    assert recovered["id"] == task["id"]
    assert recovered["status"] == "running"
    assert recovered["attempts"] == 2
    assert recovered["lease_owner"] == "worker-after-restart"
    assert recovered["lease_epoch"] > old_epoch
    assert recovered["checkpoint"] == {"phase": "source_review", "cursor": 4}

    with pytest.raises(TaskManagerError, match="stale|not owned by this worker"):
        save_checkpoint(
            task["id"],
            "worker-before-crash",
            {"phase": "stale-write"},
            lease_epoch=old_epoch,
        )

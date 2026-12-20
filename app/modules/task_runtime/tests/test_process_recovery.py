from __future__ import annotations

import multiprocessing
import os
from datetime import datetime, timedelta, timezone

import pytest

import task_runtime.contracts as task_contracts
import task_runtime.domain.leases as task_leases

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

    fixed_now = datetime.now(timezone.utc)
    task_contracts._now = lambda: fixed_now
    task_leases._now = lambda: fixed_now
    claimed = child_claim("worker-before-crash", lease_seconds=1)
    if claimed is None or claimed["id"] != task_id:
        os._exit(71)

    child_checkpoint(
        task_id,
        "worker-before-crash",
        {"phase": "source_review", "cursor": 4},
        lease_epoch=claimed["lease_epoch"],
    )
    sender.send((claimed["id"], claimed["lease_epoch"], fixed_now.isoformat()))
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
    claimed_id, old_epoch, fixed_now_text = receiver.recv()
    receiver.close()
    assert claimed_id == task["id"]

    fixed_now = datetime.fromisoformat(fixed_now_text)
    expired_now = fixed_now + timedelta(seconds=2)
    monkeypatch.setattr(task_contracts, "_now", lambda: expired_now)
    monkeypatch.setattr(task_leases, "_now", lambda: expired_now)

    crashed = get_task(task["id"])
    assert crashed is not None
    assert crashed["status"] == "running"
    assert crashed["lease_owner"] == "worker-before-crash"
    assert crashed["lease_epoch"] == old_epoch
    assert crashed["checkpoint"] == {"phase": "source_review", "cursor": 4}

    # Advance the deterministic clock beyond the child's one-second lease.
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


def test_process_supervisor_restarts_crashed_worker_and_recovers_persisted_checkpoint(
    tmp_path, monkeypatch
):
    """Exercise the real supervisor, OS child processes, SQLite lease expiry and recovery."""
    import json
    import sys
    import threading
    import textwrap

    from task_runtime.scripts import supervisor

    database_path = str(tmp_path / "supervised-recovery.sqlite3")
    lock_path = str(tmp_path / "supervised-recovery.lock")
    marker_path = tmp_path / "first-worker-crashed.json"
    evidence_path = tmp_path / "recovered-worker.json"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", database_path)
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", lock_path)
    initialize_task_store()
    task = create_task(
        "research.supervised-recovery",
        {"question": "recover after supervised process crash"},
        max_attempts=2,
    )

    worker_script = tmp_path / "crash_then_recover_worker.py"
    worker_script.write_text(
        textwrap.dedent(
            """
            import json
            import os
            import sys
            import time
            from pathlib import Path

            database_path, lock_path, task_id, marker_path, evidence_path = sys.argv[1:]
            os.environ["TASK_RUNTIME_DB_PATH"] = database_path
            os.environ["TASK_RUNTIME_LOCK_PATH"] = lock_path

            from task_runtime import claim_next_task, initialize_task_store, save_checkpoint

            initialize_task_store()
            marker = Path(marker_path)
            if not marker.exists():
                claimed = claim_next_task("supervised-worker-before-crash", lease_seconds=1)
                if claimed is None or claimed["id"] != int(task_id):
                    os._exit(71)
                save_checkpoint(
                    int(task_id),
                    "supervised-worker-before-crash",
                    {"phase": "recoverable", "cursor": 7},
                    lease_epoch=claimed["lease_epoch"],
                )
                marker.write_text(
                    json.dumps({"lease_epoch": claimed["lease_epoch"]}),
                    encoding="utf-8",
                )
                os._exit(23)

            time.sleep(1.5)
            recovered = claim_next_task("supervised-worker-after-restart", lease_seconds=30)
            if (
                recovered is None
                or recovered["id"] != int(task_id)
                or recovered["attempts"] != 2
                or recovered["checkpoint"] != {"phase": "recoverable", "cursor": 7}
            ):
                os._exit(72)
            old_epoch = json.loads(marker.read_text(encoding="utf-8"))["lease_epoch"]
            if recovered["lease_epoch"] <= old_epoch:
                os._exit(73)
            Path(evidence_path).write_text(
                json.dumps(
                    {
                        "task_id": recovered["id"],
                        "attempts": recovered["attempts"],
                        "lease_owner": recovered["lease_owner"],
                        "lease_epoch": recovered["lease_epoch"],
                        "old_lease_epoch": old_epoch,
                        "checkpoint": recovered["checkpoint"],
                    }
                ),
                encoding="utf-8",
            )
            time.sleep(30)
            """
        ),
        encoding="utf-8",
    )

    stop_event = threading.Event()
    config = supervisor.SupervisorConfig(
        host="127.0.0.1",
        port=8081,
        probe_interval=0.1,
        startup_timeout=8.0,
        shutdown_timeout=2.0,
        restart_initial_delay=0.1,
        restart_max_delay=0.2,
        max_restarts=2,
        failure_threshold=2,
    )

    def health_probe(_config):
        if evidence_path.exists():
            stop_event.set()
            return True
        return False

    result = supervisor.run_supervisor(
        config,
        command=[
            sys.executable,
            str(worker_script),
            database_path,
            lock_path,
            str(task["id"]),
            str(marker_path),
            str(evidence_path),
        ],
        health_probe=health_probe,
        stop_event=stop_event,
    )

    assert result == 0
    assert marker_path.exists(), "The first OS process did not reach its crash point."
    assert evidence_path.exists(), "The restarted OS process did not recover the task."
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert evidence["task_id"] == task["id"]
    assert evidence["attempts"] == 2
    assert evidence["lease_owner"] == "supervised-worker-after-restart"
    assert evidence["lease_epoch"] > evidence["old_lease_epoch"]
    assert evidence["checkpoint"] == {"phase": "recoverable", "cursor": 7}
    persisted = get_task(task["id"])
    assert persisted is not None
    assert persisted["lease_owner"] == "supervised-worker-after-restart"
    assert persisted["lease_epoch"] == evidence["lease_epoch"]

from __future__ import annotations

import multiprocessing
import os
from queue import Empty

from task_runtime import create_task, initialize_task_store, get_task


def _drain_queue_concurrently(database_path, lock_path, worker_name, barrier, results):
    os.environ["TASK_RUNTIME_DB_PATH"] = database_path
    os.environ["TASK_RUNTIME_LOCK_PATH"] = lock_path

    from task_runtime import claim_next_task, complete_task

    completed_ids = []
    try:
        barrier.wait(timeout=20)
        while True:
            task = claim_next_task(worker_name, lease_seconds=60)
            if task is None:
                break
            completed = complete_task(
                task["id"],
                worker_name,
                {"worker": worker_name, "task_id": task["id"]},
                lease_epoch=task["lease_epoch"],
            )
            if completed["status"] != "succeeded":
                raise AssertionError(
                    f"Worker {worker_name} did not complete task {task['id']}: "
                    f"{completed['status']}"
                )
            completed_ids.append(task["id"])
        results.put(("ok", worker_name, completed_ids))
    except BaseException as exc:
        results.put(("error", worker_name, type(exc).__name__, str(exc)))
        raise


def test_six_spawned_workers_drain_a_shared_queue_without_lost_or_duplicate_tasks(
    tmp_path, monkeypatch
):
    database_path = str(tmp_path / "multiworker-soak.sqlite3")
    lock_path = str(tmp_path / "multiworker-soak.lock")
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", database_path)
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", lock_path)
    initialize_task_store()

    expected_ids = {
        create_task(
            "concurrency.multiworker",
            {"sequence": index},
            max_attempts=1,
        )["id"]
        for index in range(48)
    }

    context = multiprocessing.get_context("spawn")
    worker_count = 6
    barrier = context.Barrier(worker_count)
    results = context.Queue()
    processes = [
        context.Process(
            target=_drain_queue_concurrently,
            args=(
                database_path,
                lock_path,
                f"soak-worker-{index}",
                barrier,
                results,
            ),
        )
        for index in range(worker_count)
    ]

    try:
        for process in processes:
            process.start()

        observed = []
        for _ in processes:
            try:
                observed.append(results.get(timeout=45))
            except Empty:
                break

        for process in processes:
            process.join(timeout=15)
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)

        assert len(observed) == worker_count, (
            f"Expected {worker_count} worker results; received {observed!r}; "
            f"exit codes: {[process.exitcode for process in processes]!r}"
        )
        assert all(process.exitcode == 0 for process in processes)
        assert all(result[0] == "ok" for result in observed), observed

        claimed_ids = [
            task_id
            for _status, _worker, task_ids in observed
            for task_id in task_ids
        ]
        assert len(claimed_ids) == len(set(claimed_ids)), (
            "At least one task was completed by more than one worker."
        )
        assert set(claimed_ids) == expected_ids

        for task_id in expected_ids:
            task = get_task(task_id)
            assert task is not None
            assert task["status"] == "succeeded"
            assert task["attempts"] == 1
            assert task["lease_owner"] is None
            assert task["result"]["task_id"] == task_id
            assert task["result"]["worker"] in {
                f"soak-worker-{index}" for index in range(worker_count)
            }
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        results.close()
        results.join_thread()

from __future__ import annotations

import multiprocessing
import os
from queue import Empty

from task_runtime import create_task, initialize_task_store


def _claim_concurrently(database_path, lock_path, worker_name, barrier, results):
    os.environ["TASK_RUNTIME_DB_PATH"] = database_path
    os.environ["TASK_RUNTIME_LOCK_PATH"] = lock_path

    from task_runtime import claim_next_task

    try:
        barrier.wait(timeout=15)
        task = claim_next_task(worker_name, lease_seconds=30)
        results.put(("ok", worker_name, None if task is None else task["id"],
                     None if task is None else task["lease_epoch"]))
    except BaseException as exc:
        results.put(("error", worker_name, type(exc).__name__, str(exc)))
        raise


def test_concurrent_spawned_processes_claim_distinct_tasks_without_duplicate_ownership(
    tmp_path, monkeypatch
):
    database_path = str(tmp_path / "concurrent-claims.sqlite3")
    lock_path = str(tmp_path / "concurrent-claims.lock")
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", database_path)
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", lock_path)
    initialize_task_store()

    task_ids = {
        create_task("concurrency.claim", {"sequence": index})["id"]
        for index in range(4)
    }

    context = multiprocessing.get_context("spawn")
    barrier = context.Barrier(4)
    results = context.Queue()
    processes = [
        context.Process(
            target=_claim_concurrently,
            args=(database_path, lock_path, f"worker-{index}", barrier, results),
        )
        for index in range(4)
    ]

    try:
        for process in processes:
            process.start()

        observed = []
        for _ in processes:
            try:
                observed.append(results.get(timeout=25))
            except Empty:
                break

        for process in processes:
            process.join(timeout=10)
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)

        assert len(observed) == 4, (
            f"Expected four process results; received {observed!r}; "
            f"exit codes: {[process.exitcode for process in processes]!r}"
        )
        assert all(process.exitcode == 0 for process in processes)
        assert all(result[0] == "ok" for result in observed), observed

        claimed_ids = [result[2] for result in observed]
        assert len(set(claimed_ids)) == 4
        assert set(claimed_ids) == task_ids
        assert all(isinstance(result[3], int) and result[3] > 0 for result in observed)
    finally:
        for process in processes:
            if process.is_alive():
                process.terminate()
                process.join(timeout=5)
        results.close()
        results.join_thread()

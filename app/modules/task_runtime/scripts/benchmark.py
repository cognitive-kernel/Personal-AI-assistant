"""Measure Task Runtime throughput using disposable, module-owned SQLite files.

This is a diagnostic only; it does not touch Host, Learning, or other module stores.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import platform
import sqlite3
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

from task_runtime import (
    initialize_task_store,
    create_task,
    claim_next_task,
    complete_task,
)
from task_runtime.database import connection as task_runtime_connection
from task_runtime.database import database_path as configured_database_path
from task_runtime.locking import lock_path as configured_lock_path


def _git_commit() -> str | None:
    for root in Path(__file__).resolve().parents:
        if not (root / ".git").exists():
            continue
        try:
            result = subprocess.run(
                ["git", "rev-parse", "HEAD"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=3,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return result.stdout.strip()
    return None


def _resolved_path(value: str, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty filesystem path.")
    try:
        return Path(value).expanduser().resolve()
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a valid filesystem path.") from exc


def run_benchmark(
    *,
    task_count: int,
    producers: int,
    workers: int,
    database_path: str,
    lock_path: str,
) -> dict[str, Any]:
    """Run concurrent enqueue and claim/complete workers in a new private store."""
    if isinstance(task_count, bool) or not isinstance(task_count, int) or not 1 <= task_count <= 100_000:
        raise ValueError("task_count must be an integer from 1 to 100000.")
    if isinstance(producers, bool) or not isinstance(producers, int) or not 1 <= producers <= 16:
        raise ValueError("producers must be an integer from 1 to 16.")
    if isinstance(workers, bool) or not isinstance(workers, int) or not 1 <= workers <= 16:
        raise ValueError("workers must be an integer from 1 to 16.")

    requested_database = _resolved_path(database_path, "database_path")
    requested_lock = _resolved_path(lock_path, "lock_path")
    try:
        configured_database = configured_database_path().resolve()
        configured_lock = configured_lock_path().resolve()
    except (OSError, RuntimeError, TypeError, ValueError) as exc:
        raise ValueError("The configured Task Runtime paths are invalid.") from exc

    if requested_database == requested_lock:
        raise ValueError("database_path and lock_path must refer to different files.")
    if requested_database in {configured_database, configured_lock} or requested_lock in {
        configured_database, configured_lock
    }:
        raise ValueError("Benchmark paths must not overlap the configured Task Runtime database or lock.")
    if requested_database.exists() or requested_lock.exists():
        raise ValueError("Benchmark database and lock paths must be new disposable files.")

    old_database_env = os.environ.get("TASK_RUNTIME_DB_PATH")
    old_lock_env = os.environ.get("TASK_RUNTIME_LOCK_PATH")
    os.environ["TASK_RUNTIME_DB_PATH"] = str(requested_database)
    os.environ["TASK_RUNTIME_LOCK_PATH"] = str(requested_lock)
    try:
        initialize_task_store()

        enqueue_started = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=producers) as pool:
            ids = list(pool.map(
                lambda seq: create_task(
                    "benchmark.noop", {"benchmark": True, "sequence": seq},
                    max_attempts=1,
                )["id"],
                range(task_count),
            ))
        enqueue_seconds = time.perf_counter() - enqueue_started

        lifecycle_started = time.perf_counter()
        completed = 0
        completed_lock = threading.Lock()
        stop_workers = threading.Event()
        deadline = time.monotonic() + max(60, task_count * 0.1)

        def consume(worker_number: int) -> None:
            nonlocal completed
            worker_id = f"benchmark-worker-{worker_number}"
            try:
                while not stop_workers.is_set():
                    with completed_lock:
                        if completed >= task_count:
                            return
                    if time.monotonic() >= deadline:
                        raise RuntimeError("Queue benchmark exceeded its bounded execution deadline.")
                    task = claim_next_task(worker_id, lease_seconds=60)
                    if task is None:
                        time.sleep(0.001)
                        continue
                    if task["task_type"] != "benchmark.noop" or task["payload"].get("benchmark") is not True:
                        raise RuntimeError("Benchmark encountered an unexpected task in its isolated store.")
                    complete_task(
                        task["id"], worker_id, {"ok": True},
                        lease_epoch=task["lease_epoch"],
                    )
                    with completed_lock:
                        completed += 1
            except BaseException:
                stop_workers.set()
                raise

        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(consume, number) for number in range(workers)]
            for future in futures:
                future.result()
        lifecycle_seconds = time.perf_counter() - lifecycle_started

        with task_runtime_connection() as connection:
            terminal_count = connection.execute(
                "SELECT COUNT(*) FROM task_queue WHERE status='succeeded'"
            ).fetchone()[0]
            integrity = connection.execute("PRAGMA integrity_check").fetchone()[0]

        database_bytes = sum(
            candidate.stat().st_size
            for candidate in (
                requested_database,
                Path(str(requested_database) + "-wal"),
                Path(str(requested_database) + "-shm"),
            )
            if candidate.exists()
        )
        return {
            "report_schema_version": 2,
            "benchmark": "sqlite-task-queue-throughput",
            "git_commit": _git_commit(),
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "sqlite_version": sqlite3.sqlite_version,
            "task_count_requested": task_count,
            "task_count_enqueued": len(ids),
            "task_count_succeeded": terminal_count,
            "producer_workers": producers,
            "consumer_workers": workers,
            "enqueue_seconds": round(enqueue_seconds, 6),
            "enqueue_tasks_per_second": round(task_count / max(enqueue_seconds, 1e-9), 2),
            "claim_and_complete_seconds": round(lifecycle_seconds, 6),
            "claim_and_complete_tasks_per_second": round(completed / max(lifecycle_seconds, 1e-9), 2),
            "database_bytes": database_bytes,
            "sqlite_integrity": integrity,
            "result": "passed" if len(ids) == task_count and terminal_count == task_count and integrity == "ok" else "failed",
            "interpretation": (
                "Diagnostic only; throughput is hardware/configuration-specific and does not "
                "prove crash safety, sustained-load capacity, or production readiness."
            ),
        }
    finally:
        if old_database_env is None:
            os.environ.pop("TASK_RUNTIME_DB_PATH", None)
        else:
            os.environ["TASK_RUNTIME_DB_PATH"] = old_database_env
        if old_lock_env is None:
            os.environ.pop("TASK_RUNTIME_LOCK_PATH", None)
        else:
            os.environ["TASK_RUNTIME_LOCK_PATH"] = old_lock_env


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=int, default=1000, help="Number of disposable tasks (1..100000).")
    parser.add_argument("--producers", type=int, default=4, help="Concurrent enqueue workers (1..16).")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent claim/complete workers (1..16).")
    parser.add_argument("--output", type=Path, help="Optional JSON report path.")
    args = parser.parse_args()

    try:
        with tempfile.TemporaryDirectory(prefix="task-runtime-bench-") as temp:
            root = Path(temp)
            report = run_benchmark(
                task_count=args.tasks,
                producers=args.producers,
                workers=args.workers,
                database_path=str(root / "task-runtime.sqlite3"),
                lock_path=str(root / "task-runtime.lock"),
            )
    except (ValueError, RuntimeError, OSError) as exc:
        parser.error(str(exc))

    encoded = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded, encoding="utf-8")
    print(encoded, end="")
    return 0 if report["result"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

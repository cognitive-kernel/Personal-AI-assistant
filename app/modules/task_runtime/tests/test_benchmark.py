from __future__ import annotations

import os

import pytest

from task_runtime.scripts.benchmark import run_benchmark


def test_task_queue_benchmark_uses_only_a_new_private_store(tmp_path, monkeypatch):
    configured_database = tmp_path / "configured.sqlite3"
    configured_lock = tmp_path / "configured.lock"
    configured_database.write_bytes(b"configured database")
    configured_lock.write_bytes(b"configured lock")
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(configured_database))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(configured_lock))

    benchmark_database = tmp_path / "benchmark.sqlite3"
    benchmark_lock = tmp_path / "benchmark.lock"
    report = run_benchmark(
        task_count=12,
        producers=3,
        workers=4,
        database_path=str(benchmark_database),
        lock_path=str(benchmark_lock),
    )

    assert report["result"] == "passed"
    assert report["task_count_requested"] == 12
    assert report["task_count_enqueued"] == 12
    assert report["task_count_succeeded"] == 12
    assert report["producer_workers"] == 3
    assert report["consumer_workers"] == 4
    assert report["enqueue_tasks_per_second"] > 0
    assert report["claim_and_complete_tasks_per_second"] > 0
    assert report["sqlite_integrity"] == "ok"
    assert report["database_bytes"] > 0
    assert configured_database.read_bytes() == b"configured database"
    assert configured_lock.read_bytes() == b"configured lock"
    assert os.environ["TASK_RUNTIME_DB_PATH"] == str(configured_database)
    assert os.environ["TASK_RUNTIME_LOCK_PATH"] == str(configured_lock)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"task_count": 0, "producers": 1, "workers": 1}, "task_count"),
        ({"task_count": 1, "producers": 17, "workers": 1}, "producers"),
        ({"task_count": 1, "producers": 1, "workers": 0}, "workers"),
    ],
)
def test_task_queue_benchmark_rejects_out_of_bounds_parameters(tmp_path, kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_benchmark(
            **kwargs,
            database_path=str(tmp_path / "benchmark.sqlite3"),
            lock_path=str(tmp_path / "benchmark.lock"),
        )


def test_task_queue_benchmark_rejects_same_file_for_database_and_lock(tmp_path):
    shared = tmp_path / "shared.sqlite3"
    with pytest.raises(ValueError, match="different files"):
        run_benchmark(
            task_count=1,
            producers=1,
            workers=1,
            database_path=str(shared),
            lock_path=str(shared),
        )
    assert not shared.exists()


def test_task_queue_benchmark_refuses_configured_task_runtime_store(tmp_path, monkeypatch):
    configured = tmp_path / "configured.sqlite3"
    lock = tmp_path / "configured.lock"
    configured.write_bytes(b"preserve")
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(configured))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(lock))

    with pytest.raises(ValueError, match="configured Task Runtime"):
        run_benchmark(
            task_count=1,
            producers=1,
            workers=1,
            database_path=str(configured),
            lock_path=str(tmp_path / "benchmark.lock"),
        )

    assert configured.read_bytes() == b"preserve"

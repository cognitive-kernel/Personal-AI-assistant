from __future__ import annotations

import pytest

from app.modules.task_runtime.locking import mutation_lock, lock_path
from app.modules.task_runtime.migrations import initialize_store
from app.modules.task_runtime.manager import create_task, claim_next_task, request_cancel
from app.modules.task_runtime.mutation_guard import mutation_guard
from app.modules.task_runtime.contracts import TaskManagerError


def test_mutation_guard_accepts_exact_live_task_contract(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "queue.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "queue.lock"))
    initialize_store()
    task = create_task("domain.write", {"record_id": 41, "revision": 3})
    claimed = claim_next_task("worker-a", lease_seconds=60)

    with mutation_guard(
        task_id=task["id"], worker_id="worker-a",
        lease_epoch=claimed["lease_epoch"], expected_task_type="domain.write",
        expected_payload={"record_id": 41, "revision": 3},
    ) as assert_current:
        assert assert_current()["lease_owner"] == "worker-a"


def test_mutation_guard_rejects_stale_epoch_and_changed_payload(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "queue.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "queue.lock"))
    initialize_store()
    task = create_task("domain.write", {"record_id": 41})
    claimed = claim_next_task("worker-a", lease_seconds=60)

    with pytest.raises(TaskManagerError, match="payload"):
        with mutation_guard(
            task_id=task["id"], worker_id="worker-a",
            lease_epoch=claimed["lease_epoch"], expected_task_type="domain.write",
            expected_payload={"record_id": 42},
        ):
            pass

    request_cancel(task["id"])
    with pytest.raises(TaskManagerError):
        with mutation_guard(
            task_id=task["id"], worker_id="worker-a",
            lease_epoch=claimed["lease_epoch"], expected_task_type="domain.write",
            expected_payload={"record_id": 41},
        ):
            pass


def test_lock_rejects_symlink_path(tmp_path, monkeypatch):
    real = tmp_path / "real.lock"
    real.write_text("", encoding="utf-8")
    link = tmp_path / "linked.lock"
    try:
        link.symlink_to(real)
    except (OSError, NotImplementedError):
        pytest.skip("Symlink creation is not available on this platform.")
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(link))
    with pytest.raises(RuntimeError, match="symbolic link"):
        with mutation_lock():
            pass



def test_lock_path_cannot_alias_task_database(tmp_path, monkeypatch):
    database = tmp_path / "same.sqlite3"
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(database))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(database))
    with pytest.raises(RuntimeError, match="different from its database"):
        lock_path()


def test_mutation_guard_rejects_pause_requested_task(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "queue.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "queue.lock"))
    initialize_store()
    task = create_task("domain.write", {"record_id": 41})
    claimed = claim_next_task("worker-a", lease_seconds=60)
    from app.modules.task_runtime.manager import request_pause

    request_pause(task["id"])
    with pytest.raises(TaskManagerError, match="actively running"):
        with mutation_guard(
            task_id=task["id"], worker_id="worker-a",
            lease_epoch=claimed["lease_epoch"], expected_task_type="domain.write",
            expected_payload={"record_id": 41},
        ):
            pass



def test_mutation_guard_can_validate_through_an_injected_task_runtime(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "injected-runtime.lock"))
    calls = []

    def owned_task_provider(task_id, worker_id, *, lease_epoch):
        calls.append((task_id, worker_id, lease_epoch))
        return {
            "id": task_id,
            "lease_owner": worker_id,
            "lease_epoch": lease_epoch,
            "status": "running",
            "task_type": "domain.write",
            "payload": {"record_id": 41},
        }

    with mutation_guard(
        task_id=41,
        worker_id="injected-worker",
        lease_epoch=7,
        expected_task_type="domain.write",
        expected_payload={"record_id": 41},
        owned_task_provider=owned_task_provider,
    ) as assert_current:
        assert assert_current()["lease_owner"] == "injected-worker"

    assert calls == [
        (41, "injected-worker", 7),
        (41, "injected-worker", 7),
    ]

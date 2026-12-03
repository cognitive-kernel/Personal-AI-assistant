import threading
import time

import pytest

from app import task_manager
from app.modules.task_runtime.database import connection as task_runtime_connection
from app.task_runtime import TaskRuntime, reject_unregistered_task
from app.task_worker import PermanentTaskError


def test_unregistered_task_handler_fails_closed():
    with pytest.raises(PermanentTaskError, match="No registered handler"):
        reject_unregistered_task({}, None, None)


@pytest.fixture
def runtime_store(tmp_path, monkeypatch):
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(tmp_path / "task-runtime.sqlite3"))
    monkeypatch.setenv("TASK_RUNTIME_LOCK_PATH", str(tmp_path / "task-runtime.lock"))
    task_manager.initialize_task_store()


def test_unregistered_task_type_is_terminally_failed(runtime_store):
    task = task_manager.create_task("runtime.unregistered", {})
    runtime = TaskRuntime(
        {"runtime.unregistered": reject_unregistered_task},
        poll_interval=0.05,
        lease_seconds=10,
    )
    runtime.start()
    try:
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            saved = task_manager.get_task(task["id"])
            if saved["status"] == "failed":
                break
            time.sleep(0.05)
        assert saved["status"] == "failed"
        assert "No registered handler" in (saved.get("error") or "")
    finally:
        assert runtime.stop(timeout=3) is True


def test_runtime_processes_queued_task_and_stops_cleanly(runtime_store):
    finished = threading.Event()
    task = task_manager.create_task("runtime.echo", {"value": 42})

    def handler(payload, checkpoint, context):
        context.checkpoint({"phase": "handled"})
        finished.set()
        return {"value": payload["value"]}

    runtime = TaskRuntime({"runtime.echo": handler}, poll_interval=0.05, lease_seconds=10)
    runtime.start()
    runtime.start()  # idempotent
    assert finished.wait(timeout=3)

    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        saved = task_manager.get_task(task["id"])
        if saved["status"] == "succeeded":
            break
        time.sleep(0.01)

    assert saved["status"] == "succeeded"
    assert saved["result"] == {"value": 42}
    assert runtime.stop(timeout=3) is True
    assert runtime.is_running is False


def test_runtime_shutdown_when_idle(runtime_store):
    runtime = TaskRuntime({"runtime.noop": lambda *_: {"ok": True}}, poll_interval=0.05)
    runtime.start()
    assert runtime.is_running is True
    assert runtime.stop(timeout=3) is True
    assert runtime.is_running is False


def test_runtime_validates_worker_and_poll_configuration():
    with pytest.raises(ValueError):
        TaskRuntime({"valid": lambda *_: {}}, worker_count=0)
    with pytest.raises(ValueError):
        TaskRuntime({"valid": lambda *_: {}}, poll_interval=0)
    with pytest.raises(ValueError):
        TaskRuntime({}, worker_count=1)



def test_new_runtime_reclaims_expired_lease_and_resumes_from_checkpoint(runtime_store):
    task = task_manager.create_task(
        "runtime.recover", {"value": "persisted"}, max_attempts=3
    )
    claimed = task_manager.claim_next_task("previous-process", lease_seconds=30)
    assert claimed["id"] == task["id"]
    task_manager.save_checkpoint(
        task["id"], "previous-process", {"phase": "before_restart", "cursor": 17},
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET lease_expires_at=? WHERE id=?",
            ("2000-01-01T00:00:00.000000+00:00", task["id"]),
        )

    observed = {}

    def resume_handler(payload, checkpoint, context):
        observed["payload"] = payload
        observed["checkpoint"] = checkpoint
        context.checkpoint({"phase": "resumed", "cursor": checkpoint["cursor"]})
        return {"resumed": True, "cursor": checkpoint["cursor"]}

    runtime = TaskRuntime(
        {"runtime.recover": resume_handler}, poll_interval=0.05, lease_seconds=10
    )
    runtime.start()
    deadline = time.monotonic() + 3
    saved = task_manager.get_task(task["id"])
    while time.monotonic() < deadline and saved["status"] != "succeeded":
        time.sleep(0.01)
        saved = task_manager.get_task(task["id"])
    assert runtime.stop(timeout=3) is True

    assert observed["payload"] == {"value": "persisted"}
    assert observed["checkpoint"] == {"phase": "before_restart", "cursor": 17}
    assert saved["status"] == "succeeded"
    assert saved["attempts"] == 2
    assert saved["checkpoint"] == {"phase": "resumed", "cursor": 17}
    assert saved["result"] == {"resumed": True, "cursor": 17}



def test_runtime_runs_maintenance_callback_after_queue_reconciliation(runtime_store):
    called = threading.Event()

    def maintenance():
        called.set()

    runtime = TaskRuntime(
        {"runtime.noop": lambda *_: {"ok": True}},
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=30,
    )
    runtime.start()
    assert called.wait(timeout=3)
    assert runtime.stop(timeout=3) is True


def test_runtime_serializes_maintenance_callback_across_workers(runtime_store):
    entered = threading.Event()
    release = threading.Event()
    lock = threading.Lock()
    active = 0
    max_active = 0

    def maintenance():
        nonlocal active, max_active
        with lock:
            active += 1
            max_active = max(max_active, active)
            entered.set()
        release.wait(timeout=1)
        with lock:
            active -= 1

    runtime = TaskRuntime(
        {"runtime.noop": lambda *_: {"ok": True}},
        worker_count=3,
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=1,
    )
    runtime.start()
    assert entered.wait(timeout=3)
    time.sleep(0.1)
    release.set()
    assert runtime.stop(timeout=3) is True
    assert max_active == 1



def test_cleanup_maintenance_never_marks_an_active_task_terminal(runtime_store):
    started = threading.Event()
    release = threading.Event()
    callback_done = threading.Event()
    observed_terminal_ids = []

    task = task_manager.create_task("sandbox.long-running", {"value": 1})

    def long_handler(payload, checkpoint, context):
        started.set()
        assert release.wait(timeout=3)
        return {"finished": True}

    def maintenance():
        if not started.wait(timeout=3):
            return
        observed_terminal_ids.extend(
            task_manager.list_terminal_task_ids(min_terminal_age_seconds=0)
        )
        callback_done.set()

    runtime = TaskRuntime(
        {"sandbox.long-running": long_handler, "runtime.noop": lambda *_: {"ok": True}},
        worker_count=2,
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=1,
    )
    runtime.start()
    try:
        assert started.wait(timeout=3)
        assert callback_done.wait(timeout=3)
        assert task["id"] not in observed_terminal_ids
        assert task_manager.get_task(task["id"])["status"] == "running"
    finally:
        release.set()
        assert runtime.stop(timeout=3) is True


def test_expired_sandbox_lease_is_reconciled_before_cleanup_callback(runtime_store):
    task = task_manager.create_task(
        "sandbox.run_python",
        {"source_code": "print('never replayed')"},
        max_attempts=1,
    )
    claimed = task_manager.claim_next_task("crashed-worker", lease_seconds=30)
    assert claimed["id"] == task["id"]
    task_manager.save_checkpoint(
        task["id"], "crashed-worker",
        {"phase": "sandbox_started", "source_sha256": "a" * 64},
        lease_epoch=claimed["lease_epoch"],
    )
    with task_runtime_connection() as conn:
        conn.execute(
            "UPDATE task_queue SET lease_expires_at=?, updated_at=? WHERE id=?",
            (
                "2000-01-01T00:00:00.000000+00:00",
                "2000-01-01T00:00:00.000000+00:00",
                task["id"],
            ),
        )

    observed = {}
    callback_done = threading.Event()

    def maintenance():
        saved = task_manager.get_task(task["id"])
        observed["status"] = saved["status"]
        observed["terminal_ids"] = task_manager.list_terminal_task_ids(
            min_terminal_age_seconds=0
        )
        callback_done.set()

    runtime = TaskRuntime(
        {"runtime.noop": lambda *_: {"ok": True}},
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=1,
    )
    runtime.start()
    try:
        assert callback_done.wait(timeout=3)
        saved = task_manager.get_task(task["id"])
        assert observed["status"] == "failed"
        assert task["id"] in observed["terminal_ids"]
        assert saved["checkpoint"]["phase"] == "sandbox_started"
        assert saved["attempts"] == 1
    finally:
        assert runtime.stop(timeout=3) is True



def test_blocked_maintenance_does_not_block_task_workers(runtime_store):
    maintenance_started = threading.Event()
    release_maintenance = threading.Event()
    task_finished = threading.Event()

    def maintenance():
        maintenance_started.set()
        release_maintenance.wait(timeout=3)

    runtime = TaskRuntime(
        {"runtime.echo": lambda *_: task_finished.set() or {"ok": True}},
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=30,
    )
    runtime.start()
    try:
        assert maintenance_started.wait(timeout=3)
        task_manager.create_task("runtime.echo", {})
        assert task_finished.wait(timeout=3)
    finally:
        release_maintenance.set()
        assert runtime.stop(timeout=3) is True


def test_runtime_rolls_back_threads_when_startup_fails_partway(runtime_store, monkeypatch):
    from app import task_runtime

    created = []

    class FakeThread:
        def __init__(self, *, target, args=(), name, daemon):
            self.target = target
            self.args = args
            self.name = name
            self.daemon = daemon
            self.alive = False
            created.append(self)

        def start(self):
            if len(created) == 2:
                raise RuntimeError("simulated thread creation failure")
            self.alive = True

        def is_alive(self):
            return self.alive

        def join(self, timeout=None):
            self.alive = False

    monkeypatch.setattr(task_runtime.threading, "Thread", FakeThread)
    runtime = TaskRuntime(
        {"runtime.start-failure": lambda *_: {"ok": True}},
        worker_count=2,
        poll_interval=0.05,
    )

    with pytest.raises(RuntimeError, match="simulated thread creation failure"):
        runtime.start()

    assert len(created) == 2
    assert all(not thread.is_alive() for thread in created)
    assert runtime.is_running is False

def test_runtime_restarts_partial_worker_set_after_worker_thread_exits(runtime_store, monkeypatch):
    failed_once = threading.Event()
    worker_exited = threading.Event()
    original_run_worker = TaskRuntime._run_worker

    def run_worker(runtime, worker):
        if worker.worker_label.endswith("-1") and not failed_once.is_set():
            failed_once.set()
            worker_exited.set()
            return
        original_run_worker(runtime, worker)

    monkeypatch.setattr(TaskRuntime, "_run_worker", run_worker)
    runtime = TaskRuntime(
        {"runtime.noop": lambda *_: {"ok": True}},
        worker_count=2,
        poll_interval=0.05,
    )
    runtime.start()
    previous_threads = list(runtime._threads)
    try:
        assert worker_exited.wait(timeout=3)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and runtime.is_healthy:
            time.sleep(0.01)

        assert runtime.is_running is True
        assert runtime.is_healthy is False

        runtime.start()

        assert all(not thread.is_alive() for thread in previous_threads)
        assert len(runtime._threads) == 2
        assert runtime.is_healthy is True
    finally:
        assert runtime.stop(timeout=3) is True


def test_runtime_restarts_when_maintenance_thread_exits(runtime_store, monkeypatch):
    failed_once = threading.Event()
    maintenance_recovered = threading.Event()
    original_run_maintenance = TaskRuntime._run_maintenance

    def run_maintenance(runtime):
        if not failed_once.is_set():
            failed_once.set()
            return
        original_run_maintenance(runtime)

    monkeypatch.setattr(TaskRuntime, "_run_maintenance", run_maintenance)

    def maintenance():
        maintenance_recovered.set()

    runtime = TaskRuntime(
        {"runtime.noop": lambda *_: {"ok": True}},
        poll_interval=0.05,
        maintenance_callback=maintenance,
        maintenance_interval=30,
    )
    runtime.start()
    previous_threads = list(runtime._threads)
    previous_maintenance = runtime._maintenance_thread
    try:
        assert failed_once.wait(timeout=3)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and runtime.is_healthy:
            time.sleep(0.01)

        assert runtime.is_running is True
        assert runtime.is_healthy is False

        runtime.start()

        assert maintenance_recovered.wait(timeout=3)
        assert all(not thread.is_alive() for thread in previous_threads)
        assert previous_maintenance is not None
        assert not previous_maintenance.is_alive()
        assert runtime.is_healthy is True
    finally:
        assert runtime.stop(timeout=3) is True


def test_runtime_restart_after_timed_out_stop_waits_for_old_worker(runtime_store):
    handler_started = threading.Event()
    release_handler = threading.Event()
    task_manager.create_task("runtime.blocking", {})

    def blocking_handler(_payload, _checkpoint, _context):
        handler_started.set()
        assert release_handler.wait(timeout=5)
        return {"finished": True}

    runtime = TaskRuntime({"runtime.blocking": blocking_handler}, poll_interval=0.05)
    runtime.start()
    previous_worker = runtime._threads[0]
    try:
        assert handler_started.wait(timeout=3)
        assert runtime.stop(timeout=0) is False
        # A stop request means the runtime is no longer healthy, even while a
        # cooperative handler is still unwinding.
        assert runtime.is_healthy is False

        release_handler.set()
        previous_worker.join(timeout=3)
        assert not previous_worker.is_alive()

        runtime.start()
        assert runtime.is_healthy is True
        assert runtime._threads[0] is not previous_worker
    finally:
        release_handler.set()
        assert runtime.stop(timeout=3) is True


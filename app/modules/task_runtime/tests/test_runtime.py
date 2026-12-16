from task_runtime.runtime import TaskRuntime


class FakeWorker:
    def __init__(self, name, handlers, **kwargs):
        self.name = name
        self.handlers = handlers

    def run_once(self):
        return False


def test_scheduler_uses_injected_worker_factory_and_stops():
    created = []

    def factory(name, handlers, **kwargs):
        worker = FakeWorker(name, handlers, **kwargs)
        created.append(worker)
        return worker

    runtime = TaskRuntime(
        {},
        worker_factory=factory,
        worker_prefix="portable-test",
        poll_interval=0.05,
    )

    # Construction validates the worker contract before starting threads.
    assert created[0].name == "portable-test-validation"
    runtime.start()
    assert runtime.is_running
    assert runtime.stop(timeout=1.0) is True
    assert not runtime.is_running
    assert any(worker.name == "portable-test-1" for worker in created)


def test_scheduler_rejects_missing_worker_factory():
    try:
        TaskRuntime({})
    except TypeError as exc:
        assert "worker_factory" in str(exc)
    else:
        raise AssertionError("worker_factory must be required")



def test_supervisor_restarts_a_worker_that_exits_unexpectedly():
    import threading

    restarted = threading.Event()
    attempts = {"supervised-1": 0}

    class CrashingWorker:
        def run_once(self):
            raise SystemExit("simulated worker termination")

    class RecoveredWorker:
        def run_once(self):
            restarted.set()
            return False

    def factory(name, handlers, **kwargs):
        if name.endswith("-validation"):
            return FakeWorker(name, handlers)
        attempts[name] = attempts.get(name, 0) + 1
        if attempts[name] == 1:
            return CrashingWorker()
        return RecoveredWorker()

    runtime = TaskRuntime(
        {},
        worker_factory=factory,
        worker_prefix="supervised",
        poll_interval=0.05,
        supervisor_interval=0.05,
    )

    runtime.start()
    assert restarted.wait(timeout=2.0)
    assert runtime.is_healthy
    assert attempts["supervised-1"] >= 2
    assert runtime.stop(timeout=1.0) is True


def test_supervisor_interval_is_bounded():
    import pytest

    for value in (0, 0.01, 61, True):
        with pytest.raises(ValueError, match="supervisor_interval"):
            TaskRuntime({}, worker_factory=lambda *_args, **_kwargs: FakeWorker("x", {}), supervisor_interval=value)

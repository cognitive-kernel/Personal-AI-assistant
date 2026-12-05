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

import threading

import pytest

from learning_module.application import lifecycle


@pytest.fixture(autouse=True)
def stop_existing_maintenance():
    lifecycle.stop_maintenance(timeout=2.0)
    yield
    assert lifecycle.stop_maintenance(timeout=2.0)


def test_periodic_maintenance_runs_each_learning_owner(monkeypatch):
    calls = []
    dispatched = threading.Event()

    monkeypatch.setattr(
        lifecycle.task_lifecycle,
        "reconcile_queued_learning_tasks",
        lambda: calls.append("reconcile") or 1,
    )
    monkeypatch.setattr(
        lifecycle.curriculum_tasks,
        "maintain_release_watch",
        lambda **_kwargs: calls.append("release") or {"queued": 0},
    )
    monkeypatch.setattr(
        lifecycle.browser_learning,
        "recover_interrupted_courses",
        lambda: calls.append("recover"),
    )

    def dispatch():
        calls.append("dispatch")
        dispatched.set()

    monkeypatch.setattr(lifecycle.browser_learning, "dispatch_next_course", dispatch)

    lifecycle.start_maintenance(interval_seconds=0.05)

    assert dispatched.wait(timeout=2.0)
    assert lifecycle.maintenance_running()
    assert lifecycle.stop_maintenance(timeout=2.0)
    assert calls == ["reconcile", "release", "recover", "dispatch"]


def test_maintenance_failure_in_one_owner_does_not_skip_later_owners(monkeypatch, caplog):
    calls = []

    monkeypatch.setattr(
        lifecycle.task_lifecycle,
        "reconcile_queued_learning_tasks",
        lambda: (_ for _ in ()).throw(RuntimeError("injected reconciliation failure")),
    )
    monkeypatch.setattr(
        lifecycle.curriculum_tasks,
        "maintain_release_watch",
        lambda **_kwargs: calls.append("release") or {"queued": 0},
    )
    monkeypatch.setattr(
        lifecycle.browser_learning,
        "recover_interrupted_courses",
        lambda: calls.append("recover"),
    )
    monkeypatch.setattr(
        lifecycle.browser_learning,
        "dispatch_next_course",
        lambda: calls.append("dispatch"),
    )

    lifecycle.maintain_once()

    assert calls == ["release", "recover", "dispatch"]
    assert "Learning queued-task reconciliation failed" in caplog.text


def test_start_is_idempotent_for_same_configuration(monkeypatch):
    dispatched = threading.Event()
    monkeypatch.setattr(
        lifecycle,
        "maintain_once",
        lambda: dispatched.set(),
    )

    lifecycle.start_maintenance(interval_seconds=0.05)
    first_thread = lifecycle._thread
    lifecycle.start_maintenance(interval_seconds=0.05)

    assert dispatched.wait(timeout=2.0)
    assert lifecycle._thread is first_thread
    with pytest.raises(RuntimeError, match="different interval"):
        lifecycle.start_maintenance(interval_seconds=0.1)


def test_start_refuses_to_overlap_a_worker_that_is_still_stopping(monkeypatch):
    entered = threading.Event()
    release = threading.Event()

    def blocked_maintenance():
        entered.set()
        release.wait(timeout=2.0)

    monkeypatch.setattr(lifecycle, "maintain_once", blocked_maintenance)
    lifecycle.start_maintenance(interval_seconds=0.05)

    assert entered.wait(timeout=2.0)
    assert lifecycle.stop_maintenance(timeout=0.0) is False
    assert lifecycle.maintenance_running() is False
    with pytest.raises(RuntimeError, match="still stopping"):
        lifecycle.start_maintenance(interval_seconds=0.05)

    release.set()
    assert lifecycle.stop_maintenance(timeout=2.0) is True


@pytest.mark.parametrize("interval", [0, -1, 86401, float("inf"), True, "1"])
def test_start_rejects_invalid_interval(interval):
    with pytest.raises(ValueError, match="interval_seconds"):
        lifecycle.start_maintenance(interval_seconds=interval)


@pytest.mark.parametrize("timeout", [-1, float("nan"), True, "1"])
def test_stop_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="timeout"):
        lifecycle.stop_maintenance(timeout=timeout)

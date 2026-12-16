import threading
import time

import pytest

from sandbox_runner.application import lifecycle


@pytest.fixture(autouse=True)
def stop_existing_maintenance():
    lifecycle.stop_maintenance(timeout=2.0)
    yield
    assert lifecycle.stop_maintenance(timeout=2.0)


def test_maintenance_runs_immediately_and_repeats_until_stopped(monkeypatch):
    calls = []
    second_call = threading.Event()

    def cleanup():
        calls.append(True)
        if len(calls) >= 2:
            second_call.set()

    monkeypatch.setattr(lifecycle, "cleanup_terminal_containers", cleanup)

    lifecycle.start_maintenance(interval_seconds=0.05)

    assert second_call.wait(timeout=2.0)
    assert lifecycle.maintenance_running()
    assert lifecycle.stop_maintenance(timeout=2.0)
    count_after_stop = len(calls)
    time.sleep(0.08)
    assert len(calls) == count_after_stop


def test_maintenance_continues_after_cleanup_failure(monkeypatch, caplog):
    recovered = threading.Event()
    calls = []

    def cleanup():
        calls.append(True)
        if len(calls) == 1:
            raise RuntimeError("injected cleanup failure")
        recovered.set()

    monkeypatch.setattr(lifecycle, "cleanup_terminal_containers", cleanup)

    lifecycle.start_maintenance(interval_seconds=0.05)

    assert recovered.wait(timeout=2.0)
    assert "Sandbox terminal-container maintenance failed" in caplog.text


def test_start_is_idempotent_for_same_configuration(monkeypatch):
    called = threading.Event()
    monkeypatch.setattr(
        lifecycle,
        "cleanup_terminal_containers",
        lambda: called.set(),
    )

    lifecycle.start_maintenance(interval_seconds=10)
    first_thread = lifecycle._thread
    lifecycle.start_maintenance(interval_seconds=10)

    assert called.wait(timeout=2.0)
    assert lifecycle._thread is first_thread
    with pytest.raises(RuntimeError, match="different interval"):
        lifecycle.start_maintenance(interval_seconds=20)


@pytest.mark.parametrize("interval", [0, -1, 86401, float("inf"), True, "1"])
def test_start_rejects_invalid_interval(interval):
    with pytest.raises(ValueError, match="interval_seconds"):
        lifecycle.start_maintenance(interval_seconds=interval)


@pytest.mark.parametrize("timeout", [-1, float("nan"), True, "1"])
def test_stop_rejects_invalid_timeout(timeout):
    with pytest.raises(ValueError, match="timeout"):
        lifecycle.stop_maintenance(timeout=timeout)

def test_standalone_app_owns_maintenance_lifespan(monkeypatch):
    from fastapi.testclient import TestClient

    from sandbox_runner.api.app import create_app

    calls = []
    from sandbox_runner.api import app as sandbox_api_app
    monkeypatch.setattr(sandbox_api_app, "start_maintenance", lambda: calls.append("start"))
    monkeypatch.setattr(sandbox_api_app, "stop_maintenance", lambda **_kwargs: calls.append("stop") or True)

    with TestClient(create_app()) as client:
        assert client.get("/healthz").json() == {
            "module": "sandbox",
            "status": "ok",
            "contract_version": 1,
        }

    assert calls == ["start", "stop"]

def test_start_refuses_to_overlap_a_worker_that_is_still_stopping(monkeypatch):
    entered = threading.Event()
    release = threading.Event()

    def blocked_cleanup():
        entered.set()
        release.wait(timeout=2.0)

    monkeypatch.setattr(lifecycle, "cleanup_terminal_containers", blocked_cleanup)
    lifecycle.start_maintenance(interval_seconds=10)

    assert entered.wait(timeout=2.0)
    assert lifecycle.stop_maintenance(timeout=0.0) is False
    assert lifecycle.maintenance_running() is False
    with pytest.raises(RuntimeError, match="still stopping"):
        lifecycle.start_maintenance(interval_seconds=10)

    release.set()
    assert lifecycle.stop_maintenance(timeout=2.0) is True

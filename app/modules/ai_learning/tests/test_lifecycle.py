from types import SimpleNamespace

import pytest

from ai_learning.application import lifecycle


def _adapter(monkeypatch, **overrides):
    values = {
        "recover_pending_runs": lambda: {"status": "idle", "run_id": None, "recovered_run_ids": []},
        "watchdog_has_work": lambda: False,
        "recover_orphaned_runs": lambda: {"status": "idle", "active": False},
        "stop_browser_automation": lambda: None,
    }
    values.update(overrides)
    adapter = SimpleNamespace(**values)
    monkeypatch.setattr(lifecycle, "_browser_automation", lambda: adapter)
    return adapter


def test_startup_recovery_and_scheduler_are_module_owned(monkeypatch):
    calls = []
    monkeypatch.setattr(lifecycle.config, "is_enabled", lambda: True)
    _adapter(
        monkeypatch,
        recover_pending_runs=lambda: calls.append("startup"),
        stop_browser_automation=lambda: calls.append("stop"),
    )

    lifecycle.start_maintenance(interval_seconds=60)
    try:
        assert calls == ["startup"]
        assert lifecycle.maintenance_running()
        lifecycle.start_maintenance(interval_seconds=60)
        assert calls == ["startup"]
    finally:
        assert lifecycle.stop_maintenance(timeout=1)

    assert calls == ["startup", "stop"]
    assert not lifecycle.maintenance_running()


def test_startup_recovery_is_skipped_when_feature_is_disabled(monkeypatch):
    calls = []
    monkeypatch.setattr(lifecycle.config, "is_enabled", lambda: False)
    _adapter(
        monkeypatch,
        recover_pending_runs=lambda: calls.append("unexpected"),
    )

    lifecycle.start_maintenance(interval_seconds=60)
    try:
        assert calls == []
        assert lifecycle.maintenance_running()
        assert lifecycle.maintain_once() is False
    finally:
        assert lifecycle.stop_maintenance(timeout=1)


def test_periodic_recovery_runs_only_after_read_only_watchdog_preflight(monkeypatch):
    calls = []
    monkeypatch.setattr(lifecycle.config, "is_enabled", lambda: True)
    _adapter(
        monkeypatch,
        watchdog_has_work=lambda: True,
        recover_orphaned_runs=lambda: calls.append("recover") or {"status": "recovered", "active": False},
    )

    assert lifecycle.maintain_once() is True
    assert calls == ["recover"]


def test_periodic_recovery_skips_when_watchdog_is_idle(monkeypatch):
    calls = []
    monkeypatch.setattr(lifecycle.config, "is_enabled", lambda: True)
    _adapter(
        monkeypatch,
        watchdog_has_work=lambda: False,
        recover_orphaned_runs=lambda: calls.append("unexpected"),
    )

    assert lifecycle.maintain_once() is False
    assert calls == []


def test_periodic_recovery_isolates_failures(monkeypatch):
    monkeypatch.setattr(lifecycle.config, "is_enabled", lambda: True)
    _adapter(
        monkeypatch,
        watchdog_has_work=lambda: (_ for _ in ()).throw(RuntimeError("database unavailable")),
    )

    assert lifecycle.maintain_once() is False


def test_scheduler_rejects_invalid_interval():
    with pytest.raises(ValueError):
        lifecycle.start_maintenance(interval_seconds=0)

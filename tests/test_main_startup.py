import asyncio
import os
import sqlite3

import pytest

from app import main


def _stub_startup_dependencies(monkeypatch, *, handlers=None):
    """Keep startup tests focused on module worker-lane composition."""
    monkeypatch.setattr(main.db, "init_databases", lambda: None)
    monkeypatch.setattr(main.db, "get_settings", lambda: {})
    monkeypatch.setattr(main.chat_history, "configure", lambda: None)
    monkeypatch.setattr(main.ollama, "configure_runtime", lambda **_kwargs: None)
    monkeypatch.setattr(main, "migrate_legacy_chat_candidates", lambda *_args: None)
    monkeypatch.setattr(main.task_manager, "initialize_task_store", lambda: None)
    monkeypatch.setattr(main.browser_learning, "recover_interrupted_courses", lambda: None)
    monkeypatch.setattr(main.browser_learning, "dispatch_next_course", lambda: None)
    monkeypatch.setattr(main.cloud_resources, "initialize_store", lambda: None)
    monkeypatch.setattr(
        main.cloud_resources,
        "ensure_daily_discovery_scheduled",
        lambda: {"status": "disabled_for_test"},
    )
    monkeypatch.setattr(main, "reconcile_queued_learning_tasks", lambda: 0)
    monkeypatch.setattr(main.ai_learning_config, "is_enabled", lambda: False)
    monkeypatch.setattr(main.learning_module, "start_maintenance", lambda: None)
    monkeypatch.setattr(main.knowledge_module, "start_maintenance", lambda: None)
    monkeypatch.setattr(main.learning_module, "stop_maintenance", lambda **_kwargs: True)
    monkeypatch.setattr(main.knowledge_module, "stop_maintenance", lambda **_kwargs: True)
    monkeypatch.setattr(main.sandbox_module, "start_maintenance", lambda: None)
    monkeypatch.setattr(main.sandbox_module, "stop_maintenance", lambda **_kwargs: True)
    monkeypatch.setattr(main.backup_scheduler, "start_backup_scheduler", lambda: None)
    monkeypatch.setattr(main, "workers_running", lambda: False)

    if handlers is None:
        handlers = {
            "research": {"research.answer": {"url": "http://127.0.0.1:8001"}},
            "learning": {"learning.run_job": {"url": "http://127.0.0.1:8002"}},
            "cloud_resources": {"cloud.discover_resources": {"url": "http://127.0.0.1:8003"}},
            "programming": {"programming.assist": {"url": "http://127.0.0.1:8004"}},
            "sandbox": {"sandbox.run": {"url": "http://127.0.0.1:8005"}},
            "knowledge": {"knowledge.verify": {"url": "http://127.0.0.1:8006"}},
            "experience": {"experience.run": {"url": "http://127.0.0.1:8007"}},
            "autonomous_engineering": {
                "autonomous_engineering.cleanup_runs": {"url": "http://127.0.0.1:8008"},
                "autonomous_engineering.cleanup_snapshot": {"url": "http://127.0.0.1:8008"},
                "autonomous_engineering.cleanup_batch": {"url": "http://127.0.0.1:8008"},
            },
        }

    def discover(*, module_names=None, **_kwargs):
        assert module_names is not None
        name = next(iter(module_names))
        return dict(handlers.get(name, {}))

    monkeypatch.setattr(main, "discover_task_handlers", discover)


def test_startup_configures_default_loopback_knowledge_api_origin(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    monkeypatch.delenv("KNOWLEDGE_API_BASE_URL", raising=False)
    monkeypatch.setattr(main, "start_worker_lanes", lambda _lanes: None)

    main.startup()

    assert os.environ["KNOWLEDGE_API_BASE_URL"] == "http://127.0.0.1:8000"


def test_startup_preserves_explicit_knowledge_api_origin(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    monkeypatch.setattr(main, "start_worker_lanes", lambda _lanes: None)

    main.startup()

    assert os.environ["KNOWLEDGE_API_BASE_URL"] == "http://127.0.0.1:8123"


def test_startup_rejects_unknown_settings_schema_before_starting_workers(tmp_path, monkeypatch):
    settings_path = tmp_path / "settings.db"
    monkeypatch.setattr(main.defaults, "settings_db_path", str(settings_path))
    monkeypatch.setattr(main.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.setattr(
        main.defaults, "cloud_resources_db_path", str(tmp_path / "cloud_resources.db")
    )
    started = []
    monkeypatch.setattr(main, "start_worker_lanes", lambda lanes: started.append(lanes))

    with sqlite3.connect(settings_path) as connection:
        connection.execute("CREATE TABLE unrecognized_settings (value TEXT)")
        connection.execute("INSERT INTO unrecognized_settings(value) VALUES ('preserve')")

    main.startup()

    assert main._startup_storage_error == "untracked_storage_schema"
    assert started == []
    backups = list(tmp_path.glob("settings.db.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(settings_path) as connection:
        assert connection.execute(
            "SELECT value FROM unrecognized_settings"
        ).fetchone() == ("preserve",)
        assert connection.execute(
            "SELECT 1 FROM sqlite_master WHERE name='schema_migrations'"
        ).fetchone() is None


def test_startup_composes_versioned_module_worker_lanes(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    started = []
    learning_maintenance_started = []
    knowledge_maintenance_started = []
    sandbox_maintenance_started = []
    monkeypatch.setattr(main.learning_module, "start_maintenance", lambda: learning_maintenance_started.append(True))
    monkeypatch.setattr(main.knowledge_module, "start_maintenance", lambda: knowledge_maintenance_started.append(True))
    monkeypatch.setattr(main.sandbox_module, "start_maintenance", lambda: sandbox_maintenance_started.append(True))
    monkeypatch.delenv("SANDBOX_MAINTENANCE_MODE", raising=False)
    reconciliations = []
    monkeypatch.setattr(main, "reconcile_queued_learning_tasks", lambda: reconciliations.append(True) or 0)
    monkeypatch.setattr(main, "start_worker_lanes", lambda lanes: started.append(lanes))

    main.startup()

    assert reconciliations == [True]
    assert learning_maintenance_started == [True]
    assert knowledge_maintenance_started == [True]
    assert sandbox_maintenance_started == [True]
    assert len(started) == 1
    lanes = started[0]
    by_prefix = {lane["worker_prefix"]: lane for lane in lanes}
    assert set(by_prefix) == {
        "chat-worker", "learning-worker", "system-worker", "programming-worker",
        "autonomous-engineering-worker"
    }
    assert set(by_prefix["chat-worker"]["handlers"]) == {"research.answer"}
    assert set(by_prefix["learning-worker"]["handlers"]) == {"learning.run_job"}
    assert set(by_prefix["system-worker"]["handlers"]) == {"cloud.discover_resources"}
    assert set(by_prefix["autonomous-engineering-worker"]["handlers"]) == {
        "autonomous_engineering.cleanup_runs",
        "autonomous_engineering.cleanup_snapshot",
        "autonomous_engineering.cleanup_batch",
    }
    assert set(by_prefix["programming-worker"]["handlers"]) == {
        "programming.assist", "sandbox.run", "knowledge.verify", "experience.run"
    }
    assert all(lane["restrict_task_types"] is True for lane in lanes)


def test_worker_lane_start_failure_is_cleaned_up_by_shutdown(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    stopped = []
    learning_stopped = []
    knowledge_stopped = []
    monkeypatch.setattr(
        main.knowledge_module,
        "stop_maintenance",
        lambda **_kwargs: knowledge_stopped.append(True) or True,
    )
    monkeypatch.setattr(
        main.learning_module,
        "stop_maintenance",
        lambda **_kwargs: learning_stopped.append(True) or True,
    )
    monkeypatch.setattr(
        main, "start_worker_lanes",
        lambda _lanes: (_ for _ in ()).throw(RuntimeError("injected worker startup failure")),
    )
    monkeypatch.setattr(
        main.ai_learning_browser_automation, "stop_browser_automation", lambda: None
    )
    monkeypatch.setattr(main.sandbox_module, "stop_maintenance", lambda **_kwargs: True)
    monkeypatch.setattr(
        main.backup_scheduler, "stop_backup_scheduler", lambda **_kwargs: None
    )
    monkeypatch.setattr(main, "stop_workers", lambda **_kwargs: stopped.append(True) or True)

    with pytest.raises(RuntimeError, match="injected worker startup failure"):
        main.startup()

    main.shutdown()
    assert knowledge_stopped == [True]
    assert learning_stopped == [True]
    assert stopped == [True]


def test_host_maintenance_only_handles_ai_learning_orphans(monkeypatch):
    recovered = []
    monkeypatch.setattr(main.ai_learning_config, "is_enabled", lambda: True)
    monkeypatch.setattr(main.ai_learning_browser_automation, "watchdog_has_work", lambda: True)
    monkeypatch.setattr(
        main.ai_learning_browser_automation,
        "recover_orphaned_runs",
        lambda: recovered.append(True),
    )

    main._maintain_ai_learning_maintenance()

    assert recovered == [True]


def test_ai_learning_maintenance_loop_runs_and_propagates_cancellation(monkeypatch):
    calls = []
    sleeps = []

    async def fake_sleep(interval):
        sleeps.append(interval)
        if len(sleeps) > 1:
            raise asyncio.CancelledError

    async def fake_run_in_threadpool(function):
        function()

    monkeypatch.setattr(main.asyncio, "sleep", fake_sleep)
    monkeypatch.setattr(main, "run_in_threadpool", fake_run_in_threadpool)
    monkeypatch.setattr(main, "_maintain_ai_learning_runtime", lambda: calls.append(True))

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(main._ai_learning_maintenance_loop(interval_seconds=0.25))

    assert sleeps == [0.25, 0.25]
    assert calls == [True]


def test_ai_learning_maintenance_no_longer_runs_sandbox_cleanup(monkeypatch):
    learning_calls = []
    sandbox_calls = []

    monkeypatch.setattr(main, "_maintain_ai_learning_maintenance", lambda: learning_calls.append(True))
    monkeypatch.setattr(
        main.sandbox_module,
        "cleanup_terminal_containers",
        lambda: sandbox_calls.append(True),
    )

    main._maintain_ai_learning_runtime()

    assert learning_calls == [True]
    assert sandbox_calls == []

def test_startup_leaves_sandbox_maintenance_to_external_service(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    monkeypatch.setenv("SANDBOX_MAINTENANCE_MODE", "external")
    monkeypatch.setattr(
        main.sandbox_module,
        "start_maintenance",
        lambda: pytest.fail("Host must not start a second Sandbox scheduler."),
    )
    monkeypatch.setattr(main, "start_worker_lanes", lambda _lanes: None)

    main.startup()
    main.shutdown()


def test_startup_rejects_unknown_sandbox_maintenance_mode_without_starting_scheduler(monkeypatch, caplog):
    _stub_startup_dependencies(monkeypatch)
    monkeypatch.setenv("SANDBOX_MAINTENANCE_MODE", "unexpected")
    monkeypatch.setattr(
        main.sandbox_module,
        "start_maintenance",
        lambda: pytest.fail("Invalid maintenance mode must not start a scheduler."),
    )
    monkeypatch.setattr(main, "start_worker_lanes", lambda _lanes: None)

    main.startup()

    assert "SANDBOX_MAINTENANCE_MODE must be" in caplog.text

def test_startup_starts_module_lifecycles_when_workers_are_already_running(monkeypatch):
    _stub_startup_dependencies(monkeypatch)
    started = []
    monkeypatch.setattr(main, "workers_running", lambda: True)
    monkeypatch.setattr(main.learning_module, "start_maintenance", lambda: started.append("learning"))
    monkeypatch.setattr(main.knowledge_module, "start_maintenance", lambda: started.append("knowledge"))
    monkeypatch.setattr(main.sandbox_module, "start_maintenance", lambda: started.append("sandbox"))
    monkeypatch.delenv("SANDBOX_MAINTENANCE_MODE", raising=False)

    main.startup()

    assert started == ["sandbox", "learning", "knowledge"]

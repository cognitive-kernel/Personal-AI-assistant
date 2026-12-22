"""Architecture fitness rules for the Autonomous Engineering backend.

These tests inspect every app/autonomous_engineering*.py module and run clean
import-order probes. They intentionally protect implementation ownership,
not merely naming or source layout.
"""
from __future__ import annotations

import ast
import subprocess
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _backend_trees():
    app_dir = ROOT / "app"
    module_dir = app_dir / "modules" / "autonomous_engineering"
    paths = [
        (f"app.{path.stem}", path)
        for path in sorted(app_dir.glob("autonomous_engineering*.py"))
    ] + [
        (
            "app.modules.autonomous_engineering."
            + ".".join(path.relative_to(module_dir).with_suffix("").parts),
            path,
        )
        for path in sorted(module_dir.rglob("*.py"))
        if path.name != "__init__.py" and "tests" not in path.relative_to(module_dir).parts and "scripts" not in path.relative_to(module_dir).parts
    ] + [
        (
            "app.host.adapters.autonomous_engineering." + path.stem,
            path,
        )
        for path in sorted((app_dir / "host" / "adapters" / "autonomous_engineering").glob("*.py"))
        if path.name != "__init__.py"
    ]
    return {
        module: (
            path,
            ast.parse(path.read_text(encoding="utf-8"), filename=str(path)),
        )
        for module, path in paths
    }


def _top_level_bindings(tree: ast.Module):
    for statement in tree.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            yield statement.target.id, statement.value
        elif isinstance(statement, ast.Assign):
            for target in statement.targets:
                if isinstance(target, ast.Name):
                    yield target.id, statement.value


def _call_name(node: ast.AST) -> str:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        prefix = _call_name(node.value)
        return f"{prefix}.{node.attr}" if prefix else node.attr
    return ""


def _has_call(value: ast.AST | None, expected_name: str) -> bool:
    return value is not None and any(
        isinstance(node, ast.Call)
        and _call_name(node.func).split(".")[-1] == expected_name
        for node in ast.walk(value)
    )


def _initializer_matches(value: ast.AST | None, kind: str) -> bool:
    if kind == "dict":
        return isinstance(value, ast.Dict)
    if kind == "none":
        return isinstance(value, ast.Constant) and value.value is None
    constructors = {
        "lock": "Lock",
        "local": "local",
        "executor": "ThreadPoolExecutor",
        "semaphore": "BoundedSemaphore",
    }
    return _has_call(value, constructors[kind])


def test_mutable_singletons_have_exactly_one_declared_owner():
    trees = _backend_trees()
    expected_owners = {
        "CONTROL_LOCK": ("app.modules.autonomous_engineering.application.control", "lock"),
        "_SETUP_LOCK": ("app.modules.autonomous_engineering.infrastructure.broker_setup", "lock"),
        "_STATUS_PROBE_CONTEXT": ("app.modules.autonomous_engineering.application.status_service", "local"),
        "_STATUS_EXECUTOR": ("app.modules.autonomous_engineering.application.status_service", "executor"),
        "_STATUS_EXECUTOR_SLOTS": ("app.modules.autonomous_engineering.application.status_service", "semaphore"),
        "_DIAGNOSTICS_CACHE": ("app.modules.autonomous_engineering.application.run_history", "dict"),
        "_DIAGNOSTICS_CACHE_LOCK": ("app.modules.autonomous_engineering.application.run_history", "lock"),
        "_TOOL_PROBE_CACHE": ("app.modules.autonomous_engineering.application.ollama_status", "dict"),
        "_RUN_PROGRESS_CACHE": ("app.modules.autonomous_engineering.application.progress_service", "dict"),
        "_RUN_PROGRESS_CACHE_LOCK": ("app.modules.autonomous_engineering.application.progress_service", "lock"),
        "_LOCK": ("app.modules.autonomous_engineering.application.model_pull", "lock"),
        "_JOBS": ("app.modules.autonomous_engineering.application.model_pull", "dict"),
        "_ACTIVE_JOB": ("app.modules.autonomous_engineering.application.model_pull", "none"),
    }

    for symbol, (expected_module, kind) in expected_owners.items():
        initializers = [
            (module, symbol_name)
            for module, (_path, tree) in trees.items()
            for symbol_name, value in _top_level_bindings(tree)
            if symbol_name == symbol and _initializer_matches(value, kind)
        ]
        assert initializers == [(expected_module, symbol)], (
            f"{symbol} must be constructed once by {expected_module}; "
            f"found {initializers!r}"
        )


def test_router_facade_does_not_construct_shared_runtime_state():
    facade_path = ROOT / "app" / "autonomous_engineering.py"
    tree = ast.parse(facade_path.read_text(encoding="utf-8"), filename=str(facade_path))
    forbidden = []
    for symbol, value in _top_level_bindings(tree):
        if symbol.endswith("_CACHE") and isinstance(value, ast.Dict):
            forbidden.append((symbol, "mutable cache literal"))
        if value is not None and any(
            isinstance(node, ast.Call)
            and _call_name(node.func).split(".")[-1]
            in {"Lock", "RLock", "BoundedSemaphore", "ThreadPoolExecutor", "local"}
            for node in ast.walk(value)
        ):
            forbidden.append((symbol, "runtime singleton constructor"))
    assert not forbidden, (
        "The FastAPI facade may expose compatibility aliases, but cannot own "
        f"mutable runtime state: {forbidden!r}"
    )


def test_state_lock_implementations_have_one_authoritative_module():
    app_dir = ROOT / "app"
    expected = {
        "execution_state_directory": "app.modules.autonomous_engineering.infrastructure.state",
        "exclusive_file_lock": "app.modules.autonomous_engineering.infrastructure.locking",
        "durable_state_lock": "app.modules.autonomous_engineering.infrastructure.state",
        "repository_execution_lock": "app.modules.autonomous_engineering.infrastructure.execution_lock",
        "checkpoint_store_lock": "app.modules.autonomous_engineering.infrastructure.checkpoint_lock",
        "dispatch_admission_lock": "app.modules.autonomous_engineering.infrastructure.dispatch_lock",
    }
    definitions = {}
    module_dir = app_dir / "modules" / "autonomous_engineering"
    source_paths = list(app_dir.glob("autonomous_engineering*.py")) + [
        path for path in module_dir.rglob("*.py") if path.name != "__init__.py" and "tests" not in path.relative_to(module_dir).parts
    ]
    for path in source_paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        module = (
            f"app.{path.stem}" if path.parent == app_dir
            else "app.modules.autonomous_engineering." + ".".join(path.relative_to(module_dir).with_suffix("").parts)
        )
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                definitions.setdefault(node.name, []).append(module)

    for function, expected_module in expected.items():
        assert definitions.get(function) == [expected_module], (
            f"{function} must be implemented only in {expected_module}; "
            f"found {definitions.get(function)!r}"
        )

    # CLI-era modules are intentional compatibility adapters. They must call
    # the app-owned OS lock/state implementations rather than recreate them.
    script_lock = ast.parse(
        (ROOT / "scripts" / "autonomous_engineering_file_lock.py").read_text(encoding="utf-8")
    )
    script_paths = ast.parse(
        (ROOT / "scripts" / "autonomous_engineering_state_paths.py").read_text(encoding="utf-8")
    )
    script_state_lock = ast.parse(
        (ROOT / "scripts" / "autonomous_engineering_state_lock.py").read_text(encoding="utf-8")
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app.modules.autonomous_engineering.infrastructure.locking"
        and any(alias.name == "exclusive_file_lock" for alias in node.names)
        for node in ast.walk(script_lock)
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module == "app.modules.autonomous_engineering.infrastructure.state"
        and any(alias.name == "execution_state_directory" for alias in node.names)
        for node in ast.walk(script_paths)
    )
    assert any(
        isinstance(node, ast.Call) and _call_name(node.func).endswith("exclusive_file_lock")
        for node in ast.walk(script_state_lock)
    )


def test_dispatch_and_run_application_services_own_their_orchestration():
    trees = _backend_trees()
    expected = {
        "dispatch_with_admission": "app.modules.autonomous_engineering.application.control",
        "dispatch_locked": "app.modules.autonomous_engineering.application.control",
        "clear_queue": "app.modules.autonomous_engineering.application.control",
        "cancel_locked": "app.modules.autonomous_engineering.application.control",
        "set_pause": "app.modules.autonomous_engineering.application.control",
        "workflow_runs": "app.modules.autonomous_engineering.application.run_history",
        "verified_workflow_run": "app.modules.autonomous_engineering.application.run_history",
        "cached_run_diagnostics": "app.modules.autonomous_engineering.application.run_history",
        "run_logs": "app.modules.autonomous_engineering.application.run_operations",
        "delete_run": "app.modules.autonomous_engineering.application.run_operations",
        "cleanup_shared_state": "app.modules.autonomous_engineering.application.cleanup",
        "ensure_no_active_workflow": "app.modules.autonomous_engineering.application.cleanup",
        "stage_native_state_migration": "app.modules.autonomous_engineering.api.migration_service",
        "ollama_status": "app.modules.autonomous_engineering.application.ollama_status",
        "collect_storage_pending_status": "app.host.adapters.autonomous_engineering.status_adapters",
        "collect_codex_status": "app.host.adapters.autonomous_engineering.status_adapters",
        "collect_runner_status": "app.host.adapters.autonomous_engineering.status_adapters",
        "collect_github_snapshot": "app.host.adapters.autonomous_engineering.status_adapters",
        "resolve_repository": "app.modules.autonomous_engineering.application.runtime",
        "execute_command": "app.modules.autonomous_engineering.application.runtime",
        "is_windows": "app.modules.autonomous_engineering.application.runtime",
        "is_codex_context_variant": "app.modules.autonomous_engineering.application.runtime",
        "agent_runtime_directory": "app.modules.autonomous_engineering.application.runtime",
        "authenticated_github": "app.modules.autonomous_engineering.application.runtime",
        "build_autonomous_engineering_router": "app.modules.autonomous_engineering.api.routes",
        "broker_owns_cleanup": "app.modules.autonomous_engineering.application.cleanup",
    }
    definitions = {}
    for module, (_path, tree) in trees.items():
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            # The Host file is an HTTP-error-mapping compatibility adapter;
            # the portable module remains the sole implementation owner.
            if module in {"app.autonomous_engineering_run_history", "app.host.adapters.autonomous_engineering.run_history"} and node.name in {
                "workflow_runs", "verified_workflow_run"
            }:
                continue
            if (
                module == "app.host.adapters.autonomous_engineering.routes"
                and node.name == "build_autonomous_engineering_router"
            ):
                continue
            definitions.setdefault(node.name, []).append(module)

    for function, expected_module in expected.items():
        assert definitions.get(function) == [expected_module], (
            f"{function} must have one implementation in {expected_module}; "
            f"found {definitions.get(function)!r}"
        )

    facade = ast.parse((ROOT / "app" / "modules" / "autonomous_engineering" / "api" / "host_adapter.py").read_text(encoding="utf-8"))
    facade_functions = {
        node.name: node for node in facade.body if isinstance(node, ast.FunctionDef)
    }
    compatibility_wrappers = (
        "_dispatch_with_admission",
        "_dispatch_autonomous_engineering_locked",
        "_set_autonomous_engineering_pause",
        "_cancel_autonomous_engineering_locked",
        "_workflow_runs",
        "_verified_workflow_run",
        "_cached_run_diagnostics",
        "_read_run_diagnostics",
        "_workflow_failure_summary",
        "_sanitize_workflow_log",
        "_cleanup_shared_state",
        "_cleanup_autonomous_engineering_temporary_data_locked",
        "_ensure_no_active_workflow",
        "_ollama_status",
        "_storage_and_pending_work_status",
        "_codex_status",
        "_runner_status",
        "_github_snapshot",
        "_broker_owns_cleanup",
        "_is_windows",
        "_is_codex_context_variant",
        "_repository",
        "_run",
        "_agent_runtime_directory",
        "_authenticated_gh",
    )
    for name in compatibility_wrappers:
        function = facade_functions[name]
        if name == "_verified_workflow_run":
            # This adapter additionally translates the module's typed domain
            # error into the Host HTTP contract while preserving one service call.
            assert len(function.body) == 1 and isinstance(function.body[0], ast.Try)
            calls = [
                node for node in ast.walk(function)
                if isinstance(node, ast.Call)
                and _call_name(node.func) == "_run_history.verified_workflow_run"
            ]
            assert len(calls) == 1
            continue
        assert len(function.body) == 1 and isinstance(function.body[0], ast.Return), (
            f"Facade function {name} must remain a one-call compatibility adapter"
        )


def test_every_backend_module_imports_in_forward_and_reverse_orders():
    app_dir = ROOT / "app"
    module_dir = ROOT / "app" / "modules" / "autonomous_engineering"
    modules = [
        "app." + path.stem
        for path in (ROOT / "app").glob("autonomous_engineering*.py")
    ] + [
        "app.modules.autonomous_engineering."
        + ".".join(path.relative_to(module_dir).with_suffix("").parts)
        for path in module_dir.rglob("*.py")
        if path.name != "__init__.py" and "tests" not in path.relative_to(module_dir).parts
    ] + [
        "app.host.adapters.autonomous_engineering." + path.stem
        for path in sorted((app_dir / "host" / "adapters" / "autonomous_engineering").glob("*.py"))
        if path.name != "__init__.py"
    ]
    assert modules, "No Autonomous Engineering backend modules were discovered"
    script = (
        "import importlib, sys\n"
        "names = sys.argv[1].split(',')\n"
        "for name in names:\n"
        "    importlib.import_module(name)\n"
    )
    for ordered_modules in (modules, list(reversed(modules))):
        completed = subprocess.run(
            [sys.executable, "-c", script, ",".join(ordered_modules)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert completed.returncode == 0, (
            "Fresh-process backend import order failed: "
            + completed.stderr[-6000:]
        )



def test_progress_service_owns_and_reuses_attempt_scoped_jobs_cache():
    import json
    from types import SimpleNamespace

    from app import autonomous_engineering_progress_service as service

    calls = []
    cache = {}

    def run_command(command, *, timeout):
        calls.append((command, timeout))
        payload = {
            "jobs": [{
                "name": "codex",
                "status": "in_progress",
                "steps": [
                    {"name": "Checkout", "status": "completed"},
                    {"name": "Install dependencies", "status": "in_progress"},
                ],
            }]
        }
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload))

    def enrich(attempt, percent):
        return service.enrich_progress_from_github(
            {"run_id": "12345", "run_attempt": attempt, "percent": percent},
            repository=lambda: "owner/repository",
            which=lambda name: "gh" if name == "gh" else None,
            run_command=run_command,
            cache=cache,
        )

    first = enrich(1, 15)
    second = enrich(1, 45)
    third = enrich(2, 5)

    assert first["activity"] == "Install dependencies"
    assert second["activity"] == "Install dependencies"
    assert second["percent"] == 45
    assert third["percent"] == 5
    assert len(calls) == 2
    assert "/attempts/1/jobs?" in calls[0][0][-1]
    assert "/attempts/2/jobs?" in calls[1][0][-1]


def test_progress_service_rejects_invalid_run_identity_without_provider_call():
    from app import autonomous_engineering_progress_service as service

    called = []
    result = service.enrich_progress_from_github(
        {"run_id": "../123", "run_attempt": 1, "percent": 10},
        repository=lambda: "owner/repository",
        which=lambda _name: "gh",
        run_command=lambda *args, **kwargs: called.append((args, kwargs)),
        cache={},
    )

    assert result == {"run_id": "../123", "run_attempt": 1, "percent": 10}
    assert called == []


def test_cleanup_service_delegates_to_native_state_owner_only_when_enabled(monkeypatch):
    from app import autonomous_engineering_cleanup as cleanup
    from app import autonomous_engineering_native_recovery as recovery

    calls = []
    expected = {"cleaned": True, "files_removed": 2}

    def native_cleanup(directory, *, verify_remote, ensure_remote_idle):
        calls.append(("native", directory))
        assert verify_remote("123") == {"id": 123}
        ensure_remote_idle()
        return expected

    monkeypatch.setattr(recovery, "cleanup_native_progress", native_cleanup)
    native_result = cleanup.cleanup_shared_state(
        native_state_enabled=lambda: True,
        state_directory=lambda: "owned-state",
        verify_remote_run=lambda run_id: {"id": int(run_id)},
        ensure_remote_idle=lambda: calls.append(("idle", True)),
        cleanup_shared_progress_data=lambda: pytest.fail("legacy cleanup must not run"),
    )
    assert native_result == expected
    assert calls == [("native", "owned-state"), ("idle", True)]

    legacy = {"cleaned": True, "files_removed": 1}
    legacy_result = cleanup.cleanup_shared_state(
        native_state_enabled=lambda: False,
        state_directory=lambda: pytest.fail("state directory not needed in legacy mode"),
        verify_remote_run=lambda _run_id: pytest.fail("remote run not needed in legacy mode"),
        ensure_remote_idle=lambda: pytest.fail("remote idle not needed in legacy mode"),
        cleanup_shared_progress_data=lambda: legacy,
    )
    assert legacy_result == legacy


def test_cleanup_service_refuses_to_clean_while_remote_workflow_is_active():
    from fastapi import HTTPException
    from app import autonomous_engineering_cleanup as cleanup

    with pytest.raises(HTTPException) as error:
        cleanup.ensure_no_active_workflow(
            workflow_runs=lambda _gh: [{"status": "in_progress"}],
            authenticated_gh=lambda: "gh",
            active_run_states={"queued", "in_progress"},
        )
    assert error.value.status_code == 409


def test_cleanup_service_allows_cleanup_after_remote_workflow_is_idle():
    from app import autonomous_engineering_cleanup as cleanup

    calls = []
    result = cleanup.ensure_no_active_workflow(
        workflow_runs=lambda gh: calls.append(("runs", gh)) or [],
        authenticated_gh=lambda: "gh",
        active_run_states={"queued", "in_progress"},
    )
    assert result is None
    assert calls == [("runs", "gh")]


def test_migration_service_requires_native_state_opt_in_before_remote_access():
    from fastapi import HTTPException
    from app import autonomous_engineering_migration_service as migration

    with pytest.raises(HTTPException) as error:
        migration.stage_native_state_migration(
            native_state_enabled=lambda: False,
            authenticated_gh=lambda: pytest.fail("GitHub must not be accessed"),
            run_command=lambda *args, **kwargs: pytest.fail("GitHub must not be called"),
            repository=lambda: "owner/repository",
            is_windows=lambda: False,
            machine_state_directory=lambda: "state",
            github_api_json=lambda *args, **kwargs: pytest.fail("GitHub API must not be called"),
            require_all_remote_runs_idle=lambda *args, **kwargs: pytest.fail("remote idle check must not run"),
        )
    assert error.value.status_code == 409


def test_migration_service_requires_pause_and_remote_idle_before_staging(monkeypatch):
    import json
    from types import SimpleNamespace
    from fastapi import HTTPException

    from app import autonomous_engineering_migration_service as migration
    from app import autonomous_engineering_native_config as native_config
    from app import autonomous_engineering_native_migration as native_migration

    calls = []
    monkeypatch.setattr(
        native_config,
        "discover_migration_paths",
        lambda **kwargs: (calls.append(("paths", kwargs)) or ("legacy", "native")),
    )

    def stage(source, target, *, require_idle):
        calls.append(("stage", source, target))
        require_idle()
        return {"staged": True, "activated": False}

    monkeypatch.setattr(native_migration, "stage_native_migration", stage)

    def run_command(command, *, timeout):
        calls.append(("pause", command, timeout))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"value": "true"}),
        )

    result = migration.stage_native_state_migration(
        native_state_enabled=lambda: True,
        authenticated_gh=lambda: "gh",
        run_command=run_command,
        repository=lambda: "owner/repository",
        is_windows=lambda: False,
        machine_state_directory=lambda: "machine-state",
        github_api_json=lambda gh, path: {"runs": []},
        require_all_remote_runs_idle=lambda gh, **kwargs: calls.append(("idle", gh, kwargs)),
    )
    assert result == {"staged": True, "activated": False}
    assert [entry[0] for entry in calls] == ["paths", "stage", "pause", "idle"]
    assert calls[2][1] == [
        "gh", "variable", "get", "AUTONOMOUS_ENGINEERING_PAUSED",
        "--repo", "owner/repository", "--json", "value",
    ]


def test_migration_service_fails_closed_when_pause_is_not_confirmed(monkeypatch):
    import json
    from types import SimpleNamespace
    from fastapi import HTTPException

    from app import autonomous_engineering_migration_service as migration
    from app import autonomous_engineering_native_config as native_config
    from app import autonomous_engineering_native_migration as native_migration

    monkeypatch.setattr(native_config, "discover_migration_paths", lambda **kwargs: ("legacy", "native"))
    def stage(_source, _target, *, require_idle):
        # The native staging implementation calls this gate before inventory
        # and again immediately before publishing the staged directory.
        require_idle()
        pytest.fail("migration data copy must not start after failed pause verification")

    monkeypatch.setattr(native_migration, "stage_native_migration", stage)
    with pytest.raises(HTTPException) as error:
        migration.stage_native_state_migration(
            native_state_enabled=lambda: True,
            authenticated_gh=lambda: "gh",
            run_command=lambda *args, **kwargs: SimpleNamespace(
                returncode=0, stdout=json.dumps({"value": "false"})
            ),
            repository=lambda: "owner/repository",
            is_windows=lambda: False,
            machine_state_directory=lambda: "machine-state",
            github_api_json=lambda *args, **kwargs: pytest.fail("remote idle check must not run"),
            require_all_remote_runs_idle=lambda *args, **kwargs: pytest.fail("remote idle check must not run"),
        )
    assert error.value.status_code == 409


def test_no_runtime_singleton_is_constructed_by_multiple_backend_modules():
    trees = _backend_trees()
    constructors = {
        "Lock",
        "RLock",
        "BoundedSemaphore",
        "Semaphore",
        "ThreadPoolExecutor",
        "ProcessPoolExecutor",
        "local",
    }
    owners = {}
    for module, (_path, tree) in trees.items():
        for symbol, value in _top_level_bindings(tree):
            is_lock_or_executor = any(
                _has_call(value, constructor) for constructor in constructors
            )
            is_named_cache = (
                (symbol.endswith("_CACHE") or symbol.endswith("_JOBS"))
                and isinstance(value, ast.Dict)
            )
            if is_lock_or_executor or is_named_cache:
                owners.setdefault(symbol, []).append(module)

    duplicates = {
        symbol: modules
        for symbol, modules in owners.items()
        if len(modules) != 1
    }
    assert not duplicates, (
        "Every mutable Autonomous Engineering cache/lock/executor must have "
        f"one module owner: {duplicates!r}"
    )



def test_runtime_repository_and_context_contracts_fail_back_to_safe_defaults(monkeypatch):
    from app import autonomous_engineering_runtime as runtime
    from app.autonomous_engineering_contracts import CODEX_CONTEXT_VARIANT_PATTERN

    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_REPOSITORY", "owner/project")
    assert runtime.resolve_repository("default/repository") == "owner/project"
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_REPOSITORY", "../outside")
    assert runtime.resolve_repository("default/repository") == "default/repository"
    assert runtime.is_codex_context_variant(
        "model:latest-codex-ctx32768", pattern=CODEX_CONTEXT_VARIANT_PATTERN
    )


def test_runtime_command_runner_normalizes_timeout_and_os_errors():
    import subprocess
    from app import autonomous_engineering_runtime as runtime

    command = ["tool", "--version"]
    assert runtime.execute_command(
        command,
        run_process=lambda *args, **kwargs: (_ for _ in ()).throw(
            subprocess.TimeoutExpired(command, 1)
        ),
    ) is None
    assert runtime.execute_command(
        command,
        run_process=lambda *args, **kwargs: (_ for _ in ()).throw(OSError("missing")),
    ) is None
    with pytest.raises(OSError):
        runtime.execute_command(
            command,
            raise_os_error=True,
            run_process=lambda *args, **kwargs: (_ for _ in ()).throw(OSError("missing")),
        )


def test_runtime_github_authentication_fails_closed_and_returns_verified_cli():
    from fastapi import HTTPException
    from types import SimpleNamespace
    from app import autonomous_engineering_runtime as runtime

    with pytest.raises(HTTPException) as missing:
        runtime.authenticated_github(
            which=lambda _name: None,
            run_command=lambda *args, **kwargs: pytest.fail("must not run without gh"),
        )
    assert missing.value.status_code == 503

    with pytest.raises(HTTPException) as unauthenticated:
        runtime.authenticated_github(
            which=lambda _name: "gh",
            run_command=lambda *args, **kwargs: SimpleNamespace(returncode=1),
        )
    assert unauthenticated.value.status_code == 503

    assert runtime.authenticated_github(
        which=lambda _name: "gh",
        run_command=lambda *args, **kwargs: SimpleNamespace(returncode=0),
    ) == "gh"



def test_facade_composes_and_exports_the_complete_route_table_without_reverse_imports():
    from fastapi.routing import APIRoute
    from app import autonomous_engineering_routes as route_module

    host_bootstrap_path = ROOT / "app" / "host" / "adapters" / "autonomous_engineering" / "router.py"
    facade_path = ROOT / "app" / "modules" / "autonomous_engineering" / "api" / "host_adapter.py"
    routes_path = ROOT / "app" / "modules" / "autonomous_engineering" / "api" / "routes.py"
    host_bootstrap = host_bootstrap_path.read_text(encoding="utf-8")
    facade = facade_path.read_text(encoding="utf-8")
    routes_source = routes_path.read_text(encoding="utf-8")
    facade_tree = ast.parse(facade, filename=str(facade_path))
    routes_tree = ast.parse(routes_source, filename=str(routes_path))

    assert "_implementation.configure_host_composition(" in host_bootstrap
    assert "_implementation._setup_broker" not in host_bootstrap
    assert "_implementation._broker_setup_error" not in host_bootstrap
    assert "_implementation.configure_status_ports(" not in host_bootstrap
    assert "status_ports={" in host_bootstrap
    assert "def configure_host_composition(" in facade
    assert "sys.modules[__name__] = _implementation" in host_bootstrap
    facade_calls = [
        node for node in ast.walk(facade_tree) if isinstance(node, ast.Call)
    ]
    assert any(
        _call_name(node.func) == "_routes.build_autonomous_engineering_router"
        for node in facade_calls
    )
    assert any(
        isinstance(node.func, ast.Attribute)
        and node.func.attr == "update"
        and isinstance(node.func.value, ast.Call)
        and isinstance(node.func.value.func, ast.Name)
        and node.func.value.func.id == "globals"
        for node in facade_calls
    )
    assert not any(line.startswith("@router.") for line in facade.splitlines())

    router, exports = route_module.build_autonomous_engineering_router(
        resolve_dependency=lambda _name: None,
        route_class=APIRoute,
        loopback_dependency=lambda: None,
    )
    expected_routes = {
        "autonomous_engineering_status",
        "autonomous_engineering_setup_broker",
        "stage_autonomous_engineering_migration",
        "autonomous_engineering_pull_model",
        "autonomous_engineering_model_pull_status",
        "autonomous_engineering_progress",
        "save_autonomous_engineering_settings",
        "dispatch_autonomous_engineering",
        "clear_autonomous_engineering_queue",
        "pause_autonomous_engineering",
        "resume_autonomous_engineering",
        "cancel_autonomous_engineering",
        "autonomous_engineering_runs",
        "autonomous_engineering_run_logs",
        "delete_autonomous_engineering_run",
        "delete_all_autonomous_engineering_runs",
        "get_autonomous_engineering_cleanup_status",
        "execute_autonomous_engineering_task",
        "cleanup_autonomous_engineering_temporary_data",
    }
    expected_paths = {
        "/api/autonomous-engineering/status",
        "/api/autonomous-engineering/broker/setup",
        "/api/autonomous-engineering/state/migration/stage",
        "/api/autonomous-engineering/models/pull",
        "/api/autonomous-engineering/models/pull/{job_id}",
        "/api/autonomous-engineering/progress",
        "/api/autonomous-engineering/settings",
        "/api/autonomous-engineering/dispatch",
        "/api/autonomous-engineering/tasks/clear",
        "/api/autonomous-engineering/pause",
        "/api/autonomous-engineering/resume",
        "/api/autonomous-engineering/cancel",
        "/api/autonomous-engineering/runs",
        "/api/autonomous-engineering/runs/cleanup/{task_id}",
        "/api/autonomous-engineering/v1/tasks/execute",
        "/api/autonomous-engineering/runs/{run_id}/logs",
        "/api/autonomous-engineering/runs/{run_id}",
        "/api/autonomous-engineering/cleanup",
    }
    assert set(exports) == expected_routes
    assert all(callable(handler) for handler in exports.values())
    assert {route.path for route in router.routes if isinstance(route, APIRoute)} == expected_paths

    for node in ast.walk(routes_tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            assert node.module != "app.autonomous_engineering"
            assert not node.module.endswith(".autonomous_engineering")



def test_host_composition_uses_only_the_public_module_integration_boundary(monkeypatch):
    from app.modules.autonomous_engineering.api import host_adapter

    calls = []
    expected_router = object()

    class BrokerSetupError(RuntimeError):
        pass

    setup_broker = lambda: {"ready": True}
    status_ports = {"codex_status": lambda: {"available": True}}
    monkeypatch.setattr(host_adapter, "_setup_broker", None)
    monkeypatch.setattr(host_adapter, "_broker_setup_error", None)
    monkeypatch.setattr(
        host_adapter,
        "configure_status_ports",
        lambda **ports: calls.append(("status_ports", ports)),
    )
    monkeypatch.setattr(host_adapter, "configure_router", lambda: expected_router)

    result = host_adapter.configure_host_composition(
        setup_broker=setup_broker,
        broker_setup_error=BrokerSetupError,
        status_ports=status_ports,
    )

    assert result is expected_router
    assert host_adapter._setup_broker is setup_broker
    assert host_adapter._broker_setup_error is BrokerSetupError
    assert calls == [("status_ports", status_ports)]

    with pytest.raises(TypeError, match="setup_broker must be callable"):
        host_adapter.configure_host_composition(
            setup_broker=None,
            broker_setup_error=BrokerSetupError,
            status_ports=status_ports,
        )
    with pytest.raises(TypeError, match="broker_setup_error must be an exception type"):
        host_adapter.configure_host_composition(
            setup_broker=setup_broker,
            broker_setup_error=object,
            status_ports=status_ports,
        )
    with pytest.raises(TypeError, match="status_ports must be a mapping"):
        host_adapter.configure_host_composition(
            setup_broker=setup_broker,
            broker_setup_error=BrokerSetupError,
            status_ports=None,
        )

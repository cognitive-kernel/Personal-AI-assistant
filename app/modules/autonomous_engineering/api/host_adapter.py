"""Host adapters for local and GitHub-hosted Autonomous Engineering execution."""
from __future__ import annotations

import json
import logging
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request  # compatibility alias used by existing diagnostics tests
import uuid
from typing import Any

import psutil
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from ..contracts import (
    CancelRequest,
    ClearEngineeringQueueRequest,
    CloudTaskRequest,
    CODEX_CONTEXT_VARIANT_PATTERN as _CODEX_CONTEXT_VARIANT_PATTERN,
    CORRELATION_ID_PATTERN as _CORRELATION_ID_PATTERN,
    EngineeringSettings,
    HTTP_ERROR_CODES as _HTTP_ERROR_CODES,
    ManualTaskRequest,
    MODEL_PATTERN as _MODEL_PATTERN,
    ModelPullRequest,
    RETRYABLE_HTTP_STATUSES as _RETRYABLE_HTTP_STATUSES,
)

from ..application.progress import (
    cleanup_shared_progress_data,
    get_progress,
    pending_work_status,
    read_run_diagnostics,
    storage_accessible,
)
from ..infrastructure.state import durable_state_lock, execution_state_directory, machine_configured_state_directory
from ..infrastructure import task_runtime_client as _task_runtime_client
from ..infrastructure.dispatch_lock import DispatchAdmissionError, dispatch_admission_lock
from ..infrastructure.state_broker import StateBrokerConflict, StateBrokerError
from ..infrastructure.checkpoint_lock import checkpoint_store_lock
from ..infrastructure.execution_lock import repository_execution_lock
from ..application.model_pull import get_model_pull, start_model_pull
from ..infrastructure import native_config as _native_config
from . import migration_service as _migration_service
from ..application import status_adapters as _ollama_adapter
from ..application import status_adapters as _status_adapters
from ..application import runtime as _runtime
from . import routes as _routes

from ..application import progress_service as _progress_service

# Compatibility alias for existing integrations/tests; the service owns the cache.
_RUN_PROGRESS_CACHE = _progress_service._RUN_PROGRESS_CACHE

from ..application import status_service as _status_service

# Compatibility aliases; the executor and thread-local have one owner.
_STATUS_PROBE_CONTEXT = _status_service._STATUS_PROBE_CONTEXT
_STATUS_PROBE_TIMEOUT_SECONDS = _status_service._STATUS_PROBE_TIMEOUT_SECONDS
_GITHUB_STATUS_PROBE_TIMEOUT_SECONDS = _status_service._GITHUB_STATUS_PROBE_TIMEOUT_SECONDS
_STATUS_EXECUTOR_MAX_WORKERS = _status_service._STATUS_EXECUTOR_MAX_WORKERS
_STATUS_EXECUTOR = _status_service._STATUS_EXECUTOR
_STATUS_EXECUTOR_SLOTS = _status_service._STATUS_EXECUTOR_SLOTS
_STATUS_LOGGER = logging.getLogger(__name__)


def configure_status_ports(**ports: Any) -> None:
    """Configure optional Host-owned status providers through public ports."""
    _status_adapters.configure_host_status_ports(**ports)

# Fast local contention guard; the protected State Broker owns the
# cross-process, restart-durable dispatch reservation and grace window.
from ..application import cleanup as _cleanup
from ..application import control as _control

_DISPATCH_REQUEST_LOCK = _control.CONTROL_LOCK



from ..domain.errors import (
    AutonomousEngineeringAPIRoute,
    _structured_error_response,
)
from .security import require_loopback_client
from ..adapters import github as _github_adapter
from ..application import run_log_safety as _run_log_safety
from ..application import run_history as _run_history
from ..domain import settings as _settings_backend
from ..application import readiness as _readiness_backend
from ..application import run_operations as _run_operations
from ..application import pr_preflight as _pr_preflight
from ..application import progress_projection as _progress_projection

# Backward-compatible cache seam used by existing tests and integrations.
_RUN_DIAGNOSTICS_CACHE = _run_history._DIAGNOSTICS_CACHE


def _broker_owns_cleanup() -> bool:
    return _cleanup.broker_owns_cleanup(
        native_state_enabled=_native_config.native_state_enabled,
        is_windows=_is_windows,
    )

def _is_windows() -> bool:
    return _runtime.is_windows()

def _storage_and_pending_work_status() -> dict[str, Any]:
    return _status_adapters.call_host_status_port(
        "storage_pending_status",
        storage_accessible=storage_accessible,
        pending_work_status=pending_work_status,
    )


_DEFAULT_REPOSITORY = "cognitive-kernel/Personal-AI-assistant"
_WORKFLOW = "autonomous-codex-engineering.yml"
_CLOUD_WORKFLOW = "autonomous-engineering-cloud.yml"
_DEFAULT_INTERVAL_HOURS = 24
_ALLOWED_INTERVAL_HOURS = {1, 2, 4, 6, 12, 24}
def _is_codex_context_variant(model: str) -> bool:
    return _runtime.is_codex_context_variant(
        model, pattern=_CODEX_CONTEXT_VARIANT_PATTERN
    )

def _repository() -> str:
    return _runtime.resolve_repository(_DEFAULT_REPOSITORY)

def _run(
    command: list[str], timeout: int = 8, *, raise_os_error: bool = False,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str] | None:
    return _runtime.execute_command(
        command, timeout, raise_os_error=raise_os_error,
        input_text=input_text, run_process=subprocess.run,
    )


def _cloud_settings_run(
    command: list[str],
    timeout: int = 8,
    *,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str] | None:
    """Run GitHub CLI with an app installation token when configured, without user login state."""
    token = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", "").strip()
    token_file = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", "").strip()
    if token_file:
        try:
            token = Path(token_file).read_text(encoding="utf-8").strip()
        except OSError:
            return None
    if not token:
        return _run(command, timeout=timeout, input_text=input_text)
    environment = os.environ.copy()
    environment["GH_TOKEN"] = token
    try:
        return subprocess.run(
            command,
            timeout=timeout,
            capture_output=True,
            text=True,
            input=input_text,
            env=environment,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None

# Service implementations live in a separate module; wrappers preserve the public API and test seams.
from ..application import ollama_status as _services


_NoRedirectHandler = _services.NoRedirectHandler


def _ollama_status(model: str) -> dict[str, Any]:
    return _ollama_adapter.collect_ollama_status(
        model,
        is_codex_context_variant=_is_codex_context_variant,
        allow_live_tool_probe=getattr(_STATUS_PROBE_CONTEXT, "allow_live_tool_probe", True),
    )

def _codex_status() -> dict[str, Any]:
    return _status_adapters.call_host_status_port("codex_status", which=shutil.which, run_command=_run)


def _runner_status() -> dict[str, Any]:
    return _status_adapters.call_host_status_port(
        "runner_status",
        native_state_enabled=_native_config.native_state_enabled,
        execution_state_directory=execution_state_directory,
        process_iter=psutil.process_iter,
    )


def _github_snapshot() -> dict[str, Any]:
    return _status_adapters.call_host_status_port(
        "github_snapshot",
        run_command=_run,
        which=shutil.which,
        repository=_repository(),
        workflow=_WORKFLOW,
        default_interval_hours=_DEFAULT_INTERVAL_HOURS,
        allowed_interval_hours=_ALLOWED_INTERVAL_HOURS,
        model_pattern=_MODEL_PATTERN,
    )


def _submit_status_probe(function):
    return _status_service.submit_status_probe(function, _STATUS_EXECUTOR=_STATUS_EXECUTOR, _STATUS_EXECUTOR_SLOTS=_STATUS_EXECUTOR_SLOTS)


def _resolve_status_probe(future, name, fallback, timed_out, errors, unavailable):
    return _status_service.resolve_status_probe(future, name, fallback, timed_out, errors, unavailable)


def _status_ollama_fallback(model: str) -> dict[str, Any]:
    return _status_service.status_ollama_fallback(model, _is_codex_context_variant=_is_codex_context_variant)


def collect_status() -> dict[str, Any]:
    return _status_service.collect_status(
        _STATUS_PROBE_TIMEOUT_SECONDS=_STATUS_PROBE_TIMEOUT_SECONDS, _GITHUB_STATUS_PROBE_TIMEOUT_SECONDS=_GITHUB_STATUS_PROBE_TIMEOUT_SECONDS, _submit_status_probe=_submit_status_probe, _resolve_status_probe=_resolve_status_probe, _github_snapshot=_github_snapshot, _codex_status=_codex_status, _runner_status=_runner_status, _storage_and_pending_work_status=_storage_and_pending_work_status, _DEFAULT_INTERVAL_HOURS=_DEFAULT_INTERVAL_HOURS, _STATUS_PROBE_CONTEXT=_STATUS_PROBE_CONTEXT, _ollama_status=_ollama_status, _status_ollama_fallback=_status_ollama_fallback, _repository=_repository, _WORKFLOW=_WORKFLOW, _is_codex_context_variant=_is_codex_context_variant, which=shutil.which, platform_name=platform.platform()
    )

def _enrich_progress_from_github(current: dict[str, Any] | None) -> dict[str, Any] | None:
    # Preserve the old monkeypatch seam while keeping cache ownership outside
    # the FastAPI facade.
    return _progress_service.enrich_progress_from_github(
        current,
        repository=_repository,
        which=shutil.which,
        run_command=_run,
        cache=_RUN_PROGRESS_CACHE,
    )

def _save_repository_variables(gh: str, updates: tuple[tuple[str, str], ...]) -> None:
    return _services.save_repository_variables(
        gh, updates, run_command=_run, repository=_repository()
    )


def _has_open_autonomous_pr(gh: str) -> bool:
    return _pr_preflight.has_open_autonomous_pr(
        gh, repository=_repository(), run_command=_run
    )

def _dispatch_with_admission(payload: ManualTaskRequest | None, *, correlation_id: str, resume_once: bool = False) -> dict[str, Any]:
    return _control.dispatch_with_admission(
        payload, correlation_id=correlation_id, resume_once=resume_once,
        _DISPATCH_REQUEST_LOCK=_DISPATCH_REQUEST_LOCK, dispatch_admission_lock=dispatch_admission_lock, _dispatch_autonomous_engineering_locked=_dispatch_autonomous_engineering_locked
    )

def _set_autonomous_engineering_pause(gh: str, paused: bool) -> bool:
    return _control.set_pause(gh, paused, _run=_run, _repository=_repository)


def _dispatch_cloud_task(payload: CloudTaskRequest) -> dict[str, Any]:
    """Dispatch a multilingual task using an app token or the existing GitHub CLI."""
    task = payload.task.strip()
    if not task or len(task) > 20000 or "\x00" in task:
        raise HTTPException(status_code=422, detail="متن وظیفهٔ ابری باید بین ۱ تا ۲۰۰۰۰ نویسهٔ معتبر باشد.")

    model = payload.model.strip()
    if model and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,119}", model):
        raise HTTPException(status_code=422, detail="شناسهٔ مدل ابری معتبر نیست.")
    inputs = {"task": task}
    if model:
        inputs["model"] = model

    repository = _repository()
    dispatch_token_file = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE", "").strip()
    if dispatch_token_file:
        try:
            dispatch_token = Path(dispatch_token_file).read_text(encoding="utf-8").strip()
        except OSError as exc:
            raise HTTPException(
                status_code=503,
                detail="فایل توکن GitHub برای اجرای ابری قابل خواندن نیست.",
            ) from exc
        if not dispatch_token:
            raise HTTPException(
                status_code=503,
                detail="فایل توکن GitHub برای اجرای ابری خالی است.",
            )
    else:
        dispatch_token = os.getenv("AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN", "").strip()
    if dispatch_token:
        endpoint = (
            f"https://api.github.com/repos/{repository}/actions/workflows/"
            f"{_CLOUD_WORKFLOW}/dispatches"
        )
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(
                {"ref": "main", "inputs": inputs},
                ensure_ascii=False,
            ).encode("utf-8"),
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {dispatch_token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "Content-Type": "application/json",
                "User-Agent": "Personal-AI-Assistant-Autonomous-Engineering",
            },
            method="POST",
        )
        try:
            opener = urllib.request.build_opener(_NoRedirectHandler())
            with opener.open(request, timeout=30) as response:
                if response.status not in {200, 201, 204}:
                    raise HTTPException(
                        status_code=502,
                        detail="GitHub درخواست اجرای ابری را نپذیرفت.",
                    )
        except urllib.error.HTTPError as exc:
            detail = _sanitize_workflow_log(exc.read(1200).decode("utf-8", "replace"))
            raise HTTPException(
                status_code=502,
                detail="ارسال وظیفه به Workflow ابری GitHub ناموفق بود. " + detail,
            ) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise HTTPException(
                status_code=502,
                detail="ارتباط با GitHub برای شروع اجرای ابری برقرار نشد.",
            ) from exc
        dispatch_method = "github-app-token"
    else:
        gh = _authenticated_gh()
        command = [
            gh, "workflow", "run", _CLOUD_WORKFLOW,
            "--repo", repository,
            "--ref", "main",
            "--json",
        ]
        result = _run(
            command, timeout=30,
            input_text=json.dumps(inputs, ensure_ascii=False),
        )
        if not result or result.returncode != 0:
            detail = "ارسال وظیفه به Workflow ابری GitHub ناموفق بود؛ احراز هویت و دسترسی Actions را بررسی کنید."
            if result and result.stderr:
                detail += " " + _sanitize_workflow_log(result.stderr[:1200])
            raise HTTPException(status_code=502, detail=detail)
        dispatch_method = "github-cli"

    return {
        "accepted": True,
        "workflow": _CLOUD_WORKFLOW,
        "execution": "github-hosted",
        "dispatch_method": dispatch_method,
        "message": "وظیفه به Runner ابری GitHub ارسال شد؛ برای مشاهدهٔ اجرا و Pull Request به Actions → Autonomous Engineering Cloud مراجعه کنید.",
    }


def _dispatch_autonomous_engineering_locked(
    payload: ManualTaskRequest | None = None, *,
    correlation_id: str | None = None, resume_once: bool = False,
) -> dict[str, Any]:
    return _control.dispatch_locked(
        payload, correlation_id=correlation_id, resume_once=resume_once,
        collect_status=collect_status, pending_work_status=pending_work_status, _authenticated_gh=_authenticated_gh, _set_autonomous_engineering_pause=_set_autonomous_engineering_pause, _repository=_repository, _WORKFLOW=_WORKFLOW, _run=_run, _has_open_autonomous_pr=_has_open_autonomous_pr, _sanitize_workflow_log=_sanitize_workflow_log, which=shutil.which
    )

def _cancel_autonomous_engineering_locked(payload: CancelRequest) -> dict[str, Any]:
    return _control.cancel_locked(payload, _authenticated_gh=_authenticated_gh, _verified_workflow_run=_verified_workflow_run, _run=_run, _repository=_repository)

# Operational administration -------------------------------------------------
_ACTIVE_RUN_STATES = _control.ACTIVE_RUN_STATES
_MAX_DASHBOARD_LOG_CHARS = 120_000
_MAX_RUN_DIAGNOSTIC_BYTES = 240_000
_MAX_RUN_DIAGNOSTIC_ENTRIES = 8
_RUNTIME_CLEANUP_FILES = _cleanup.RUNTIME_CLEANUP_FILES


def _agent_runtime_directory():
    return _runtime.agent_runtime_directory(__file__)

def _authenticated_gh() -> str:
    return _runtime.authenticated_github(
        which=shutil.which,
        run_command=_run,
    )

def _github_api_json(gh: str, path: str, *, timeout: int = 15) -> dict[str, Any]:
    return _github_adapter.github_api_json(
        gh, path, timeout=timeout, run_command=_run, repository=_repository()
    )


def _cached_run_diagnostics(run_id: int) -> dict[str, Any] | None:
    # Preserve the legacy monkeypatch seam while keeping cache ownership in
    # the run-history module.
    return _run_history.cached_run_diagnostics(
        run_id, read_diagnostics=_read_run_diagnostics, cache=_RUN_DIAGNOSTICS_CACHE
    )


def _workflow_runs(gh: str) -> list[dict[str, Any]]:
    return _run_history.workflow_runs(
        gh,
        workflow=_WORKFLOW,
        github_api_json=_github_api_json,
        cached_diagnostics=_cached_run_diagnostics,
    )


def _verified_workflow_run(gh: str, run_id: int) -> dict[str, Any]:
    try:
        return _run_history.verified_workflow_run(
            gh, run_id, workflow=_WORKFLOW, github_api_json=_github_api_json
        )
    except _run_history.RunHistoryError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


def _read_run_diagnostics(run_id: int) -> dict[str, Any] | None:
    return _run_history.read_run_diagnostics(
        run_id,
        read_payload=read_run_diagnostics,
        sanitize_log=_sanitize_workflow_log,
        max_entries=_MAX_RUN_DIAGNOSTIC_ENTRIES,
    )


def _workflow_failure_summary(value: str, failures: list[dict[str, Any]]) -> str | None:
    return _run_log_safety.workflow_failure_summary(
        value, failures, sanitize_log=_sanitize_workflow_log
    )


def _sanitize_workflow_log(value: str) -> str:
    return _run_log_safety.sanitize_workflow_log(
        value, max_chars=_MAX_DASHBOARD_LOG_CHARS
    )


def _cleanup_shared_state() -> dict[str, Any]:
    return _cleanup.cleanup_shared_state(
        native_state_enabled=_native_config.native_state_enabled,
        state_directory=execution_state_directory,
        verify_remote_run=lambda run_id: _verified_workflow_run(_authenticated_gh(), run_id),
        ensure_remote_idle=lambda: _github_adapter.require_all_remote_runs_idle(
            _authenticated_gh(), github_api_json=_github_api_json,
        ),
        cleanup_shared_progress_data=cleanup_shared_progress_data,
    )


def _cleanup_autonomous_engineering_temporary_data_locked() -> dict[str, Any]:
    return _cleanup.clean_temporary_files(
        broker_owns_cleanup=_broker_owns_cleanup(), shared_cleanup=_cleanup_shared_state,
        state_directory=execution_state_directory, runtime_directory=_agent_runtime_directory,
        durable_state_lock=durable_state_lock, checkpoint_store_lock=checkpoint_store_lock,
    )


def _ensure_no_active_workflow() -> None:
    return _cleanup.ensure_no_active_workflow(
        workflow_runs=_workflow_runs,
        authenticated_gh=_authenticated_gh,
        active_run_states=_ACTIVE_RUN_STATES,
    )




def _resolve_route_dependency(name: str):
    """Resolve facade adapters lazily so legacy monkeypatch seams remain live."""
    return globals()[name]


router = None
_ROUTE_HANDLER_EXPORTS: dict[str, Any] = {}


_setup_broker = None
_broker_setup_error = None


def configure_host_composition(
    *,
    setup_broker,
    broker_setup_error: type[BaseException],
    status_ports: dict[str, Any],
):
    """Compose Host-owned providers through the module's public integration API.

    The Host may supply infrastructure and status adapters, but must not mutate
    private module globals or depend on the module's internal implementation.
    """
    global _setup_broker, _broker_setup_error
    if not callable(setup_broker):
        raise TypeError("setup_broker must be callable.")
    if not isinstance(broker_setup_error, type) or not issubclass(
        broker_setup_error, BaseException
    ):
        raise TypeError("broker_setup_error must be an exception type.")
    if not isinstance(status_ports, dict):
        raise TypeError("status_ports must be a mapping of named callables.")
    if any(not isinstance(name, str) or not callable(port) for name, port in status_ports.items()):
        raise TypeError("Every Host status port must have a string name and callable provider.")

    configure_status_ports(**status_ports)
    _setup_broker = setup_broker
    _broker_setup_error = broker_setup_error
    return configure_router()


def configure_router():
    """Mount the module API with Host-owned capabilities injected at composition time."""
    global router, _ROUTE_HANDLER_EXPORTS
    setup_broker = _setup_broker
    broker_setup_error = _broker_setup_error
    if setup_broker is None or broker_setup_error is None:
        from ..infrastructure.broker_setup import BrokerSetupError, setup_state_broker
        setup_broker = setup_broker or setup_state_broker
        broker_setup_error = broker_setup_error or BrokerSetupError

    router, _ROUTE_HANDLER_EXPORTS = _routes.build_autonomous_engineering_router(
        resolve_dependency=_resolve_route_dependency,
        route_class=AutonomousEngineeringAPIRoute,
        loopback_dependency=require_loopback_client,
        setup_broker=setup_broker,
        broker_setup_error=broker_setup_error,
    )
    globals().update(_ROUTE_HANDLER_EXPORTS)
    return router

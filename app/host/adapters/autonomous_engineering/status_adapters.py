"""Provider adapters used by the Autonomous Engineering status facade."""

from __future__ import annotations

from typing import Any, Callable

from app import autonomous_engineering_services as _services


def collect_storage_pending_status(
    *,
    storage_accessible: Callable[[], bool],
    pending_work_status: Callable[[], dict[str, Any]],
) -> dict[str, Any]:
    """Read broker health and durable pending-work state as one status probe."""
    return {
        "accessible": storage_accessible(),
        "pending_work": pending_work_status(),
    }



def collect_codex_status(*, which, run_command) -> dict[str, Any]:
    """Project Codex CLI readiness through the shared provider adapter."""
    return _services.codex_status(which, run_command)


def collect_runner_status(
    *,
    native_state_enabled,
    execution_state_directory,
    process_iter,
) -> dict[str, Any]:
    """Select the configured native Runner owner or the legacy process probe."""
    if native_state_enabled():
        from app.autonomous_engineering_native_runner import native_runner_status

        return native_runner_status(execution_state_directory)
    return _services.runner_status(process_iter)


def collect_github_snapshot(
    *,
    run_command,
    which,
    repository: str,
    workflow: str,
    default_interval_hours: int,
    allowed_interval_hours: set[int],
    model_pattern,
) -> dict[str, Any]:
    """Build the repository/workflow status snapshot without facade ownership."""
    return _services.github_snapshot(
        run_command=run_command,
        which=which,
        repository=repository,
        workflow=workflow,
        default_interval_hours=default_interval_hours,
        allowed_interval_hours=allowed_interval_hours,
        model_pattern=model_pattern,
    )

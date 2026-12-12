"""Host composition facade for Autonomous Engineering's public HTTP router."""
from __future__ import annotations

from typing import Any

from app.host.adapters.autonomous_engineering import routes as _host_routes
from app.modules.autonomous_engineering.api import host_adapter as _implementation
from app.modules.autonomous_engineering.api import routes as _routes

router = None
_ROUTE_HANDLER_EXPORTS: dict[str, Any] = {}


def configure_router():
    """Compose the route factory with the Host's broker setup and auth adapters."""
    global router, _ROUTE_HANDLER_EXPORTS
    router, _ROUTE_HANDLER_EXPORTS = _routes.build_autonomous_engineering_router(
        resolve_dependency=_implementation._resolve_route_dependency,
        route_class=_implementation.AutonomousEngineeringAPIRoute,
        loopback_dependency=_implementation.require_loopback_client,
        setup_broker=_host_routes._setup_state_broker,
        broker_setup_error=_host_routes.BrokerSetupError,
    )
    globals().update(_ROUTE_HANDLER_EXPORTS)
    _implementation.router = router
    _implementation._ROUTE_HANDLER_EXPORTS = _ROUTE_HANDLER_EXPORTS
    return router


def _dispatch_with_admission(*args, **kwargs):
    return _implementation._dispatch_with_admission(*args, **kwargs)


def _dispatch_autonomous_engineering_locked(*args, **kwargs):
    return _implementation._dispatch_autonomous_engineering_locked(*args, **kwargs)


def _set_autonomous_engineering_pause(*args, **kwargs):
    return _implementation._set_autonomous_engineering_pause(*args, **kwargs)


def _cancel_autonomous_engineering_locked(*args, **kwargs):
    return _implementation._cancel_autonomous_engineering_locked(*args, **kwargs)


def _workflow_runs(*args, **kwargs):
    return _implementation._workflow_runs(*args, **kwargs)


def _verified_workflow_run(*args, **kwargs):
    return _implementation._verified_workflow_run(*args, **kwargs)


def _cached_run_diagnostics(*args, **kwargs):
    return _implementation._cached_run_diagnostics(*args, **kwargs)


def _read_run_diagnostics(*args, **kwargs):
    return _implementation._read_run_diagnostics(*args, **kwargs)


def _workflow_failure_summary(*args, **kwargs):
    return _implementation._workflow_failure_summary(*args, **kwargs)


def _sanitize_workflow_log(*args, **kwargs):
    return _implementation._sanitize_workflow_log(*args, **kwargs)


def _cleanup_shared_state(*args, **kwargs):
    return _implementation._cleanup_shared_state(*args, **kwargs)


def _cleanup_autonomous_engineering_temporary_data_locked(*args, **kwargs):
    return _implementation._cleanup_autonomous_engineering_temporary_data_locked(*args, **kwargs)


def _ensure_no_active_workflow(*args, **kwargs):
    return _implementation._ensure_no_active_workflow(*args, **kwargs)


def _ollama_status(*args, **kwargs):
    return _implementation._ollama_status(*args, **kwargs)


def _storage_and_pending_work_status(*args, **kwargs):
    return _implementation._storage_and_pending_work_status(*args, **kwargs)


def _codex_status(*args, **kwargs):
    return _implementation._codex_status(*args, **kwargs)


def _runner_status(*args, **kwargs):
    return _implementation._runner_status(*args, **kwargs)


def _github_snapshot(*args, **kwargs):
    return _implementation._github_snapshot(*args, **kwargs)


def _broker_owns_cleanup(*args, **kwargs):
    return _implementation._broker_owns_cleanup(*args, **kwargs)


def _is_windows(*args, **kwargs):
    return _implementation._is_windows(*args, **kwargs)


def _is_codex_context_variant(*args, **kwargs):
    return _implementation._is_codex_context_variant(*args, **kwargs)


def _repository(*args, **kwargs):
    return _implementation._repository(*args, **kwargs)


def _run(*args, **kwargs):
    return _implementation._run(*args, **kwargs)


def _agent_runtime_directory(*args, **kwargs):
    return _implementation._agent_runtime_directory(*args, **kwargs)


def _authenticated_gh(*args, **kwargs):
    return _implementation._authenticated_gh(*args, **kwargs)


def __getattr__(name: str):
    """Keep the former facade's broader compatibility surface available."""
    return getattr(_implementation, name)


configure_router()

__all__ = [
    "router",
    "configure_router",
    *_ROUTE_HANDLER_EXPORTS,
]

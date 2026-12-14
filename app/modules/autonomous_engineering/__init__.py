"""Public, lazily-loaded API for portable Autonomous Engineering primitives.

Importing a focused submodule (for example locking) must not load optional
API-contract dependencies such as Pydantic. Public names remain available from
the package root for installed-package consumers.
"""
from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "ACTIVE_RUN_STATES": "contracts",
    "CODEX_CONTEXT_VARIANT_PATTERN": "contracts",
    "CORRELATION_ID_PATTERN": "contracts",
    "HTTP_ERROR_CODES": "contracts",
    "MODEL_PATTERN": "contracts",
    "RETRYABLE_HTTP_STATUSES": "contracts",
    "CancelRequest": "contracts",
    "ClearEngineeringQueueRequest": "contracts",
    "EngineeringSettings": "contracts",
    "ManualTaskRequest": "contracts",
    "ModelPullRequest": "contracts",
    "sanitize_workflow_log": "run_log_safety",
    "workflow_failure_summary": "run_log_safety",
    "enrich_progress_payload": "progress_projection",
    "select_run_failure": "run_diagnostics",
    "build_status_payload": "readiness",
    "PreflightError": "pr_preflight",
    "get_model_pull": "application.model_pull",
    "start_model_pull": "application.model_pull",
    "BrokerSetupError": "infrastructure.broker_setup",
    "setup_state_broker": "infrastructure.broker_setup",
    "has_open_autonomous_pr": "pr_preflight",
    "build_run_logs_payload": "run_logs",
    "RunHistoryError": "run_history",
    "cached_run_diagnostics": "run_history",
    "read_run_diagnostics": "run_history",
    "verified_workflow_run": "run_history",
    "workflow_runs": "run_history",
    "exclusive_file_lock": "locking",
    "LifecycleConflict": "task_lifecycle",
    "archive_task": "task_lifecycle",
    "list_archived": "task_lifecycle",
    "list_pending": "task_lifecycle",
    "restore_task": "task_lifecycle",
    "MAX_FENCING_EPOCH": "task_owner",
    "OWNER_FILENAME": "task_owner",
    "SCHEMA_VERSION": "task_owner",
    "WORKFLOW_LEASE_SECONDS": "task_owner",
    "claim_pending_task_owner_unlocked": "task_owner",
    "owner_fence": "task_owner",
    "pending_task_owner_path": "task_owner",
    "task_digest": "task_owner",
    "validate_owner_record": "task_owner",
    "validate_pending_task_owner_unlocked": "task_owner",
    "reconcile_pending_task_owner_unlocked": "task_owner",
    "pending_task_claim_fingerprint_unlocked": "task_owner",
}

_MODULE_EXPORTS = {"run_history"}
__all__ = [*_EXPORTS, *_MODULE_EXPORTS]


def __getattr__(name: str) -> Any:
    if name in _MODULE_EXPORTS:
        value = import_module(f".{name}", __name__)
        globals()[name] = value
        return value
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(f".{module_name}", __name__), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))

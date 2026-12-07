"""Host composition adapter for the portable Sandbox API."""
from ... import sandbox_consent, sandbox_tasks, task_manager
from ...db import get_settings
from ...task_routes import require_loopback_client
from ...modules.sandbox.api.routes import (
    ConsentGrantRequest,
    SandboxRunRequest,
    create_router,
)


def _configured() -> bool:
    try:
        return sandbox_tasks.handler_from_environment() is not None
    except ValueError:
        return False


def _queue_task(payload, priority, dedupe_key):
    return task_manager.create_task(
        sandbox_tasks.SANDBOX_TASK_TYPE,
        payload,
        priority=priority,
        max_attempts=1,
        dedupe_key=dedupe_key,
    )


router = create_router(
    get_consent=sandbox_consent.get_consent,
    grant_consent=sandbox_consent.grant_consent,
    revoke_consent=sandbox_consent.revoke_consent,
    is_configured=_configured,
    queue_task=_queue_task,
    get_source_limit=lambda: int(get_settings().get("programming_source_max_chars", 12000)),
    require_client=require_loopback_client,
    task_type=sandbox_tasks.SANDBOX_TASK_TYPE,
)

__all__ = ["ConsentGrantRequest", "SandboxRunRequest", "router"]

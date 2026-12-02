"""Host composition adapter for the portable Task Runtime HTTP API."""
from __future__ import annotations

import ipaddress

from fastapi import HTTPException, Request

from ... import (
    cloud_resources,
    experience_tasks,
    factual_verification_tasks,
    knowledge_lifecycle_tasks,
    learning_curriculum_tasks,
    learning_knowledge_graph_tasks,
    learning_review_tasks,
    learning_tasks,
    programming_tasks,
    research_planner,
    research_tasks,
    sandbox_tasks,
    task_manager,
)
from ...learning_tasks import cancel_learning_job
from ...task_manager import TaskManagerError, TaskNotFoundError
from ...modules.task_runtime.api.routes import (
    TaskCreateRequest,
    TaskPriorityRequest,
    TaskScheduleRequest,
    create_task_router,
)

FEATURE_MANAGED_TASK_TYPES = frozenset({
    research_tasks.RESEARCH_TASK_TYPE,
    research_planner.RESEARCH_PLAN_TASK_TYPE,
    learning_tasks.LEARNING_TASK_TYPE,
    learning_curriculum_tasks.CURRICULUM_TASK_TYPE,
    learning_review_tasks.LEARNING_REVIEW_TASK_TYPE,
    learning_review_tasks.LEARNING_SANDBOX_REVIEW_TASK_TYPE,
    knowledge_lifecycle_tasks.KNOWLEDGE_VALIDATE_TASK_TYPE,
    learning_knowledge_graph_tasks.KNOWLEDGE_GRAPH_REVIEW_TASK_TYPE,
    programming_tasks.PROGRAMMING_TASK_TYPE,
    cloud_resources.CLOUD_DISCOVERY_TASK_TYPE,
    sandbox_tasks.SANDBOX_TASK_TYPE,
    sandbox_tasks.SANDBOX_LANGUAGE_TASK_TYPE,
    experience_tasks.EXPERIENCE_TEST_TASK_TYPE,
    factual_verification_tasks.FACTUAL_VERIFY_TASK_TYPE,
})


def require_loopback_client(request: Request) -> None:
    """Keep task-control endpoints local until an authenticated remote API exists."""
    if request.client is None:
        raise HTTPException(status_code=403, detail="Task management is available from localhost only.")
    try:
        is_loopback = ipaddress.ip_address(request.client.host).is_loopback
    except ValueError:
        is_loopback = False
    if not is_loopback:
        raise HTTPException(status_code=403, detail="Task management is available from localhost only.")


router = create_task_router(
    task_service=task_manager,
    require_client=require_loopback_client,
    feature_managed_task_types=FEATURE_MANAGED_TASK_TYPES,
    task_manager_error=TaskManagerError,
    task_not_found_error=TaskNotFoundError,
    cancel_linked_learning_job=cancel_learning_job,
)

# Preserve the legacy endpoint-function imports for integrations and tests.
for _route in router.routes:
    _endpoint = getattr(_route, "endpoint", None)
    if _endpoint is not None:
        globals()[_route.name] = _endpoint

__all__ = [
    "FEATURE_MANAGED_TASK_TYPES", "TaskCreateRequest", "TaskPriorityRequest",
    "TaskScheduleRequest", "create_task_router", "require_loopback_client",
    "router", "create_task", "list_tasks", "delete_task", "get_task_events",
    "get_task", "pause_task", "resume_task", "cancel_task", "set_task_priority",
    "reschedule_task",
]

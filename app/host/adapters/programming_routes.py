"""Host composition adapter for the portable Programming routes."""
from ... import task_manager
from . import programming_tasks
from ...task_routes import require_loopback_client
from ...modules.programming.api.routes import ProgrammingTaskRequest, create_router


router = create_router(
    queue_task=lambda task_type, payload: task_manager.create_task(
        task_type, payload, priority=0, max_attempts=1
    ),
    validate=programming_tasks.validate_payload,
    require_client=require_loopback_client,
)

__all__ = ["ProgrammingTaskRequest", "router"]

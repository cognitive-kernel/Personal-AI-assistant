"""Host composition adapter for the portable Research API."""
from ... import chat_history, db, research_planner, research_tasks, task_manager
from ...task_routes import require_loopback_client
from ...modules.research.api.routes import (
    ResearchPlanRequest,
    ResearchTaskRequest,
    create_router,
)


router = create_router(
    queue_task=lambda task_type, payload: task_manager.create_task(
        task_type, payload, priority=0, max_attempts=1
    ),
    get_task=task_manager.get_task,
    validate_task_payload=research_tasks.validate_payload,
    validate_plan_payload=research_planner.validate_plan_payload,
    get_chat_limit=lambda: int(db.get_settings().get("chat_source_max_chars", 12000)),
    get_conversation=chat_history.get_conversation,
    get_recent_history=chat_history.get_recent_history,
    append_user_message=chat_history.append_user_message,
    require_client=require_loopback_client,
    research_task_type=research_tasks.RESEARCH_TASK_TYPE,
    plan_task_type=research_planner.RESEARCH_PLAN_TASK_TYPE,
)

__all__ = ["ResearchPlanRequest", "ResearchTaskRequest", "router"]

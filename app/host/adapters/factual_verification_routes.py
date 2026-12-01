"""Host composition adapter for the portable Knowledge factual-verification API."""
from ... import (
    db,
    factual_source_checks,
    factual_verification_tasks,
    sandbox_consent,
    sandbox_tasks,
    task_manager,
)
from ...task_routes import require_loopback_client
from ...modules.knowledge.api.factual_routes import (
    FactualClaimTestRequest,
    FactualSourceRefreshRequest,
    FactualSourceReviewRequest,
    create_factual_router,
)


router = create_factual_router(
    factual_source_checks=factual_source_checks,
    factual_verification_tasks=factual_verification_tasks,
    sandbox_consent=sandbox_consent,
    sandbox_tasks=sandbox_tasks,
    task_manager=task_manager,
    get_settings=lambda: db.get_settings(),
    require_client=require_loopback_client,
)

list_factual_source_review_queue = router.list_factual_source_review_queue
approve_factual_source = router.approve_factual_source
reject_factual_source = router.reject_factual_source

__all__ = [
    "FactualClaimTestRequest",
    "FactualSourceRefreshRequest",
    "FactualSourceReviewRequest",
    "list_factual_source_review_queue",
    "approve_factual_source",
    "reject_factual_source",
    "router",
]

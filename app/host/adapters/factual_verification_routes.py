"""Host composition adapter for the portable Knowledge factual-verification API."""
import os

from fastapi import APIRouter

from ... import (
    db,
    factual_source_checks,
    factual_verification_tasks,
    factual_semantic_review,
    web_sources,
    sandbox_consent,
    sandbox_tasks,
    task_manager,
)
from ...task_routes import require_loopback_client
from ...claim_review import review_answer_claims
from ...modules.knowledge.api import task_execution as _task_execution
from ...modules.knowledge.api.task_execution import router as _task_execution_router
from ...modules.knowledge.api.factual_routes import (
    FactualClaimTestRequest,
    FactualSourceRefreshRequest,
    FactualSourceReviewRequest,
    create_factual_router,
)


def _configured(runner_language: str = "python") -> bool:
    try:
        handler = sandbox_tasks.handler_from_environment(allow_language_runners=True)
    except ValueError:
        return False
    if handler is None:
        return False
    if runner_language == "javascript":
        return bool(os.getenv("SANDBOX_NODE_IMAGE", "").strip())
    if runner_language == "rust":
        return bool(os.getenv("SANDBOX_RUST_IMAGE", "").strip())
    return runner_language in {"python", "sqlite"}


def _active_factual_claim_ids() -> set[int]:
    """Expose active Host task IDs through the Task Manager API, not direct SQL."""
    tasks = task_manager.list_tasks(
        statuses=["queued", "running", "pause_requested", "cancel_requested"],
        limit=1000,
    )
    return {
        int(task["payload"]["knowledge_id"])
        for task in tasks
        if task.get("task_type") == "factual.verify_claim"
        and isinstance(task.get("payload"), dict)
        and isinstance(task["payload"].get("knowledge_id"), int)
        and not isinstance(task["payload"].get("knowledge_id"), bool)
        and task["payload"]["knowledge_id"] > 0
    }


def _reviewer_configured() -> bool:
    settings = db.get_settings()
    reviewer = str(settings.get("factual_review_ollama_model", "")).strip()
    generation_models = {
        str(settings.get(key, "")).strip()
        for key in ("ollama_model", "chat_ollama_model", "learning_ollama_model", "programming_ollama_model")
        if str(settings.get(key, "")).strip()
    }
    return bool(reviewer and reviewer not in generation_models)


try:
    _verification_sandbox_handler = sandbox_tasks.handler_from_environment(
        allow_language_runners=True
    )
except ValueError:
    _verification_sandbox_handler = None

_task_execution.configure_handler(
    sandbox_handler=_verification_sandbox_handler,
    sandbox_consent_enabled=lambda: sandbox_consent.is_enabled(),
    fetch_public_document=web_sources.fetch_public_document,
    review_claim_against_source=factual_semantic_review.review_claim_against_source,
)

_factual_router = create_factual_router(
    factual_source_checks=factual_source_checks,
    factual_verification_tasks=factual_verification_tasks,
    sandbox_consent=sandbox_consent,
    sandbox_tasks=sandbox_tasks,
    task_manager=task_manager,
    active_claim_ids_provider=_active_factual_claim_ids,
    get_settings=lambda: db.get_settings(),
    require_client=require_loopback_client,
    configured_provider=lambda language="python": _configured(language),
    reviewer_configured_provider=lambda: _reviewer_configured(),
    claim_review_service=review_answer_claims,
    fetch_document_provider=lambda url, *, max_chars: factual_source_checks._fetch_document(
        url, "", max_chars=max_chars
    ),
)

router = APIRouter()
router.include_router(_factual_router)
router.include_router(_task_execution_router)

list_factual_test_history = _factual_router.list_factual_test_history
queue_factual_claim_test = _factual_router.queue_factual_claim_test
list_factual_test_queue = _factual_router.list_factual_test_queue
list_factual_source_review_queue = _factual_router.list_factual_source_review_queue
approve_factual_source = _factual_router.approve_factual_source
reject_factual_source = _factual_router.reject_factual_source

__all__ = [
    "FactualClaimTestRequest",
    "FactualSourceRefreshRequest",
    "FactualSourceReviewRequest",
    "_configured",
    "_reviewer_configured",
    "sandbox_consent",
    "list_factual_test_history",
    "queue_factual_claim_test",
    "list_factual_test_queue",
    "list_factual_source_review_queue",
    "approve_factual_source",
    "reject_factual_source",
    "router",
]

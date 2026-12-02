"""Host composition adapter for the portable Knowledge factual-verification API."""
import os

from ... import (
    db,
    factual_source_checks,
    factual_verification_tasks,
    sandbox_consent,
    sandbox_tasks,
)
from ...task_routes import require_loopback_client
from ...modules import task_runtime as task_manager
from ...modules.task_runtime import database as task_runtime_database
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


def _task_runtime_connection():
    """Initialize the independent Task Runtime store before exposing its connection."""
    task_manager.initialize_task_store()
    return task_runtime_database.connection()


def _reviewer_configured() -> bool:
    settings = db.get_settings()
    reviewer = str(settings.get("factual_review_ollama_model", "")).strip()
    generation_models = {
        str(settings.get(key, "")).strip()
        for key in ("ollama_model", "chat_ollama_model", "learning_ollama_model", "programming_ollama_model")
        if str(settings.get(key, "")).strip()
    }
    return bool(reviewer and reviewer not in generation_models)


router = create_factual_router(
    factual_source_checks=factual_source_checks,
    factual_verification_tasks=factual_verification_tasks,
    sandbox_consent=sandbox_consent,
    sandbox_tasks=sandbox_tasks,
    task_manager=task_manager,
    task_runtime_connection=_task_runtime_connection,
    get_settings=lambda: db.get_settings(),
    require_client=require_loopback_client,
    configured_provider=lambda language="python": _configured(language),
    reviewer_configured_provider=lambda: _reviewer_configured(),
)

list_factual_test_history = router.list_factual_test_history
queue_factual_claim_test = router.queue_factual_claim_test
list_factual_test_queue = router.list_factual_test_queue
list_factual_source_review_queue = router.list_factual_source_review_queue
approve_factual_source = router.approve_factual_source
reject_factual_source = router.reject_factual_source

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

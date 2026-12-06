"""Host composition bridge for Learning-owned candidate review task handlers."""
from typing import Any

from .... import (
    learning_review_channels as channels,
    sandbox,
    sandbox_consent,
    learning_candidate_experiences,
    learning_candidate_channels,
    learning_durable_budget,
)
from ....modules.learning.application import review_tasks as _review
from ....modules.learning.domain.oracles import evaluate_candidate_claim
from ....modules.learning.infrastructure import task_runtime_client
from ....task_worker import PermanentTaskError, RetryableTaskError

LEARNING_REVIEW_TASK_TYPE = _review.LEARNING_REVIEW_TASK_TYPE
LEARNING_SANDBOX_REVIEW_TASK_TYPE = _review.LEARNING_SANDBOX_REVIEW_TASK_TYPE


def enqueue_candidate_review(
    candidate_id: int, *, content_sha256: str, query: str, web_mode: str = "search",
    request_id: str,
):
    return _review.enqueue_candidate_review(
        candidate_id, content_sha256=content_sha256, query=query,
        web_mode=web_mode, request_id=request_id, task_runtime=task_runtime_client,
    )


def handle_candidate_review(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    try:
        return _review.handle_candidate_review(
            payload, checkpoint, context,
            channels=channels, sandbox=sandbox, sandbox_consent=sandbox_consent,
            learning_candidate_experiences=learning_candidate_experiences,
            learning_candidate_channels=learning_candidate_channels,
            learning_durable_budget=learning_durable_budget,
        )
    except _review.PermanentCandidateReviewError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except _review.RetryableCandidateReviewError as exc:
        raise RetryableTaskError(str(exc)) from exc


def enqueue_candidate_sandbox_review(
    candidate_id: int, *, content_sha256: str, test_plan_sha256: str, request_id: str,
):
    return _review.enqueue_candidate_sandbox_review(
        candidate_id, content_sha256=content_sha256,
        test_plan_sha256=test_plan_sha256, request_id=request_id,
        task_runtime=task_runtime_client,
    )


def handle_candidate_sandbox_review(
    payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any,
):
    try:
        return _review.handle_candidate_sandbox_review(
            payload, checkpoint, context,
            channels=channels, sandbox=sandbox, sandbox_consent=sandbox_consent,
            learning_candidate_experiences=learning_candidate_experiences,
            learning_candidate_channels=learning_candidate_channels,
            learning_durable_budget=learning_durable_budget,
            evaluate_candidate_claim=evaluate_candidate_claim,
        )
    except _review.PermanentCandidateReviewError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except _review.RetryableCandidateReviewError as exc:
        raise RetryableTaskError(str(exc)) from exc


__all__ = [
    "LEARNING_REVIEW_TASK_TYPE",
    "LEARNING_SANDBOX_REVIEW_TASK_TYPE",
    "enqueue_candidate_review",
    "handle_candidate_review",
    "enqueue_candidate_sandbox_review",
    "handle_candidate_sandbox_review",
]

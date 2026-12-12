"""Public Learning task API; all feature composition stays inside this module."""
from __future__ import annotations

from typing import Any

from ..application import candidate_channels, candidate_failures, durable_budget, review_channels, review_tasks as _impl
from ..domain.oracles import evaluate_candidate_claim
from ..infrastructure import task_runtime_client

LEARNING_REVIEW_TASK_TYPE = _impl.LEARNING_REVIEW_TASK_TYPE
LEARNING_SANDBOX_REVIEW_TASK_TYPE = _impl.LEARNING_SANDBOX_REVIEW_TASK_TYPE
PermanentCandidateReviewError = _impl.PermanentCandidateReviewError
RetryableCandidateReviewError = _impl.RetryableCandidateReviewError


def enqueue_candidate_review(*args: Any, **kwargs: Any) -> dict[str, Any]:
    return _impl.enqueue_candidate_review(*args, **kwargs, task_runtime=task_runtime_client)


def handle_candidate_review(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    return _impl.handle_candidate_review(
        payload, checkpoint, context,
        channels=review_channels,
        learning_candidate_experiences=candidate_failures,
        learning_candidate_channels=candidate_channels,
        learning_durable_budget=durable_budget,
    )


def enqueue_candidate_sandbox_review(*args: Any, **kwargs: Any) -> dict[str, Any]:
    return _impl.enqueue_candidate_sandbox_review(*args, **kwargs, task_runtime=task_runtime_client)


def handle_candidate_sandbox_review(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    return _impl.handle_candidate_sandbox_review(
        payload, checkpoint, context,
        channels=review_channels,
        learning_candidate_experiences=candidate_failures,
        learning_candidate_channels=candidate_channels,
        learning_durable_budget=durable_budget,
        evaluate_candidate_claim=evaluate_candidate_claim,
    )


__all__ = [
    "LEARNING_REVIEW_TASK_TYPE", "LEARNING_SANDBOX_REVIEW_TASK_TYPE",
    "PermanentCandidateReviewError", "RetryableCandidateReviewError",
    "enqueue_candidate_review", "handle_candidate_review",
    "enqueue_candidate_sandbox_review", "handle_candidate_sandbox_review",
]

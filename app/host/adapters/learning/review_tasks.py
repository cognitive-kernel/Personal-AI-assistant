"""Thin Host task-error adapter for Learning's public task API."""
from typing import Any

from ....modules.learning.api import review_tasks as _review
from ....task_worker import PermanentTaskError, RetryableTaskError

LEARNING_REVIEW_TASK_TYPE = _review.LEARNING_REVIEW_TASK_TYPE
LEARNING_SANDBOX_REVIEW_TASK_TYPE = _review.LEARNING_SANDBOX_REVIEW_TASK_TYPE


def enqueue_candidate_review(*args: Any, **kwargs: Any):
    return _review.enqueue_candidate_review(*args, **kwargs)


def handle_candidate_review(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    try:
        return _review.handle_candidate_review(payload, checkpoint, context)
    except _review.PermanentCandidateReviewError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except _review.RetryableCandidateReviewError as exc:
        raise RetryableTaskError(str(exc)) from exc


def enqueue_candidate_sandbox_review(*args: Any, **kwargs: Any):
    return _review.enqueue_candidate_sandbox_review(*args, **kwargs)


def handle_candidate_sandbox_review(payload: dict[str, Any], checkpoint: dict[str, Any] | None, context: Any):
    try:
        return _review.handle_candidate_sandbox_review(payload, checkpoint, context)
    except _review.PermanentCandidateReviewError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except _review.RetryableCandidateReviewError as exc:
        raise RetryableTaskError(str(exc)) from exc


__all__ = [
    "LEARNING_REVIEW_TASK_TYPE", "LEARNING_SANDBOX_REVIEW_TASK_TYPE",
    "enqueue_candidate_review", "handle_candidate_review",
    "enqueue_candidate_sandbox_review", "handle_candidate_sandbox_review",
]

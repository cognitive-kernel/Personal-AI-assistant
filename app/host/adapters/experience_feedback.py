"""Host adapter for Experience-owned explicit retrieval feedback."""
from __future__ import annotations

from . import experience
from ...modules.experience import feedback as _feedback


def _get_experience_status(experience_id: int) -> str:
    return str(experience.get_experience(experience_id)["status"])


def set_feedback(experience_id: int, rating: int):
    return _feedback.set_feedback(
        experience_id, rating, get_experience_status=_get_experience_status
    )


def get_feedback_map(experience_ids: list[int] | None = None):
    return _feedback.get_feedback_map(experience_ids)


def delete_feedback(experience_id: int) -> bool:
    return _feedback.delete_feedback(
        experience_id, get_experience_status=_get_experience_status
    )

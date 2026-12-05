"""Idempotent conversion of failed candidate tests into reusable warning experiences.

Failure records are searchable warnings only. They are never marked verified and
never change the candidate's trust or lifecycle state.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import TYPE_CHECKING, Any

from .... import experience
from ....modules.learning.domain import candidate_failures as failure_rules
from ....db import init_databases, learning_connection

if TYPE_CHECKING:
    from ....task_worker import TaskContext


def _validate_relationship_id(value: Any, field: str) -> int | None:
    return failure_rules.validate_relationship_id(value, field)


def _resolve_related_knowledge_id(candidate_id: int, supplied_id: int | None) -> int | None:
    """Link a failure to its same-job lesson record when the caller did not supply one."""
    if supplied_id is not None:
        return supplied_id
    with learning_connection() as connection:
        candidate = connection.execute(
            "SELECT job_id, promoted_knowledge_id FROM temporary_knowledge_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        if candidate is None:
            raise KeyError(candidate_id)
        if candidate["promoted_knowledge_id"] is not None:
            return int(candidate["promoted_knowledge_id"])
        lesson = connection.execute(
            "SELECT id FROM knowledge_items WHERE job_id=? ORDER BY id DESC LIMIT 1",
            (candidate["job_id"],),
        ).fetchone()
        return int(lesson["id"]) if lesson is not None else None


def _task_guard(
    task_context: TaskContext | None,
    expected_task_type: str | None,
    expected_payload: dict[str, Any] | None,
):
    if task_context is None:
        if expected_task_type is not None or expected_payload is not None:
            raise ValueError("Task ownership contract requires a TaskContext.")
        return None
    if expected_task_type is None or expected_payload is None:
        raise ValueError("Task ownership contract is required for fenced experience persistence.")
    return lambda: experience.task_mutation_guard(
        task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    )


def record_candidate_test_failure(
    candidate_id: int,
    *,
    topic: str,
    content_sha256: str,
    test_plan_sha256: str,
    outcomes: list[dict[str, Any]],
    related_knowledge_id: int | None = None,
    related_consensus_id: int | None = None,
    task_context: TaskContext | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    failure_rules.validate_candidate_id(candidate_id)
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic is required.")
    related_knowledge_id = _validate_relationship_id(related_knowledge_id, "related_knowledge_id")
    related_consensus_id = _validate_relationship_id(related_consensus_id, "related_consensus_id")
    failure_rules.validate_sha256(content_sha256, "content_sha256")
    failure_rules.validate_sha256(test_plan_sha256, "test_plan_sha256")
    bounded = failure_rules.normalize_test_outcomes(outcomes)
    init_databases()
    related_knowledge_id = _resolve_related_knowledge_id(candidate_id, related_knowledge_id)
    failure_sha256 = failure_rules.test_failure_sha256(bounded)
    title = ("Test failure: " + topic.strip())[:300]
    problem = (
        f"Candidate {candidate_id} failed a human-reviewed sandbox test. "
        f"content_sha256={content_sha256}; test_plan_sha256={test_plan_sha256}; "
        f"failure_sha256={failure_sha256}; related_knowledge_id={related_knowledge_id}; "
        f"related_consensus_id={related_consensus_id}. This is a warning record, not proof that the lesson is false."
    )
    hypothesis = "The reviewed test output did not match its human-attested expected output or execution policy."
    plan = [{
        "test": item["test"],
        "oracle": "human-attested expected stdout; not an independent domain oracle",
        "expected_stdout_sha256": item["expected_stdout_sha256"],
    } for item in bounded]
    results = [{
        "test": item["test"],
        "passed": item["passed"],
        "status": item["status"],
        "actual_stdout_sha256": item["actual_stdout_sha256"],
        "stderr_sha256": item["stderr_sha256"],
        "reason": item["reason"],
    } for item in bounded]
    takeaway = (
        f"Review candidate {candidate_id} and its test plan before reuse. "
        "A failed sandbox check must remain a warning; do not promote or automatically rewrite the lesson."
    )
    record, created = experience.records.create_experience_if_missing(
        title, problem, hypothesis,
        status="failed",
        test_plan=plan,
        test_results=results,
        takeaway=takeaway,
        related_knowledge_id=related_knowledge_id,
        related_consensus_id=related_consensus_id,
        task_guard=_task_guard(task_context, expected_task_type, expected_payload),
    )
    return {"experience_id": int(record["id"]), "created": created, "failure_sha256": failure_sha256}


def record_candidate_channel_failure(
    candidate_id: int,
    *,
    topic: str,
    content_sha256: str,
    channel: str,
    status: str,
    error_type: str = "unknown",
    related_knowledge_id: int | None = None,
    related_consensus_id: int | None = None,
    task_context: TaskContext | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist an idempotent web/peer channel failure as a cautionary, searchable experience."""
    failure_rules.validate_candidate_id(candidate_id)
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic is required.")
    related_knowledge_id = _validate_relationship_id(related_knowledge_id, "related_knowledge_id")
    related_consensus_id = _validate_relationship_id(related_consensus_id, "related_consensus_id")
    failure_rules.validate_sha256(content_sha256, "content_sha256")
    if channel not in {"research_web", "peer_ai"}:
        raise ValueError("Only web and peer-AI review failures are supported.")
    if status not in {"failed", "unavailable"}:
        raise ValueError("Only failed or unavailable channel outcomes may be recorded.")
    safe_error_type = failure_rules.normalize_error_type(error_type)
    init_databases()
    related_knowledge_id = _resolve_related_knowledge_id(candidate_id, related_knowledge_id)
    identity = {
        "candidate_id": candidate_id,
        "content_sha256": content_sha256,
        "channel": channel,
        "status": status,
        "error_type": safe_error_type,
        "related_knowledge_id": related_knowledge_id,
        "related_consensus_id": related_consensus_id,
    }
    failure_sha256 = failure_rules.channel_failure_sha256(
        candidate_id=candidate_id,
        content_sha256=content_sha256,
        channel=channel,
        status=status,
        error_type=safe_error_type,
        related_knowledge_id=related_knowledge_id,
        related_consensus_id=related_consensus_id,
    )
    channel_label = "web research" if channel == "research_web" else "peer-AI review"
    title = (f"{channel_label} failure: {topic.strip()}")[:300]
    problem = (
        f"Candidate {candidate_id} {channel_label} returned {status}; "
        f"content_sha256={content_sha256}; failure_sha256={failure_sha256}. "
        "This is an operational review warning, not evidence that the lesson is false."
    )
    hypothesis = (
        f"The {channel_label} channel did not produce usable review evidence "
        f"(error_type={safe_error_type}); retry or inspect channel configuration before relying on its absence."
    )
    plan = [{
        "channel": channel,
        "status": status,
        "error_type": safe_error_type,
        "content_sha256": content_sha256,
        "failure_sha256": failure_sha256,
    }]
    results = [{
        "channel": channel,
        "status": status,
        "error_type": safe_error_type,
        "usable_evidence": False,
    }]
    takeaway = (
        f"Treat the {channel_label} result for candidate {candidate_id} as unavailable evidence. "
        "Do not infer truth or falsity, and do not promote the candidate because another channel failed."
    )
    record, created = experience.records.create_experience_if_missing(
        title, problem, hypothesis,
        status="failed",
        test_plan=plan,
        test_results=results,
        takeaway=takeaway,
        related_knowledge_id=related_knowledge_id,
        related_consensus_id=related_consensus_id,
        task_guard=_task_guard(task_context, expected_task_type, expected_payload),
    )
    return {"experience_id": int(record["id"]), "created": created, "failure_sha256": failure_sha256}

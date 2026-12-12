"""Pure candidate-failure identity and validation rules owned by Learning.

This module deliberately has no database, Host, Experience, or cross-module
imports. Persistence and transport belong to the calling adapter.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def validate_candidate_id(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError("candidate_id must be a positive integer.")
    return value


def validate_relationship_id(value: Any, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer or None.")
    return value


def validate_sha256(value: Any, field: str) -> str:
    if not isinstance(value, str) or len(value) != 64 or any(
        char not in "0123456789abcdef" for char in value
    ):
        raise ValueError(f"{field} must be a lowercase SHA-256 digest.")
    return value


def normalize_test_outcomes(outcomes: Any) -> list[dict[str, Any]]:
    if not isinstance(outcomes, list) or not outcomes or len(outcomes) > 3:
        raise ValueError("One to three test outcomes are required.")
    bounded: list[dict[str, Any]] = []
    for item in outcomes:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("test"), str)
            or not item["test"].strip()
        ):
            raise ValueError("Every outcome must name its test.")
        if type(item.get("passed")) is not bool:
            raise ValueError("Every outcome must have a boolean passed field.")
        bounded.append({
            "test": item["test"][:120],
            "passed": item["passed"],
            "status": str(item.get("status", "unknown"))[:40],
            "expected_stdout_sha256": str(item.get("expected_stdout_sha256", ""))[:64],
            "actual_stdout_sha256": str(item.get("actual_stdout_sha256", ""))[:64],
            "stderr_sha256": str(item.get("stderr_sha256", ""))[:64],
            "reason": str(item.get("reason", ""))[:160],
        })
    return bounded


def normalize_error_type(value: Any) -> str:
    if not isinstance(value, str):
        return "unknown"
    return re.sub(r"[^A-Za-z0-9_.-]", "_", value)[:80] or "unknown"


def canonical_sha256(value: Any) -> str:
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_test_failure_sha256(outcomes: list[dict[str, Any]]) -> str:
    return canonical_sha256(outcomes)


def channel_failure_sha256(
    *,
    candidate_id: int,
    content_sha256: str,
    channel: str,
    status: str,
    error_type: str,
    related_knowledge_id: int | None,
    related_consensus_id: int | None,
) -> str:
    return canonical_sha256({
        "candidate_id": candidate_id,
        "content_sha256": content_sha256,
        "channel": channel,
        "status": status,
        "error_type": error_type,
        "related_knowledge_id": related_knowledge_id,
        "related_consensus_id": related_consensus_id,
    })

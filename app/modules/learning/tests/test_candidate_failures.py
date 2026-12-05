from __future__ import annotations

import pytest

from app.modules.learning.domain.candidate_failures import (
    channel_failure_sha256,
    normalize_error_type,
    normalize_test_outcomes,
    compute_test_failure_sha256,
    validate_candidate_id,
    validate_relationship_id,
    validate_sha256,
)


def test_candidate_and_relationship_ids_reject_bool_and_non_positive_values():
    assert validate_candidate_id(3) == 3
    assert validate_relationship_id(None, "related_id") is None
    assert validate_relationship_id(4, "related_id") == 4
    for value in (True, 0, -1, "3"):
        with pytest.raises(ValueError):
            validate_candidate_id(value)
        with pytest.raises(ValueError):
            validate_relationship_id(value, "related_id")


def test_sha256_requires_lowercase_hex_digest():
    digest = "a" * 64
    assert validate_sha256(digest, "content_sha256") == digest
    for value in ("A" * 64, "a" * 63, None):
        with pytest.raises(ValueError):
            validate_sha256(value, "content_sha256")


def test_test_outcomes_are_bounded_and_canonical():
    outcomes = normalize_test_outcomes([{
        "test": "  output check  ",
        "passed": False,
        "status": "failed",
        "reason": "mismatch",
    }])
    assert outcomes == [{
        "test": "  output check  ",
        "passed": False,
        "status": "failed",
        "expected_stdout_sha256": "",
        "actual_stdout_sha256": "",
        "stderr_sha256": "",
        "reason": "mismatch",
    }]
    assert compute_test_failure_sha256(outcomes) == compute_test_failure_sha256(outcomes)
    with pytest.raises(ValueError):
        normalize_test_outcomes([])
    with pytest.raises(ValueError):
        normalize_test_outcomes([{"test": "x", "passed": 1}])


def test_channel_failure_identity_is_deterministic_and_error_type_is_safe():
    assert normalize_error_type("Timeout: read /tmp/x") == "Timeout__read__tmp_x"
    assert normalize_error_type(None) == "unknown"
    kwargs = {
        "candidate_id": 7,
        "content_sha256": "a" * 64,
        "channel": "research_web",
        "status": "unavailable",
        "error_type": "Timeout",
        "related_knowledge_id": 8,
        "related_consensus_id": None,
    }
    first = channel_failure_sha256(**kwargs)
    assert first == channel_failure_sha256(**kwargs)
    assert len(first) == 64

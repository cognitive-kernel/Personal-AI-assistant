"""Backward-compatible facade for the Knowledge public package API."""
from app.modules.knowledge import (
    CLAIM_TEST_COVERAGE_VERSION,
    evaluate_claim_test_coverage,
    extract_candidate_claims,
)

__all__ = [
    "CLAIM_TEST_COVERAGE_VERSION",
    "evaluate_claim_test_coverage",
    "extract_candidate_claims",
]

"""Portable Knowledge module APIs."""
from .claim_test_coverage import CLAIM_TEST_COVERAGE_VERSION, evaluate_claim_test_coverage, extract_candidate_claims
from .retrieval_evaluation import evaluate_ranked_queries, precision_at_k, recall_at_k, reciprocal_rank
from . import factual_knowledge, semantic_review, source_checks
from .application.lifecycle import maintain_once, maintenance_running, start_maintenance, stop_maintenance

__all__ = [
    "CLAIM_TEST_COVERAGE_VERSION", "evaluate_claim_test_coverage", "extract_candidate_claims",
    "evaluate_ranked_queries", "precision_at_k", "recall_at_k", "reciprocal_rank",
    "factual_knowledge", "source_checks", "semantic_review",
    "maintain_once", "maintenance_running", "start_maintenance", "stop_maintenance",
]

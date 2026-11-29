"""Compatibility exports for the standalone learning_quality evidence gate."""
from learning_quality.evidence_gate import (
    GATE_VERSION, _https_source, evaluate_lesson_evidence,
    is_allowlisted_primary_source,
)

__all__ = [
    "GATE_VERSION", "evaluate_lesson_evidence", "is_allowlisted_primary_source",
    "_https_source",
]

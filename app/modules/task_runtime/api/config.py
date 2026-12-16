"""Module-owned Task Runtime API policy configuration."""
from __future__ import annotations

import os

DEFAULT_MANAGED_TASK_TYPES = frozenset({
    "research.answer",
    "research.plan",
    "learning.run_job",
    "learning.curriculum",
    "learning.review",
    "learning.sandbox_review",
    "learning.knowledge_graph_review",
    "learning.validate_candidate",
    "learning.sandbox_candidate",
    "learning.practical",
    "learning.review_candidate",
    "learning.review_graph_edge",
    "learning.plan_curriculum",
    "knowledge.validate",
    "factual.verify_claim",
    "programming.assist",
    "cloud.discover_resources",
    "sandbox.run_python",
    "sandbox.run_language",
    "experience.run_test",
    "factual.verify",
    "autonomous_engineering.cleanup_runs",
    "autonomous_engineering.cleanup_snapshot",
    "autonomous_engineering.cleanup_batch",
})


def get_managed_task_types() -> frozenset[str]:
    raw = os.environ.get("TASK_RUNTIME_MANAGED_TASK_TYPES", "").strip()
    if not raw:
        return DEFAULT_MANAGED_TASK_TYPES
    values = frozenset(item.strip() for item in raw.split(",") if item.strip())
    if not values or any(len(item) > 100 for item in values):
        raise ValueError("TASK_RUNTIME_MANAGED_TASK_TYPES must contain valid task type names.")
    return values

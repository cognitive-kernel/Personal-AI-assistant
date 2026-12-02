"""Checksummed Research plan-run schema."""
from __future__ import annotations

from .database import Migration

MIGRATIONS = (
    Migration(1, "research-plan-run-history", (
        """CREATE TABLE research_plan_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal_sha256 TEXT NOT NULL CHECK(length(goal_sha256)=64),
            plan_json TEXT NOT NULL,
            completed_steps INTEGER NOT NULL CHECK(completed_steps >= 0),
            total_steps INTEGER NOT NULL CHECK(total_steps BETWEEN 2 AND 5),
            run_status TEXT NOT NULL CHECK(run_status IN ('completed','incomplete')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_research_plan_runs_created ON research_plan_runs(created_at DESC, id DESC)",
        "CREATE INDEX idx_research_plan_runs_goal ON research_plan_runs(goal_sha256, created_at DESC)",
    )),
)


def initialize_store() -> None:
    from .database import initialize_store as initialize
    initialize(MIGRATIONS)

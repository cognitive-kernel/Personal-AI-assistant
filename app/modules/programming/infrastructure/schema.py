"""Checksummed Programming assistance audit schema."""
from __future__ import annotations

from .database import Migration

MIGRATIONS = (
    Migration(1, "programming-assistance-run-audit", (
        """CREATE TABLE programming_assistance_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            instruction_sha256 TEXT NOT NULL CHECK(length(instruction_sha256)=64),
            context_sha256 TEXT NOT NULL CHECK(length(context_sha256)=64),
            run_status TEXT NOT NULL CHECK(run_status IN ('completed')),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_programming_runs_created ON programming_assistance_runs(created_at DESC, id DESC)",
    )),
)


def initialize_store() -> None:
    from .database import initialize_store as initialize
    initialize(MIGRATIONS)

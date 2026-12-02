"""Checksummed schema for Quality run history."""
from __future__ import annotations

from .database import Migration

MIGRATIONS = (
    Migration(1, "quality-run-history", (
        """CREATE TABLE quality_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_version TEXT NOT NULL,
            dataset_sha256 TEXT NOT NULL CHECK(length(dataset_sha256)=64),
            model_name TEXT NOT NULL,
            run_status TEXT NOT NULL CHECK(run_status IN ('completed','incomplete')),
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_quality_runs_created ON quality_runs(created_at DESC, id DESC)",
        "CREATE INDEX idx_quality_runs_dataset ON quality_runs(dataset_version, dataset_sha256)",
    )),
)


def initialize_store() -> None:
    from .database import initialize_store as initialize
    initialize(MIGRATIONS)

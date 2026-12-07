"""Experience-owned importers for legacy records and embedding cache."""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Callable

from .. import embedding_cache, records


LEGACY_DATA_TABLES = (
    "learning_experience_versions",
    "learning_experience_embeddings",
    "learning_experiences",
)


def import_legacy_experience_records(
    source: sqlite3.Connection,
    *,
    write_export: Callable[[str, dict], Path],
    expected_counts: dict[str, int],
) -> dict[str, int]:
    base_columns = (
        "id", "topic", "problem", "hypothesis", "status", "source_evidence_json",
        "test_plan_json", "test_results_json", "takeaway", "version", "created_at",
        "updated_at", "related_knowledge_id", "related_consensus_id", "originating_knowledge_id",
    )
    old_columns = {
        row[1] for row in source.execute("PRAGMA table_info(learning_experiences)")
    }
    selected_columns = tuple(column for column in base_columns if column in old_columns)
    if not selected_columns:
        raise RuntimeError("Legacy Experience record table has no compatible columns.")
    experiences = []
    for row in source.execute(
        "SELECT " + ",".join(selected_columns) + " FROM learning_experiences ORDER BY id"
    ):
        item = dict(zip(selected_columns, row))
        for optional in ("related_knowledge_id", "related_consensus_id", "originating_knowledge_id"):
            item.setdefault(optional, None)
        experiences.append(item)
    version_columns = (
        "id", "experience_id", "version", "topic", "problem", "hypothesis", "status",
        "source_evidence_json", "test_plan_json", "test_results_json", "takeaway", "created_at",
    )
    versions = [
        dict(zip(version_columns, row))
        for row in source.execute(
            "SELECT " + ",".join(version_columns) + " FROM learning_experience_versions ORDER BY id"
        )
    ]
    sequences = {}
    for source_table, target_table in (
        ("learning_experiences", "experience_records"),
        ("learning_experience_versions", "experience_versions"),
    ):
        sequence_row = source.execute(
            "SELECT seq FROM sqlite_sequence WHERE name=?", (source_table,)
        ).fetchone()
        sequences[target_table] = int(sequence_row[0]) if sequence_row else 0
    export_path = write_export(".experience-records.json", {
        "format": "experience-records-export",
        "version": 1,
        "records": experiences,
        "versions": versions,
        "sequences": sequences,
    })
    imported = records.import_records_export(str(export_path))
    if imported != expected_counts:
        raise RuntimeError("Legacy Experience record transfer failed row-count validation.")
    return imported


def import_legacy_experience_embeddings(
    source: sqlite3.Connection,
    *,
    write_export: Callable[[str, dict], Path],
    expected_count: int,
) -> int:
    # The reviewed legacy fingerprint predates the module-owned embedding
    # cache; the old table is expected to contain no rows at this migration.
    export_path = write_export(".experience-embeddings.json", {
        "format": "experience-embedding-export",
        "version": 1,
        "records": [],
    })
    imported = embedding_cache.import_legacy_embedding_export(str(export_path))
    if imported != expected_count or imported != 0:
        raise RuntimeError("Legacy Experience embedding cache did not match the reviewed empty-table contract.")
    return imported

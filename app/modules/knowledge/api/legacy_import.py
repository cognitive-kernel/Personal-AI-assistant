"""Knowledge-owned import of its legacy source-index records.

The Host supplies a read-only legacy connection and a versioned exchange-file
writer; this module owns table selection, serialization and import validation.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Callable

from .. import source_index


LEGACY_DATA_TABLES = ("knowledge_chunks", "knowledge_sources")


def import_legacy_source_index(
    source: sqlite3.Connection,
    *,
    write_export: Callable[[str, dict], Path],
    expected_counts: dict[str, int],
) -> dict[str, int]:
    source_columns = ("id", "url", "title", "content_hash", "license_note", "status", "fetched_at", "created_at")
    chunk_columns = ("id", "source_id", "chunk_index", "content", "embedding_json", "embedding_model")
    source_rows = [
        dict(zip(source_columns, row))
        for row in source.execute(
            "SELECT " + ",".join(source_columns) + " FROM knowledge_sources ORDER BY id"
        )
    ]
    chunk_rows = [
        dict(zip(chunk_columns, row))
        for row in source.execute(
            "SELECT " + ",".join(chunk_columns) + " FROM knowledge_chunks ORDER BY id"
        )
    ]
    sequences = {}
    for table in ("knowledge_sources", "knowledge_chunks"):
        sequence_row = source.execute(
            "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
        ).fetchone()
        sequences[table] = int(sequence_row[0]) if sequence_row else 0
    export_path = write_export(".knowledge-source-index.json", {
        "format": "knowledge-source-index-export",
        "version": 1,
        "sources": source_rows,
        "chunks": chunk_rows,
        "sequences": sequences,
    })
    imported = source_index.import_source_index_export(str(export_path))
    if imported != expected_counts:
        raise RuntimeError("Legacy Knowledge source-index transfer failed row-count validation.")
    return imported

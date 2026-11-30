"""Knowledge-owned schema registry for all Knowledge persistence.

Migration 1 is the original source-index schema and is kept byte-for-byte
compatible with its recorded checksum. New Knowledge repositories append here.
"""
from __future__ import annotations

from . import database

MIGRATIONS = (
    database.Migration(1, "knowledge-source-index", (
        """CREATE TABLE knowledge_sources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            license_note TEXT NOT NULL DEFAULT 'Reuse terms not independently reviewed; retain source attribution.',
            status TEXT NOT NULL DEFAULT 'indexed',
            fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE knowledge_chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source_id INTEGER NOT NULL REFERENCES knowledge_sources(id) ON DELETE CASCADE,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            embedding_json TEXT,
            embedding_model TEXT,
            UNIQUE(source_id, chunk_index)
        )""",
        "CREATE VIRTUAL TABLE knowledge_chunks_fts USING fts5(content)",
        "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)",
    )),
    database.Migration(2, "knowledge-factual-source-revalidation-history", (
        """CREATE TABLE knowledge_source_revalidation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            knowledge_id INTEGER NOT NULL CHECK(knowledge_id > 0),
            source_ref TEXT NOT NULL CHECK(length(trim(source_ref)) BETWEEN 1 AND 2048),
            outcome TEXT NOT NULL CHECK(outcome IN ('baseline','unchanged','changed','excerpt_missing','unavailable','blocked')),
            previous_content_sha256 TEXT CHECK(previous_content_sha256 IS NULL OR length(previous_content_sha256) = 64),
            current_content_sha256 TEXT CHECK(current_content_sha256 IS NULL OR length(current_content_sha256) = 64),
            evidence_excerpt_sha256 TEXT CHECK(evidence_excerpt_sha256 IS NULL OR length(evidence_excerpt_sha256) = 64),
            error_kind TEXT NOT NULL DEFAULT '',
            checked_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_knowledge_source_revalidation_claim ON knowledge_source_revalidation_history(knowledge_id, checked_at DESC, id DESC)",
        "CREATE INDEX idx_knowledge_source_revalidation_source ON knowledge_source_revalidation_history(source_ref, checked_at DESC, id DESC)",
    )),
)


def initialize_store() -> None:
    database.initialize_store(MIGRATIONS)

"""Private SQLite persistence for governed self-improvement proposals."""
from __future__ import annotations

import hashlib
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

_MIGRATION_VERSION = 1
_MIGRATION_NAME = "self-improvement-proposal-ledger"
_STATEMENTS = (
    """CREATE TABLE self_improvement_proposals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL CHECK(length(trim(title)) BETWEEN 1 AND 160),
        rationale TEXT NOT NULL CHECK(length(trim(rationale)) BETWEEN 1 AND 4000),
        patch_text TEXT NOT NULL,
        patch_sha256 TEXT NOT NULL CHECK(length(patch_sha256) = 64),
        status TEXT NOT NULL DEFAULT 'proposed' CHECK(status IN ('proposed','validated','approved_for_pr','rejected')),
        base_commit_sha TEXT NOT NULL CHECK(length(base_commit_sha) BETWEEN 40 AND 64),
        validation_report_json TEXT,
        static_check_json TEXT,
        static_checked_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        validated_at TEXT,
        approved_at TEXT,
        rejected_at TEXT
    )""",
    "CREATE INDEX idx_self_improvement_proposals_status ON self_improvement_proposals(status, updated_at DESC)",
    """CREATE TABLE self_improvement_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        proposal_id INTEGER NOT NULL REFERENCES self_improvement_proposals(id) ON DELETE CASCADE,
        event_type TEXT NOT NULL CHECK(event_type IN ('proposed','validated','static_checked','approved_for_pr','rejected')),
        actor TEXT NOT NULL CHECK(actor = 'local_user'),
        details_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX idx_self_improvement_events_proposal ON self_improvement_events(proposal_id, id)",
)


class ProposalStoreError(RuntimeError):
    """Raised when the private proposal database cannot be trusted."""


def database_path() -> Path:
    configured = os.getenv("SELF_IMPROVEMENT_DB_PATH")
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".self-improvement-module" / "self_improvement.sqlite3").resolve()


def _checksum() -> str:
    payload = "\n".join((_MIGRATION_NAME, *_STATEMENTS))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize_store() -> None:
    """Create the private schema, rejecting unknown untracked databases."""
    conn = connect()
    try:
        history_exists = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='self_improvement_migrations'").fetchone() is not None
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()
        if not history_exists and tables:
            raise ProposalStoreError("Self-improvement database contains an untracked schema; no changes were made.")
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""CREATE TABLE IF NOT EXISTS self_improvement_migrations (
            version INTEGER PRIMARY KEY, migration_name TEXT NOT NULL, checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        applied = conn.execute("SELECT migration_name, checksum FROM self_improvement_migrations WHERE version=?", (_MIGRATION_VERSION,)).fetchone()
        expected = (_MIGRATION_NAME, _checksum())
        if applied is None:
            if conn.execute("SELECT 1 FROM self_improvement_migrations LIMIT 1").fetchone() is not None:
                raise ProposalStoreError("Self-improvement migration history is incomplete.")
            for statement in _STATEMENTS:
                conn.execute(statement)
            conn.execute("INSERT INTO self_improvement_migrations(version,migration_name,checksum) VALUES(?,?,?)", (_MIGRATION_VERSION, *_checksum_row()))
        elif (applied["migration_name"], applied["checksum"]) != expected:
            raise ProposalStoreError("Self-improvement migration checksum mismatch; manual review required.")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _checksum_row() -> tuple[str, str]:
    return _MIGRATION_NAME, _checksum()
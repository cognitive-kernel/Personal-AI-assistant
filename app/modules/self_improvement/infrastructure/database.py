"""Private SQLite persistence for governed self-improvement proposals."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator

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


_DATABASE_PATH_PROVIDER: Callable[[], str | Path] | None = None
_DATABASE_PATH_LOCK = threading.RLock()


def configure_database_path(provider: Callable[[], str | Path] | None) -> None:
    """Allow the Host composition root to select a separate module-owned database file."""
    if provider is not None and not callable(provider):
        raise TypeError("Self-improvement database path provider must be callable.")
    global _DATABASE_PATH_PROVIDER
    with _DATABASE_PATH_LOCK:
        _DATABASE_PATH_PROVIDER = provider


def database_path() -> Path:
    configured = os.getenv("SELF_IMPROVEMENT_DB_PATH")
    if configured and configured.strip():
        return Path(configured).expanduser().resolve()
    with _DATABASE_PATH_LOCK:
        provider = _DATABASE_PATH_PROVIDER
    if provider is not None:
        supplied = provider()
        if not isinstance(supplied, (str, Path)):
            raise TypeError("Self-improvement database path provider must return a path.")
        return Path(supplied).expanduser().resolve()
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


def _schema_signature(conn: sqlite3.Connection) -> tuple[tuple[str, str, str, str], ...]:
    rows = conn.execute(
        """SELECT type,name,tbl_name,COALESCE(sql,'')
           FROM sqlite_master
           WHERE name NOT LIKE 'sqlite_%'
             AND name != 'self_improvement_migrations'
           ORDER BY type,name,tbl_name"""
    ).fetchall()
    return tuple((str(row[0]), str(row[1]), str(row[2]), str(row[3])) for row in rows)


def _expected_schema_signature() -> tuple[tuple[str, str, str, str], ...]:
    conn = sqlite3.connect(":memory:")
    try:
        for statement in _STATEMENTS:
            conn.execute(statement)
        return _schema_signature(conn)
    finally:
        conn.close()


def _validate_database(conn: sqlite3.Connection) -> None:
    if _schema_signature(conn) != _expected_schema_signature():
        raise ProposalStoreError(
            "Self-improvement schema does not match its migration contract; manual review required."
        )
    integrity = conn.execute("PRAGMA integrity_check").fetchone()
    if integrity is None or integrity[0] != "ok":
        raise ProposalStoreError("Self-improvement database integrity check failed.")
    if conn.execute("PRAGMA foreign_key_check").fetchone() is not None:
        raise ProposalStoreError("Self-improvement database contains foreign-key violations.")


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
        history = conn.execute(
            "SELECT version,migration_name,checksum FROM self_improvement_migrations ORDER BY version"
        ).fetchall()
        if len(history) > 1 or (history and int(history[0]["version"]) != _MIGRATION_VERSION):
            raise ProposalStoreError("Self-improvement migration history is incomplete or newer than this package.")
        expected = (_MIGRATION_NAME, _checksum())
        if not history:
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type IN ('table','index','view','trigger') "
                "AND name NOT LIKE 'sqlite_%' AND name != 'self_improvement_migrations' LIMIT 1"
            ).fetchone() is not None:
                raise ProposalStoreError("Self-improvement database contains untracked objects; no changes were made.")
            for statement in _STATEMENTS:
                conn.execute(statement)
            conn.execute(
                "INSERT INTO self_improvement_migrations(version,migration_name,checksum) VALUES(?,?,?)",
                (_MIGRATION_VERSION, *_checksum_row()),
            )
        elif (history[0]["migration_name"], history[0]["checksum"]) != expected:
            raise ProposalStoreError("Self-improvement migration checksum mismatch; manual review required.")
        _validate_database(conn)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def _checksum_row() -> tuple[str, str]:
    return _MIGRATION_NAME, _checksum()
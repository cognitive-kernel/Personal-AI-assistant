"""Private, versioned SQLite store for Chat's privacy-preserving research audit."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

_DB_ENV = "CHAT_MODULE_AUDIT_DB_PATH"
_DB_FILENAME = "chat-audit.sqlite3"
_MIGRATION_TABLE = "module_schema_migrations"


class ChatAuditDatabaseError(RuntimeError):
    pass


class UntrackedSchemaError(ChatAuditDatabaseError):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]

    @property
    def checksum(self) -> str:
        value = json.dumps(
            {"version": self.version, "name": self.name, "statements": self.statements},
            ensure_ascii=False, separators=(",", ":"),
        )
        return hashlib.sha256(value.encode("utf-8")).hexdigest()


_MIGRATIONS = (
    Migration(1, "privacy-preserving-chat-research-audit", (
        """CREATE TABLE IF NOT EXISTS chat_research_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query_sha256 TEXT NOT NULL,
            answer_sha256 TEXT NOT NULL,
            route TEXT NOT NULL,
            source_count INTEGER NOT NULL DEFAULT 0,
            sources_json TEXT NOT NULL,
            review_status TEXT NOT NULL,
            review_summary_json TEXT,
            memory_refs_json TEXT NOT NULL,
            duration_ms INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX IF NOT EXISTS idx_chat_research_runs_created ON chat_research_runs(created_at DESC,id DESC)",
        "CREATE INDEX IF NOT EXISTS idx_chat_research_runs_review ON chat_research_runs(review_status,created_at DESC)",
    )),
    Migration(2, "harden-chat-research-audit-constraints", (
        """CREATE TABLE chat_research_runs_v2 (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query_sha256 TEXT NOT NULL CHECK(length(query_sha256) = 64),
            answer_sha256 TEXT NOT NULL CHECK(length(answer_sha256) = 64),
            route TEXT NOT NULL CHECK(route IN ('technical_research')),
            source_count INTEGER NOT NULL CHECK(source_count >= 0),
            sources_json TEXT NOT NULL DEFAULT '[]',
            review_status TEXT NOT NULL CHECK(review_status IN (
                'no_sources','passed_model_assisted','passed_model_assisted_after_repair',
                'needs_review','review_unavailable','generation_failed'
            )),
            review_summary_json TEXT,
            memory_refs_json TEXT NOT NULL DEFAULT '[]',
            duration_ms INTEGER NOT NULL CHECK(duration_ms >= 0),
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE TABLE chat_research_runs_sequence_backup(seq INTEGER)",
        """INSERT INTO chat_research_runs_sequence_backup(seq)
           SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'""",
        """INSERT INTO chat_research_runs_v2(
            id,query_sha256,answer_sha256,route,source_count,sources_json,
            review_status,review_summary_json,memory_refs_json,duration_ms,created_at
        ) SELECT id,query_sha256,answer_sha256,route,source_count,sources_json,
                 review_status,review_summary_json,memory_refs_json,duration_ms,created_at
          FROM chat_research_runs ORDER BY id""",
        "DROP TABLE chat_research_runs",
        "ALTER TABLE chat_research_runs_v2 RENAME TO chat_research_runs",
        """UPDATE sqlite_sequence SET seq=MAX(seq,COALESCE(
            (SELECT MAX(seq) FROM chat_research_runs_sequence_backup),0
        )) WHERE name='chat_research_runs'""",
        """INSERT INTO sqlite_sequence(name,seq)
           SELECT 'chat_research_runs',MAX(seq) FROM chat_research_runs_sequence_backup
           WHERE NOT EXISTS (SELECT 1 FROM sqlite_sequence WHERE name='chat_research_runs')
             AND EXISTS (SELECT 1 FROM chat_research_runs_sequence_backup)""",
        "DROP TABLE chat_research_runs_sequence_backup",
        "CREATE INDEX idx_chat_research_runs_created ON chat_research_runs(created_at DESC,id DESC)",
        "CREATE INDEX idx_chat_research_runs_review ON chat_research_runs(review_status,created_at DESC)",
    )),
)


def database_path() -> Path:
    configured = os.getenv(_DB_ENV)
    if configured and configured.strip():
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".chat-module" / _DB_FILENAME).resolve()


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute("PRAGMA busy_timeout=30000")
    return connection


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
    conn = connect()
    try:
        has_history = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_MIGRATION_TABLE,),
        ).fetchone() is not None
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name<>?",
            (_MIGRATION_TABLE,),
        ).fetchall()
        if not has_history and tables:
            recognized_legacy = False
            if {str(row["name"]) for row in tables} == {"chat_research_runs"}:
                columns = tuple(
                    str(row["name"]) for row in conn.execute("PRAGMA table_info(chat_research_runs)")
                )
                expected_columns = (
                    "id","query_sha256","answer_sha256","route","source_count","sources_json",
                    "review_status","review_summary_json","memory_refs_json","duration_ms","created_at",
                )
                integrity = conn.execute("PRAGMA integrity_check").fetchone()
                recognized_legacy = columns == expected_columns and integrity is not None and integrity[0] == "ok"
            if not recognized_legacy:
                raise UntrackedSchemaError(
                    "Chat audit database contains an unrecognized schema; no changes were made."
                )
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {_MIGRATION_TABLE} (
            version INTEGER PRIMARY KEY,migration_name TEXT NOT NULL,checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        applied = {
            int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
            for row in conn.execute(
                f"SELECT version,migration_name,checksum FROM {_MIGRATION_TABLE}"
            )
        }
        for migration in _MIGRATIONS:
            expected = (migration.name, migration.checksum)
            if migration.version in applied:
                if applied[migration.version] != expected:
                    raise ChatAuditDatabaseError(
                        f"Chat audit migration {migration.version} checksum mismatch."
                    )
                continue
            if applied and migration.version <= max(applied):
                raise ChatAuditDatabaseError("Chat audit migration history is incomplete.")
            for statement in migration.statements:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_MIGRATION_TABLE}(version,migration_name,checksum) VALUES (?,?,?)",
                (migration.version,migration.name,migration.checksum),
            )
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def import_research_audit_export(export_path: str) -> int:
    """Import a versioned audit export without opening the Learning database."""
    import json

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Chat audit export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Chat audit export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Chat audit export is not valid UTF-8 JSON.") from exc
    columns = (
        "id","query_sha256","answer_sha256","route","source_count","sources_json",
        "review_status","review_summary_json","memory_refs_json","duration_ms","created_at",
    )
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records", "sequence"}
        or payload.get("format") != "chat-research-audit-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > 50000
        or isinstance(payload.get("sequence"), bool)
        or not isinstance(payload.get("sequence"), int)
        or payload["sequence"] < 0
    ):
        raise ValueError("Chat audit export contract is unsupported or invalid.")
    normalized = []
    for row in payload["records"]:
        if not isinstance(row, dict) or set(row) != set(columns):
            raise ValueError("Chat audit export contains an invalid record shape.")
        if isinstance(row["id"], bool) or not isinstance(row["id"], int) or row["id"] < 1:
            raise ValueError("Chat audit export contains an invalid record ID.")
        if isinstance(row["source_count"], bool) or not isinstance(row["source_count"], int) or row["source_count"] < 0:
            raise ValueError("Chat audit export contains an invalid source count.")
        if row["duration_ms"] is not None and (
            isinstance(row["duration_ms"], bool) or not isinstance(row["duration_ms"], int) or row["duration_ms"] < 0
        ):
            raise ValueError("Chat audit export contains an invalid duration.")
        for key in ("query_sha256", "answer_sha256"):
            if not isinstance(row[key], str) or len(row[key]) != 64:
                raise ValueError("Chat audit export contains an invalid hash.")
        for key in ("route", "sources_json", "review_status", "memory_refs_json", "created_at"):
            if not isinstance(row[key], str) or len(row[key]) > 20000:
                raise ValueError("Chat audit export contains invalid metadata.")
        if row["review_summary_json"] is not None and (
            not isinstance(row["review_summary_json"], str)
            or len(row["review_summary_json"]) > 20000
        ):
            raise ValueError("Chat audit export contains an invalid review summary.")
        normalized.append(tuple(row[key] for key in columns))
    if len({row[0] for row in normalized}) != len(normalized):
        raise ValueError("Chat audit export contains duplicate IDs.")

    initialize_store()
    with connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO chat_research_runs(
                    id,query_sha256,answer_sha256,route,source_count,sources_json,
                    review_status,review_summary_json,memory_refs_json,duration_ms,created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                """SELECT query_sha256,answer_sha256,route,source_count,sources_json,
                          review_status,review_summary_json,memory_refs_json,duration_ms,created_at
                   FROM chat_research_runs WHERE id=?""", (values[0],)
            ).fetchone()
            if stored is None or tuple(stored) != values[1:]:
                raise RuntimeError("Imported Chat audit row conflicts with module-owned audit data.")
        if payload["sequence"]:
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('chat_research_runs',?)",
                    (payload["sequence"],),
                )
            elif int(current[0]) < payload["sequence"]:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='chat_research_runs'",
                    (payload["sequence"],),
                )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("Chat audit database integrity validation failed.")
    return len(normalized)


def import_legacy_research_audit_database(source_path: str) -> int:
    """Transfer the former Learning-owned audit table into Chat's private store.

    The legacy database is opened read-only. Chat owns the source schema contract,
    export shape, destination import, and validation; the Host only invokes this
    public migration entrypoint during its compatibility upgrade.
    """
    import tempfile

    source_candidate = Path(source_path).expanduser()
    if source_candidate.is_symlink():
        raise ValueError("Legacy Learning database must not be a symbolic link.")
    source_file = source_candidate.resolve(strict=True)
    if not source_file.is_file():
        raise ValueError("Legacy Learning database must be a regular file.")
    uri = source_file.as_uri() + "?mode=ro"
    export_path = None
    try:
        with closing(sqlite3.connect(uri, uri=True, timeout=10)) as source:
            source.row_factory = sqlite3.Row
            source.execute("PRAGMA query_only=ON")
            source.execute("BEGIN")
            exists = source.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_research_runs'"
            ).fetchone()
            if exists is None:
                return 0
            columns = tuple(
                str(row[1]) for row in source.execute("PRAGMA table_info(chat_research_runs)")
            )
            expected_columns = (
                "id", "query_sha256", "answer_sha256", "route", "source_count",
                "sources_json", "review_status", "review_summary_json",
                "memory_refs_json", "duration_ms", "created_at",
            )
            if columns != expected_columns:
                raise ValueError("Legacy Chat research audit schema is not recognized; no data was changed.")
            records = [dict(row) for row in source.execute(
                "SELECT " + ",".join('"' + column + '"' for column in expected_columns)
                + " FROM chat_research_runs ORDER BY rowid"
            )]
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='chat_research_runs'"
            ).fetchone()
            sequence = int(sequence_row[0]) if sequence_row is not None else 0
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".json", delete=False
        ) as export:
            export_path = Path(export.name)
            json.dump({
                "format": "chat-research-audit-export",
                "version": 1,
                "records": records,
                "sequence": sequence,
            }, export, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
        imported = import_research_audit_export(str(export_path))
        if imported != len(records):
            raise RuntimeError("Legacy Chat research audit row-count validation failed.")
        return imported
    finally:
        if export_path is not None:
            export_path.unlink(missing_ok=True)

"""Module-owned SQLite persistence for Chat with checksummed transactional migrations."""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

_SETTINGS_MIGRATION_TABLE = "chat_module_migrations"
_SETTINGS_MIGRATION_NAME = "chat-conversation-history"
_SETTINGS_MIGRATION_VERSION = 1
_SETTINGS_MIGRATION_STATEMENTS = (
    """CREATE TABLE IF NOT EXISTS chat_conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS chat_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
        content TEXT NOT NULL,
        task_id INTEGER UNIQUE,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE TABLE IF NOT EXISTS chat_message_feedback (
        message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
        rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""",
    """CREATE INDEX IF NOT EXISTS idx_chat_messages_conversation_id
       ON chat_messages(conversation_id, id)""",
)
_LEGACY_IMPORT_TABLE = "chat_legacy_imports"
_LEGACY_IMPORT_CONTRACT_VERSION = 1
_LEGACY_IMPORT_MIGRATION_VERSION = 2
_LEGACY_IMPORT_MIGRATION_NAME = "legacy-settings-import-ledger-v1"
_LEGACY_IMPORT_MIGRATION_STATEMENTS = (
    """CREATE TABLE IF NOT EXISTS chat_legacy_imports (
        contract_version INTEGER NOT NULL,
        source_fingerprint TEXT NOT NULL,
        source_schema_version INTEGER,
        table_name TEXT NOT NULL,
        row_count INTEGER NOT NULL CHECK(row_count >= 0),
        row_sha256 TEXT NOT NULL,
        sequence_value INTEGER,
        imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(contract_version, source_fingerprint, table_name)
    )""",
)
_LEGACY_CONVERSATION_TABLES = (
    "chat_conversations",
    "chat_messages",
    "chat_message_feedback",
)


class ChatStorageError(RuntimeError):
    """Raised when the private Chat conversation store cannot be trusted."""


class UntrackedConversationSchemaError(ChatStorageError):
    """Raised when an existing database has an unknown, untracked schema."""



def _default_path(env_name: str, filename: str) -> Path:
    configured = os.environ.get(env_name)
    if configured:
        return Path(configured).expanduser().resolve()
    return (Path.home() / ".chat-module" / filename).resolve()


def _settings_checksum() -> str:
    payload = json.dumps(
        {
            "version": _SETTINGS_MIGRATION_VERSION,
            "name": _SETTINGS_MIGRATION_NAME,
            "statements": _SETTINGS_MIGRATION_STATEMENTS,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _legacy_conversation_schema_matches(
    connection: sqlite3.Connection,
    *,
    allow_extra_tables: bool = False,
) -> bool:
    expected_tables = set(_LEGACY_CONVERSATION_TABLES)
    tables = {
        str(row[0]) for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    if allow_extra_tables:
        if not expected_tables.issubset(tables):
            return False
    elif tables - {_SETTINGS_MIGRATION_TABLE, _LEGACY_IMPORT_TABLE} != expected_tables:
        return False

    expected_columns = {
        "chat_conversations": ("id", "title", "created_at", "updated_at"),
        "chat_messages": ("id", "conversation_id", "role", "content", "task_id", "created_at"),
        "chat_message_feedback": ("message_id", "rating", "updated_at"),
    }
    for table, columns in expected_columns.items():
        actual = tuple(
            str(row["name"]) for row in connection.execute(f"PRAGMA table_info({table})")
        )
        if actual != columns:
            return False

    def normalize_sql(value: str) -> str:
        return " ".join(value.casefold().split()).replace("create table if not exists ", "create table ")

    expected_ddl = {
        statement.split("(", 1)[0].split()[-1]: normalize_sql(statement)
        for statement in _SETTINGS_MIGRATION_STATEMENTS
        if statement.lstrip().casefold().startswith("create table")
    }
    for table, expected in expected_ddl.items():
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if row is None or normalize_sql(str(row["sql"])) != expected:
            return False

    expected_index = "idx_chat_messages_conversation_id"
    if connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='index' AND name=?", (expected_index,)
    ).fetchone() is None:
        return False

    message_fks = connection.execute("PRAGMA foreign_key_list(chat_messages)").fetchall()
    feedback_fks = connection.execute("PRAGMA foreign_key_list(chat_message_feedback)").fetchall()
    if not any(
        row["table"] == "chat_conversations"
        and row["from"] == "conversation_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in message_fks
    ):
        return False
    if not any(
        row["table"] == "chat_messages"
        and row["from"] == "message_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in feedback_fks
    ):
        return False
    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        return False
    for table in _LEGACY_CONVERSATION_TABLES:
        if connection.execute(f"PRAGMA foreign_key_check({table})").fetchone() is not None:
            return False

    if _LEGACY_IMPORT_TABLE in tables:
        expected_log_columns = (
            "contract_version", "source_fingerprint", "source_schema_version",
            "table_name", "row_count", "row_sha256", "sequence_value", "imported_at",
        )
        actual_log_columns = tuple(
            str(row["name"]) for row in connection.execute(
                f"PRAGMA table_info({_LEGACY_IMPORT_TABLE})"
            )
        )
        if actual_log_columns != expected_log_columns:
            return False
    return True


def _legacy_host_conversation_schema_matches(connection: sqlite3.Connection) -> bool:
    """Validate the exact pre-module Chat tables created by Host settings migrations v4-v5."""
    expected_tables = set(_LEGACY_CONVERSATION_TABLES)
    tables = {
        str(row[0]) for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    if not expected_tables.issubset(tables):
        return False

    expected_columns = {
        "chat_conversations": ("id", "title", "created_at", "updated_at"),
        "chat_messages": ("id", "conversation_id", "role", "content", "task_id", "created_at"),
        "chat_message_feedback": ("message_id", "rating", "updated_at"),
    }
    for table, columns in expected_columns.items():
        actual = tuple(
            str(row["name"]) for row in connection.execute(f"PRAGMA table_info({table})")
        )
        if actual != columns:
            return False

    def normalize_sql(value: str) -> str:
        return " ".join(value.casefold().split()).replace("create table if not exists ", "create table ")

    expected_ddl = {
        "chat_conversations": """CREATE TABLE chat_conversations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'گفتگوی جدید',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "chat_messages": """CREATE TABLE chat_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL REFERENCES chat_conversations(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
            content TEXT NOT NULL,
            task_id INTEGER UNIQUE,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "chat_message_feedback": """CREATE TABLE chat_message_feedback (
            message_id INTEGER PRIMARY KEY REFERENCES chat_messages(id) ON DELETE CASCADE,
            rating INTEGER NOT NULL CHECK(rating IN (-1, 1)),
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
    }
    for table, expected in expected_ddl.items():
        row = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if row is None or normalize_sql(str(row["sql"])) != normalize_sql(expected):
            return False

    expected_indexes = {
        "idx_chat_messages_conversation_id",
        "idx_chat_conversations_updated_at",
    }
    actual_indexes = {
        str(row[0]) for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='index'"
        )
    }
    if not expected_indexes.issubset(actual_indexes):
        return False

    message_fks = connection.execute("PRAGMA foreign_key_list(chat_messages)").fetchall()
    feedback_fks = connection.execute("PRAGMA foreign_key_list(chat_message_feedback)").fetchall()
    if not any(
        row["table"] == "chat_conversations"
        and row["from"] == "conversation_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in message_fks
    ):
        return False
    if not any(
        row["table"] == "chat_messages"
        and row["from"] == "message_id"
        and row["to"] == "id"
        and str(row["on_delete"]).upper() == "CASCADE"
        for row in feedback_fks
    ):
        return False
    if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        return False
    for table in _LEGACY_CONVERSATION_TABLES:
        if connection.execute(f"PRAGMA foreign_key_check({table})").fetchone() is not None:
            return False
    return True


def _migration_checksum(version: int, name: str, statements: tuple[str, ...]) -> str:
    payload = json.dumps(
        {"version": version, "name": name, "statements": statements},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _legacy_import_migration_checksum() -> str:
    return _migration_checksum(
        _LEGACY_IMPORT_MIGRATION_VERSION,
        _LEGACY_IMPORT_MIGRATION_NAME,
        _LEGACY_IMPORT_MIGRATION_STATEMENTS,
    )


def initialize_conversation_store() -> None:
    """Create or safely adopt the known legacy Chat schema with checksummed history."""
    path = _default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    try:
        has_history = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (_SETTINGS_MIGRATION_TABLE,),
        ).fetchone() is not None
        tables = {
            str(row["name"]) for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if not has_history and tables and not _legacy_conversation_schema_matches(conn):
            raise UntrackedConversationSchemaError(
                "Chat conversation database contains an unrecognized schema; no changes were made."
            )

        conn.execute("BEGIN IMMEDIATE")
        conn.execute(f"""CREATE TABLE IF NOT EXISTS {_SETTINGS_MIGRATION_TABLE} (
            version INTEGER PRIMARY KEY,
            migration_name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""")
        applied = {
            int(row["version"]): (str(row["migration_name"]), str(row["checksum"]))
            for row in conn.execute(
                f"SELECT version,migration_name,checksum FROM {_SETTINGS_MIGRATION_TABLE}"
            )
        }
        known_versions = {1, _LEGACY_IMPORT_MIGRATION_VERSION}
        if set(applied) - known_versions:
            raise ChatStorageError("Chat conversation migration history contains an unknown version.")

        expected_v1 = (_SETTINGS_MIGRATION_NAME, _settings_checksum())
        if 1 in applied:
            if applied[1] != expected_v1:
                raise ChatStorageError("Chat conversation migration checksum mismatch.")
        else:
            if applied:
                raise ChatStorageError("Chat conversation migration history is incomplete.")
            for statement in _SETTINGS_MIGRATION_STATEMENTS:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_SETTINGS_MIGRATION_TABLE}(version,migration_name,checksum) VALUES (?,?,?)",
                (1, _SETTINGS_MIGRATION_NAME, _settings_checksum()),
            )

        expected_v2 = (_LEGACY_IMPORT_MIGRATION_NAME, _legacy_import_migration_checksum())
        if _LEGACY_IMPORT_MIGRATION_VERSION in applied:
            if applied[_LEGACY_IMPORT_MIGRATION_VERSION] != expected_v2:
                raise ChatStorageError("Chat legacy-import migration checksum mismatch.")
        else:
            if 1 not in applied and not conn.execute(
                f"SELECT 1 FROM {_SETTINGS_MIGRATION_TABLE} WHERE version=1"
            ).fetchone():
                raise ChatStorageError("Chat legacy-import migration requires conversation schema v1.")
            for statement in _LEGACY_IMPORT_MIGRATION_STATEMENTS:
                conn.execute(statement)
            conn.execute(
                f"INSERT INTO {_SETTINGS_MIGRATION_TABLE}(version,migration_name,checksum) VALUES (?,?,?)",
                (_LEGACY_IMPORT_MIGRATION_VERSION, _LEGACY_IMPORT_MIGRATION_NAME, _legacy_import_migration_checksum()),
            )

        if not _legacy_conversation_schema_matches(conn):
            raise ChatStorageError("Chat conversation schema does not match its migration contract.")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def _connect(path: Path) -> Iterator[sqlite3.Connection]:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    try:
        yield connection
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    finally:
        connection.close()


def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _sqlite_sequence_value(connection: sqlite3.Connection, table: str) -> int | None:
    try:
        row = connection.execute(
            "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
        ).fetchone()
    except sqlite3.Error:
        return None
    return int(row[0]) if row is not None else None


def _table_stats(
    connection: sqlite3.Connection,
    table: str,
) -> tuple[int, str, int | None]:
    info = connection.execute(f"PRAGMA table_info({_quote_identifier(table)})").fetchall()
    columns = [str(row["name"]) for row in info]
    if not columns:
        raise ChatStorageError(f"Legacy Chat table {table!r} has no columns.")
    primary_key = [
        str(row["name"])
        for row in sorted(info, key=lambda item: int(item["pk"]))
        if int(row["pk"]) > 0
    ]
    order_by = primary_key or columns
    selected = ", ".join(_quote_identifier(column) for column in columns)
    ordering = ", ".join(_quote_identifier(column) for column in order_by)
    digest = hashlib.sha256()
    count = 0
    for row in connection.execute(
        f"SELECT {selected} FROM {_quote_identifier(table)} ORDER BY {ordering}"
    ):
        payload = json.dumps(
            [row[column] for column in columns],
            ensure_ascii=False,
            separators=(",", ":"),
        )
        digest.update(payload.encode("utf-8"))
        digest.update(b"\n")
        count += 1
    sequence_value = _sqlite_sequence_value(connection, table)
    digest.update(f"sqlite_sequence:{sequence_value}".encode("ascii"))
    return count, digest.hexdigest(), sequence_value


def _source_schema_version(connection: sqlite3.Connection) -> int | None:
    tables = {
        str(row[0]) for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
    }
    for table in ("schema_migrations", "settings_schema_migrations"):
        if table not in tables:
            continue
        columns = {
            str(row["name"]) for row in connection.execute(
                f"PRAGMA table_info({_quote_identifier(table)})"
            )
        }
        if "version" not in columns:
            continue
        row = connection.execute(
            f"SELECT MAX(version) FROM {_quote_identifier(table)}"
        ).fetchone()
        return int(row[0]) if row and row[0] is not None else None
    return None


def _set_sqlite_sequence(
    connection: sqlite3.Connection,
    table: str,
    sequence_value: int | None,
) -> None:
    if sequence_value is None:
        return
    row = connection.execute(
        "SELECT 1 FROM sqlite_sequence WHERE name=?", (table,)
    ).fetchone()
    if row is None:
        connection.execute(
            "INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)",
            (table, sequence_value),
        )
    else:
        connection.execute(
            "UPDATE sqlite_sequence SET seq=? WHERE name=?",
            (sequence_value, table),
        )


def migrate_legacy_conversation_store(source_path: str | Path | None = None) -> bool:
    """Copy the exact legacy Chat tables from a read-only Host DB into the private store."""
    raw_path = source_path or os.environ.get("CHAT_LEGACY_DB_PATH")
    if not raw_path:
        return False
    source_path = Path(raw_path).expanduser().resolve()
    target_path = _default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")
    if not source_path.is_file() or source_path == target_path:
        return False

    source_uri = source_path.as_uri() + "?mode=ro"
    source = sqlite3.connect(source_uri, uri=True, timeout=30)
    source.row_factory = sqlite3.Row
    try:
        source_tables = {
            str(row[0]) for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        if not (set(_LEGACY_CONVERSATION_TABLES) & source_tables):
            return False
        if not _legacy_host_conversation_schema_matches(source):
            raise UntrackedConversationSchemaError(
                "Legacy Host settings database has an unrecognized Chat schema; source data was not changed."
            )

        source_schema_version = _source_schema_version(source)
        source_stats = {
            table: _table_stats(source, table)
            for table in _LEGACY_CONVERSATION_TABLES
        }
        fingerprint_payload = {
            "contract_version": _LEGACY_IMPORT_CONTRACT_VERSION,
            "tables": {
                table: {
                    "row_count": stats[0],
                    "row_sha256": stats[1],
                    "sequence_value": stats[2],
                }
                for table, stats in source_stats.items()
            },
        }
        source_fingerprint = hashlib.sha256(
            json.dumps(
                fingerprint_payload,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
        ).hexdigest()

        initialize_conversation_store()
        with _connect(target_path) as target:
            imported = target.execute(
                f"""SELECT COUNT(*) FROM {_LEGACY_IMPORT_TABLE}
                    WHERE contract_version=? AND source_fingerprint=?""",
                (_LEGACY_IMPORT_CONTRACT_VERSION, source_fingerprint),
            ).fetchone()[0]
            if imported:
                for table, expected_stats in source_stats.items():
                    logged = target.execute(
                        f"""SELECT row_count,row_sha256,sequence_value
                            FROM {_LEGACY_IMPORT_TABLE}
                            WHERE contract_version=? AND source_fingerprint=? AND table_name=?""",
                        (_LEGACY_IMPORT_CONTRACT_VERSION, source_fingerprint, table),
                    ).fetchone()
                    if logged is None or (
                        int(logged["row_count"]),
                        str(logged["row_sha256"]),
                        int(logged["sequence_value"]) if logged["sequence_value"] is not None else None,
                    ) != expected_stats:
                        raise ChatStorageError("Previously imported Chat source no longer matches its migration ledger.")
                return False

            source_total = sum(stats[0] for stats in source_stats.values())
            target_total = sum(
                int(target.execute(f"SELECT COUNT(*) FROM {_quote_identifier(table)}").fetchone()[0])
                for table in _LEGACY_CONVERSATION_TABLES
            )
            if source_total == 0 and target_total:
                return False
            if source_total == 0:
                target.execute("BEGIN IMMEDIATE")
                for table, (row_count, row_sha256, sequence_value) in source_stats.items():
                    _set_sqlite_sequence(target, table, sequence_value)
                    target.execute(
                        f"""INSERT INTO {_LEGACY_IMPORT_TABLE}(
                            contract_version,source_fingerprint,source_schema_version,
                            table_name,row_count,row_sha256,sequence_value
                        ) VALUES (?,?,?,?,?,?,?)""",
                        (
                            _LEGACY_IMPORT_CONTRACT_VERSION, source_fingerprint,
                            source_schema_version, table, row_count, row_sha256, sequence_value,
                        ),
                    )
                target.commit()
                return False
            if target_total:
                raise ChatStorageError(
                    "Private Chat store already contains data; refusing an unsafe legacy merge. "
                    "Both databases were left unchanged."
                )

            target.execute("BEGIN IMMEDIATE")
            for table, (row_count, row_sha256, sequence_value) in source_stats.items():
                columns = [
                    str(row["name"]) for row in source.execute(
                        f"PRAGMA table_info({_quote_identifier(table)})"
                    )
                ]
                quoted_columns = ", ".join(_quote_identifier(column) for column in columns)
                placeholders = ", ".join("?" for _ in columns)
                source_rows = source.execute(
                    f"SELECT {quoted_columns} FROM {_quote_identifier(table)}"
                )
                target.executemany(
                    f"INSERT INTO {_quote_identifier(table)}({quoted_columns}) VALUES ({placeholders})",
                    (
                        tuple(row[column] for column in columns)
                        for row in source_rows
                    ),
                )
                _set_sqlite_sequence(target, table, sequence_value)
                actual_stats = _table_stats(target, table)
                if actual_stats != (row_count, row_sha256, sequence_value):
                    raise ChatStorageError(
                        f"Legacy Chat table {table!r} failed row-count/checksum verification."
                    )
                target.execute(
                    f"""INSERT INTO {_LEGACY_IMPORT_TABLE}(
                        contract_version,source_fingerprint,source_schema_version,
                        table_name,row_count,row_sha256,sequence_value
                    ) VALUES (?,?,?,?,?,?,?)""",
                    (
                        _LEGACY_IMPORT_CONTRACT_VERSION, source_fingerprint,
                        source_schema_version, table, row_count, row_sha256, sequence_value,
                    ),
                )
            target.commit()
        return True
    finally:
        source.close()


@contextmanager
def _default_settings_connection():
    initialize_conversation_store()
    with _connect(_default_path("CHAT_MODULE_DB_PATH", "chat.sqlite3")) as connection:
        yield connection


def configure(
    legacy_source_path: str | Path | None = None,
    *,
    database_path: str | Path | None = None,
) -> None:
    """Initialize the private store and import legacy rows through the versioned file boundary."""
    if database_path is not None:
        os.environ["CHAT_MODULE_DB_PATH"] = str(Path(database_path).expanduser())
    initialize_conversation_store()
    migrate_legacy_conversation_store(legacy_source_path)


def settings_connection():
    return _default_settings_connection()

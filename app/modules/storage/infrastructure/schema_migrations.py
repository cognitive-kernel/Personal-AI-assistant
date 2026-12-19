"""Transactional, versioned SQLite schema migration primitives.

Existing schemas are never adopted automatically: explicit baseline adoption
requires an exact match with a reviewed schema fingerprint.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from dataclasses import dataclass
from typing import Iterable

_HISTORY_TABLE = "schema_migrations"
_HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")


class MigrationError(RuntimeError):
    """Base error for migration history or application failures."""


class UntrackedSchemaError(MigrationError):
    """Raised when a database has schema but no trusted migration history."""


@dataclass(frozen=True)
class Migration:
    version: int
    migration_id: str
    statements: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if isinstance(self.version, bool) or not isinstance(self.version, int) or self.version < 1:
            raise ValueError("Migration version must be a positive integer.")
        if not isinstance(self.migration_id, str) or not self.migration_id.strip():
            raise ValueError("Migration ID must be a non-empty string.")
        if not isinstance(self.statements, tuple) or any(
            not isinstance(statement, str) or not statement.strip()
            for statement in self.statements
        ):
            raise ValueError("Migration statements must be a tuple of non-empty SQL strings.")

    @property
    def checksum(self) -> str:
        payload = json.dumps(
            {
                "version": self.version,
                "migration_id": self.migration_id,
                "statements": [statement.strip() for statement in self.statements],
            },
            ensure_ascii=False,
            separators=(",", ":"),
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _split_table_definitions(body: str) -> list[str]:
    definitions: list[str] = []
    start = 0
    depth = 0
    quote: str | None = None
    bracket_quote = False
    index = 0
    while index < len(body):
        char = body[index]
        if bracket_quote:
            if char == "]":
                bracket_quote = False
        elif quote is not None:
            if char == quote:
                if index + 1 < len(body) and body[index + 1] == quote:
                    index += 1
                else:
                    quote = None
        elif char == "[":
            bracket_quote = True
        elif char in {"'", '"', "`"}:
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
        elif char == "," and depth == 0:
            definitions.append(body[start:index].strip())
            start = index + 1
        index += 1
    tail = body[start:].strip()
    if tail:
        definitions.append(tail)
    return definitions


def _table_body(sql: str) -> str:
    quote: str | None = None
    bracket_quote = False
    start = -1
    depth = 0
    index = 0
    while index < len(sql):
        char = sql[index]
        if bracket_quote:
            if char == "]":
                bracket_quote = False
        elif quote is not None:
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    index += 1
                else:
                    quote = None
        elif char == "[":
            bracket_quote = True
        elif char in {"'", '"', "`"}:
            quote = char
        elif char == "(":
            if start < 0:
                start = index + 1
                depth = 1
            else:
                depth += 1
        elif char == ")" and start >= 0:
            depth -= 1
            if depth == 0:
                return sql[start:index]
        index += 1
    raise MigrationError("Could not parse CREATE TABLE SQL while fingerprinting schema.")


def _normalize_sql(sql: str) -> str:
    """Collapse formatting whitespace outside quoted values and normalize IF NOT EXISTS."""
    sql = re.sub(
        r"(?i)^(CREATE\s+(?:UNIQUE\s+)?(?:INDEX|TABLE|VIEW|TRIGGER)\s+)IF NOT EXISTS\b",
        r"\1",
        sql.strip(),
        count=1,
    )
    output: list[str] = []
    quote: str | None = None
    bracket_quote = False
    pending_space = False
    index = 0
    while index < len(sql):
        char = sql[index]
        if bracket_quote:
            output.append(char)
            if char == "]":
                bracket_quote = False
        elif quote is not None:
            output.append(char)
            if char == quote:
                if index + 1 < len(sql) and sql[index + 1] == quote:
                    output.append(sql[index + 1])
                    index += 1
                else:
                    quote = None
        elif char == "[":
            if pending_space and output and output[-1] not in {" ", "("}:
                output.append(" ")
            pending_space = False
            output.append(char)
            bracket_quote = True
        elif char in {"'", '"', "`"}:
            if pending_space and output and output[-1] not in {" ", "("}:
                output.append(" ")
            pending_space = False
            output.append(char)
            quote = char
        elif char.isspace():
            pending_space = True
        else:
            if pending_space and output and output[-1] not in {" ", "(", "."} and char not in {")", ",", ".", "("}:
                output.append(" ")
            pending_space = False
            output.append(char)
        index += 1
    return "".join(output).strip()


def _canonical_table_definition(name: str, sql: str) -> str:
    definitions = _split_table_definitions(_table_body(sql))
    column_definitions: list[tuple[str, str]] = []
    table_constraints: list[str] = []
    constraint_prefix = re.compile(r"(?i)^(?:CONSTRAINT\b|PRIMARY\s+KEY\b|UNIQUE\b|CHECK\s*\(|FOREIGN\s+KEY\b)")
    for definition in definitions:
        normalized = _normalize_sql(definition)
        if constraint_prefix.match(normalized):
            table_constraints.append(normalized)
            continue
        match = re.match(r'^(?:"([^"]+)"|\[([^]]+)\]|([A-Za-z_][A-Za-z0-9_]*))', normalized)
        if match is None:
            raise MigrationError(f"Could not identify a column in table {name}.")
        column_name = next(group for group in match.groups() if group is not None)
        column_definitions.append((column_name.casefold(), normalized))
    columns = [definition for _, definition in sorted(column_definitions)]
    constraints = sorted(table_constraints, key=str.casefold)
    return f"TABLE {name} ({', '.join(columns + constraints)})"


def schema_fingerprint(
    connection: sqlite3.Connection, *, history_table: str = _HISTORY_TABLE
) -> str:
    """Hash logical SQLite schema, ignoring column order and harmless DDL formatting."""
    rows = connection.execute(
        """
        SELECT type, name, tbl_name, COALESCE(sql, '')
        FROM sqlite_master
        WHERE name NOT LIKE 'sqlite_%' AND name != ?
          AND type IN ('table', 'index', 'view', 'trigger')
        ORDER BY type, name, tbl_name
        """,
        (history_table,),
    ).fetchall()
    canonical: list[tuple[str, str, str, str]] = []
    for item_type, name, table_name, sql in rows:
        if item_type == "table":
            definition = _canonical_table_definition(name, sql)
        else:
            definition = _normalize_sql(sql)
        canonical.append((item_type, name, table_name, definition))
    encoded = json.dumps(canonical, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _has_user_schema(connection: sqlite3.Connection) -> bool:
    row = connection.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type IN ('table', 'index', 'view', 'trigger')
          AND name NOT LIKE 'sqlite_%' AND name != ?
        LIMIT 1
        """,
        (_HISTORY_TABLE,),
    ).fetchone()
    return row is not None


def _has_history_table(connection: sqlite3.Connection) -> bool:
    return connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (_HISTORY_TABLE,),
    ).fetchone() is not None


def _validate_history_table(connection: sqlite3.Connection) -> None:
    """Reject drift in the migration ledger itself before trusting its contents."""
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
        (_HISTORY_TABLE,),
    ).fetchone()
    expected_sql = """
        CREATE TABLE schema_migrations (
            version INTEGER PRIMARY KEY CHECK(version > 0),
            migration_id TEXT NOT NULL UNIQUE,
            checksum TEXT NOT NULL CHECK(length(checksum) = 64),
            baseline_fingerprint TEXT,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """
    if row is None or not row[0] or _normalize_sql(row[0]) != _normalize_sql(expected_sql):
        raise MigrationError("Migration history schema is incompatible; manual review is required.")
    unexpected_objects = connection.execute(
        """
        SELECT type, name FROM sqlite_master
        WHERE tbl_name=? AND type IN ('index', 'trigger') AND sql IS NOT NULL
        """,
        (_HISTORY_TABLE,),
    ).fetchall()
    if unexpected_objects:
        raise MigrationError("Migration history schema is incompatible; manual review is required.")


def _create_history_table(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE schema_migrations (
            version INTEGER PRIMARY KEY CHECK(version > 0),
            migration_id TEXT NOT NULL UNIQUE,
            checksum TEXT NOT NULL CHECK(length(checksum) = 64),
            baseline_fingerprint TEXT,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )


def _validate_integrity(connection: sqlite3.Connection) -> None:
    integrity = [row[0] for row in connection.execute("PRAGMA integrity_check").fetchall()]
    if integrity != ["ok"]:
        raise MigrationError(f"SQLite integrity check failed: {integrity[:5]}")
    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise MigrationError(f"SQLite foreign-key check failed: {len(violations)} violation(s)")


def record_baseline(
    connection: sqlite3.Connection,
    *,
    migration: Migration,
    expected_fingerprint: str,
) -> Migration:
    """Adopt an existing schema as a migration only after exact fingerprint match."""
    if connection.in_transaction:
        raise ValueError("record_baseline requires a connection with no active transaction.")
    if not isinstance(migration, Migration):
        raise TypeError("migration must be a Migration instance.")
    if _has_history_table(connection):
        raise MigrationError("Migration history already exists; baseline adoption is not allowed.")
    if not _HEX_SHA256.fullmatch(expected_fingerprint):
        raise ValueError("Expected fingerprint must be a lowercase SHA-256 hex digest.")
    _validate_integrity(connection)
    if schema_fingerprint(connection) != expected_fingerprint:
        raise UntrackedSchemaError(
            "Legacy schema fingerprint does not match the reviewed baseline; refusing adoption."
        )
    try:
        connection.execute("BEGIN IMMEDIATE")
        _create_history_table(connection)
        connection.execute(
            """INSERT INTO schema_migrations(
                   version, migration_id, checksum, baseline_fingerprint
               ) VALUES (?, ?, ?, ?)""",
            (migration.version, migration.migration_id, migration.checksum, expected_fingerprint),
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return migration


def _registered_schema_fingerprint(migrations: tuple[Migration, ...], version: int) -> str:
    """Reconstruct the registered schema for a version without migration metadata."""
    connection = sqlite3.connect(":memory:")
    try:
        for migration in migrations:
            if migration.version > version:
                break
            for statement in migration.statements:
                connection.execute(statement)
        return schema_fingerprint(connection)
    finally:
        connection.close()


class MigrationRunner:
    """Apply application-owned SQL migrations in order and verify immutable history."""

    def __init__(
        self,
        migrations: Iterable[Migration],
        *,
        accepted_schema_fingerprints: dict[int, Iterable[str]] | None = None,
    ) -> None:
        self.migrations = tuple(migrations)
        versions = [migration.version for migration in self.migrations]
        ids = [migration.migration_id for migration in self.migrations]
        if versions != sorted(set(versions)):
            raise ValueError("Migration versions must be unique and strictly increasing.")
        if len(ids) != len(set(ids)):
            raise ValueError("Migration IDs must be unique.")
        accepted = accepted_schema_fingerprints or {}
        known_versions = set(versions)
        self.accepted_schema_fingerprints: dict[int, frozenset[str]] = {}
        for version, fingerprints in accepted.items():
            if isinstance(version, bool) or not isinstance(version, int) or version not in known_versions:
                raise ValueError("Accepted schema fingerprints must target a registered migration version.")
            values = frozenset(fingerprints)
            if any(not isinstance(value, str) or not _HEX_SHA256.fullmatch(value) for value in values):
                raise ValueError("Accepted schema fingerprints must be lowercase SHA-256 digests.")
            self.accepted_schema_fingerprints[version] = values

    def apply(self, connection: sqlite3.Connection) -> int:
        """Apply pending migrations. Return the latest applied version, or zero."""
        if connection.in_transaction:
            raise ValueError("MigrationRunner.apply requires a connection with no active transaction.")
        if not self.migrations:
            raise ValueError("At least one migration must be registered.")

        history_exists = _has_history_table(connection)
        user_schema_exists = _has_user_schema(connection)
        if not history_exists and user_schema_exists:
            raise UntrackedSchemaError(
                "Database has schema but no migration history; fingerprint and explicitly baseline it first."
            )
        if history_exists:
            _validate_history_table(connection)
            rows = connection.execute(
                "SELECT version, migration_id, checksum, baseline_fingerprint "
                "FROM schema_migrations ORDER BY version"
            ).fetchall()
            if not rows and user_schema_exists:
                raise UntrackedSchemaError(
                    "Database has schema but an empty migration history; explicit baseline is required."
                )
        else:
            rows = []

        registry = {migration.version: migration for migration in self.migrations}
        current_version = 0
        if rows:
            versions = [int(row[0]) for row in rows]
            if versions != sorted(set(versions)):
                raise MigrationError("Migration history contains duplicate or unordered versions.")
            first = registry.get(versions[0])
            first_baseline = rows[0][3]
            if versions[0] != 1 and first_baseline is None:
                raise MigrationError("Migration history has a gap before its first version.")
            if first_baseline is not None and not _HEX_SHA256.fullmatch(first_baseline):
                raise MigrationError("Migration baseline fingerprint is invalid.")
            if any(row[3] is not None for row in rows[1:]):
                raise MigrationError("Only the first recorded migration may be a baseline.")
            for previous, version in zip(versions, versions[1:]):
                if version != previous + 1:
                    raise MigrationError("Migration history contains a version gap.")
            for row in rows:
                version = int(row[0])
                migration = registry.get(version)
                if migration is None:
                    raise MigrationError(f"Applied migration version {version} is not registered.")
                if migration.migration_id != row[1]:
                    raise MigrationError(f"Migration ID changed for version {version}.")
                if migration.checksum != row[2]:
                    raise MigrationError(f"Migration checksum changed for version {version}.")
            current_version = versions[-1]
            if first_baseline is not None and current_version == versions[0]:
                if schema_fingerprint(connection) != first_baseline:
                    raise MigrationError("Legacy schema changed after baseline adoption; refusing migration.")
            expected_fingerprint = _registered_schema_fingerprint(self.migrations, current_version)
            actual_fingerprint = schema_fingerprint(connection)
            accepted_fingerprints = self.accepted_schema_fingerprints.get(current_version, frozenset())
            if actual_fingerprint != expected_fingerprint and actual_fingerprint not in accepted_fingerprints:
                raise MigrationError(
                    "Live schema does not match the registered migration history; "
                    "refusing automatic repair."
                )

        pending = [migration for migration in self.migrations if migration.version > current_version]
        if not pending:
            return current_version
        expected_next = current_version + 1
        for migration in pending:
            if migration.version != expected_next:
                raise MigrationError(f"Expected migration version {expected_next}, found {migration.version}.")
            expected_next += 1

        try:
            connection.execute("BEGIN IMMEDIATE")
            if not history_exists:
                _create_history_table(connection)
            for migration in pending:
                for statement in migration.statements:
                    connection.execute(statement)
                connection.execute(
                    """INSERT INTO schema_migrations(
                           version, migration_id, checksum, baseline_fingerprint
                       ) VALUES (?, ?, ?, NULL)""",
                    (migration.version, migration.migration_id, migration.checksum),
                )
            _validate_integrity(connection)
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        return pending[-1].version

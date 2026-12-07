"""Reviewed, versioned SQLite schema definitions and safe legacy initialization.

Application startup uses this registry. Legacy schemas are adopted only after
matching a reviewed canonical fingerprint; unknown schemas fail closed.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from app.schema_migrations import (
    Migration,
    MigrationRunner,
    UntrackedSchemaError,
    record_baseline,
    schema_fingerprint,
)

from app.modules.sandbox.api.legacy_schema import LEGACY_MIGRATIONS as SANDBOX_LEGACY_MIGRATIONS
from app.modules.experience.api.legacy_schema import LEGACY_MIGRATIONS as EXPERIENCE_LEGACY_MIGRATIONS
from app.modules.chat.api.legacy_schema import LEGACY_MIGRATIONS as CHAT_LEGACY_MIGRATIONS

from app.modules.learning.api.learning_legacy_schema import LEGACY_MIGRATIONS as LEARNING_OWNED_LEGACY_MIGRATIONS
from app.modules.experience.api.learning_legacy_schema import LEGACY_MIGRATIONS as EXPERIENCE_LEARNING_LEGACY_MIGRATIONS
from app.modules.chat.api.learning_legacy_schema import LEGACY_MIGRATIONS as CHAT_LEARNING_LEGACY_MIGRATIONS
from app.modules.knowledge.api.learning_legacy_schema import LEGACY_MIGRATIONS as KNOWLEDGE_LEARNING_LEGACY_MIGRATIONS
from app.modules.task_runtime.api.learning_legacy_schema import LEGACY_MIGRATIONS as TASK_RUNTIME_LEARNING_LEGACY_MIGRATIONS
from app.modules.llm_runtime.api.learning_legacy_schema import LEGACY_MIGRATIONS as LLM_RUNTIME_LEARNING_LEGACY_MIGRATIONS
from app.modules.self_improvement.api.learning_legacy_schema import LEGACY_MIGRATIONS as SELF_IMPROVEMENT_LEARNING_LEGACY_MIGRATIONS


SETTINGS_MIGRATIONS = tuple(
    Migration(version, name, statements)
    for version, name, statements in sorted(
        (
            (1, "settings-initial", (
                """CREATE TABLE settings (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )""",
            )),
            *SANDBOX_LEGACY_MIGRATIONS,
            *EXPERIENCE_LEGACY_MIGRATIONS,
            *CHAT_LEGACY_MIGRATIONS,
        ),
        key=lambda item: item[0],
    )
)

_HOST_LEARNING_MIGRATIONS = (
Migration(
        1,
        "learning-initial",
        (
            """CREATE TABLE learning_paths (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                curriculum_slug TEXT NOT NULL UNIQUE,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_path_topics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path_id INTEGER NOT NULL REFERENCES learning_paths(id) ON DELETE CASCADE,
                topic TEXT NOT NULL,
                position INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                latest_score REAL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(path_id, topic),
                UNIQUE(path_id, position)
            )""",
            """CREATE TABLE learning_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                status TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                lesson TEXT,
                assessment_json TEXT,
                error TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                evidence_type TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                content_hash TEXT,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE learning_source_text (
                job_id INTEGER PRIMARY KEY REFERENCES learning_jobs(id) ON DELETE CASCADE,
                content TEXT NOT NULL
            )""",
            """CREATE TABLE knowledge_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT NOT NULL,
                content TEXT NOT NULL,
                source_kind TEXT NOT NULL,
                version INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'unverified',
                job_id INTEGER NOT NULL UNIQUE REFERENCES learning_jobs(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(topic, version)
            )""",
            """CREATE TABLE assessment_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                answers_json TEXT NOT NULL,
                score REAL NOT NULL,
                correct_count INTEGER NOT NULL,
                question_count INTEGER NOT NULL,
                scoring_method TEXT NOT NULL DEFAULT 'normalized_exact_match',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE lesson_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER NOT NULL REFERENCES learning_jobs(id) ON DELETE CASCADE,
                outcomes_json TEXT NOT NULL,
                value_rating INTEGER NOT NULL CHECK(value_rating BETWEEN 1 AND 5),
                takeaway TEXT NOT NULL DEFAULT '',
                issues TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            """CREATE TABLE task_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_type TEXT NOT NULL CHECK(length(trim(task_type)) > 0),
                payload_json TEXT NOT NULL,
                priority INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'queued'
                    CHECK(status IN ('queued','running','pause_requested','paused',
                                     'cancel_requested','cancelled','succeeded','failed')),
                attempts INTEGER NOT NULL DEFAULT 0 CHECK(attempts >= 0),
                max_attempts INTEGER NOT NULL DEFAULT 1 CHECK(max_attempts >= 1),
                checkpoint_json TEXT,
                result_json TEXT,
                error TEXT,
                scheduled_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                lease_owner TEXT,
                lease_expires_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
            "CREATE INDEX idx_learning_jobs_status ON learning_jobs(status)",
            "CREATE INDEX idx_knowledge_topic ON knowledge_items(topic, version DESC)",
            "CREATE INDEX idx_assessment_attempts_job ON assessment_attempts(job_id, id DESC)",
            "CREATE INDEX idx_lesson_reviews_job ON lesson_reviews(job_id, id DESC)",
            "CREATE INDEX idx_path_topics_status ON learning_path_topics(path_id, status, position)",
            "CREATE INDEX idx_task_queue_ready ON task_queue(status, scheduled_at, priority DESC, id)",
            "CREATE INDEX idx_task_queue_lease ON task_queue(status, lease_expires_at)",
        ),
    ),
    Migration(
        3,
        "learning-path-topic-and-task-idempotency",
        (
            "ALTER TABLE learning_jobs ADD COLUMN path_topic_id INTEGER REFERENCES learning_path_topics(id) ON DELETE SET NULL",
            "ALTER TABLE task_queue ADD COLUMN dedupe_key TEXT",
            "CREATE INDEX idx_learning_jobs_path_topic ON learning_jobs(path_topic_id, status)",
            "CREATE UNIQUE INDEX idx_task_queue_dedupe_key ON task_queue(dedupe_key) WHERE dedupe_key IS NOT NULL",
        ),
    ),
    Migration(
        14,
        "preserve-legacy-research-feedback-data",
        (
            """CREATE TABLE chat_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                query TEXT NOT NULL,
                answer TEXT NOT NULL,
                rating TEXT NOT NULL CHECK(rating IN ('helpful','unhelpful')),
                correction TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )""",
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
            "CREATE INDEX idx_chat_feedback_rating ON chat_feedback(rating, id DESC)",
            "CREATE INDEX idx_knowledge_chunks_source ON knowledge_chunks(source_id, chunk_index)",
        ),
    ),
    Migration(
        34,
        "multi-evidence-temporary-knowledge-review",
        (
            """CREATE TABLE knowledge_candidate_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_id INTEGER NOT NULL REFERENCES temporary_knowledge_candidates(id) ON DELETE CASCADE,
                candidate_sha256 TEXT NOT NULL CHECK(length(candidate_sha256) = 64),
                review_kind TEXT NOT NULL CHECK(review_kind IN ('source','ai_review','test_review')),
                verdict TEXT NOT NULL CHECK(verdict IN ('supports','contradicts','inconclusive')),
                reviewer_id TEXT NOT NULL CHECK(length(trim(reviewer_id)) BETWEEN 1 AND 200),
                model_id TEXT,
                source_url TEXT,
                source_host TEXT,
                source_sha256 TEXT CHECK(source_sha256 IS NULL OR length(source_sha256) = 64),
                input_sha256 TEXT CHECK(input_sha256 IS NULL OR length(input_sha256) = 64),
                output_sha256 TEXT CHECK(output_sha256 IS NULL OR length(output_sha256) = 64),
                note TEXT NOT NULL CHECK(length(trim(note)) BETWEEN 20 AND 2000),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK(
                    (review_kind = 'source' AND source_url IS NOT NULL
                     AND substr(source_url, 1, 8) = 'https://'
                     AND source_host IS NOT NULL AND source_sha256 IS NOT NULL)
                    OR review_kind <> 'source'
                ),
                CHECK(review_kind <> 'ai_review' OR
                      (model_id IS NOT NULL AND input_sha256 IS NOT NULL AND output_sha256 IS NOT NULL)),
                CHECK(review_kind <> 'test_review' OR
                      (input_sha256 IS NOT NULL AND output_sha256 IS NOT NULL))
            )""",
            "CREATE INDEX idx_candidate_reviews_candidate ON knowledge_candidate_reviews(candidate_id, created_at DESC, id DESC)",
            "CREATE INDEX idx_candidate_reviews_verdict ON knowledge_candidate_reviews(candidate_id, verdict, review_kind)",
            "ALTER TABLE learning_experiences ADD COLUMN originating_knowledge_id INTEGER REFERENCES knowledge_items(id) ON DELETE SET NULL",
            "CREATE INDEX idx_experiences_originating_knowledge ON learning_experiences(originating_knowledge_id, id DESC)",
        ),
    ),
    
)

_LEGACY_LEARNING_MIGRATION_SPECS = (
    *LEARNING_OWNED_LEGACY_MIGRATIONS,
    *EXPERIENCE_LEARNING_LEGACY_MIGRATIONS,
    *CHAT_LEARNING_LEGACY_MIGRATIONS,
    *KNOWLEDGE_LEARNING_LEGACY_MIGRATIONS,
    *TASK_RUNTIME_LEGACY_MIGRATIONS,
    *LLM_RUNTIME_LEGACY_MIGRATIONS,
    *SELF_IMPROVEMENT_LEGACY_MIGRATIONS,
    *((migration.version, migration.name, migration.statements) for migration in _HOST_LEARNING_MIGRATIONS),
)

LEARNING_MIGRATIONS = tuple(
    Migration(version, name, statements)
    for version, name, statements in sorted(
        _LEGACY_LEARNING_MIGRATION_SPECS, key=lambda item: item[0]
    )
)



def _quote_identifier(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _table_data_fingerprint(connection: sqlite3.Connection, table: str) -> str:
    """Hash one table's ordered values without exposing user data in logs."""
    digest = hashlib.sha256()
    cursor = connection.execute(
        f"SELECT * FROM {_quote_identifier(table)} ORDER BY rowid"
    )
    while True:
        rows = cursor.fetchmany(500)
        if not rows:
            break
        for row in rows:
            canonical = tuple(
                ("bytes", value.hex()) if isinstance(value, bytes)
                else (type(value).__name__, value)
                for value in row
            )
            encoded = repr(canonical).encode("utf-8", errors="surrogatepass")
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
    return digest.hexdigest()


def _migrate_recognized_legacy_learning_database(
    target: Path,
    migrations: tuple[Migration, ...],
    *,
    verified_backup: Path,
) -> int:
    """Convert one reviewed legacy fingerprint using a fresh DB and verified backup."""
    if not verified_backup.is_file() or verified_backup.stat().st_size == 0:
        raise RuntimeError("Verified pre-migration backup is missing; refusing legacy conversion.")

    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.legacy-migration-", suffix=".tmp", dir=target.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    export_paths: list[Path] = []
    source: sqlite3.Connection | None = None

    def write_export(suffix: str, payload: dict) -> Path:
        export_path = temporary.with_name(temporary.name + suffix)
        descriptor = os.open(
            export_path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            0o600,
        )
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(
                payload, stream, ensure_ascii=False,
                separators=(",", ":"), allow_nan=False,
            )
        export_paths.append(export_path)
        return export_path

    try:
        source_uri = target.resolve().as_uri() + "?mode=ro"
        source = sqlite3.connect(source_uri, uri=True, timeout=10)
        source.execute("PRAGMA query_only = ON")
        # Hold one read snapshot through copy and module exports; close it before os.replace on Windows.
        source.execute("BEGIN")
        if source.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone():
            raise UntrackedSchemaError(
                "Reviewed legacy fingerprint is only eligible without migration history."
            )
        if schema_fingerprint(source) != LEGACY_LEARNING_SCHEMA_FINGERPRINT:
            raise UntrackedSchemaError(
                "Legacy learning schema changed since review; refusing conversion."
            )
        table_rows = source.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' "
            "AND name NOT LIKE 'knowledge_chunks_fts_%' "
            "AND name != 'knowledge_chunks_fts' ORDER BY name"
        ).fetchall()
        actual_tables = {row[0] for row in table_rows}
        if actual_tables != set(_LEGACY_LEARNING_DATA_TABLES):
            raise UntrackedSchemaError(
                "Reviewed legacy learning table set changed; refusing conversion."
            )
        source_counts = {
            table: int(source.execute(
                f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
            ).fetchone()[0])
            for table in _LEGACY_LEARNING_DATA_TABLES
        }

        # Recheck the backup immediately before conversion. This catches a
        # second application process changing rows after the backup was made.
        backup_uri = verified_backup.resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(backup_uri, uri=True, timeout=10)) as backup:
            backup.execute("PRAGMA query_only = ON")
            if schema_fingerprint(backup) != LEGACY_LEARNING_SCHEMA_FINGERPRINT:
                raise RuntimeError("Verified backup no longer matches the reviewed legacy schema.")
            backup_counts = {
                table: int(backup.execute(
                    f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
                ).fetchone()[0])
                for table in _LEGACY_LEARNING_DATA_TABLES
            }
            if backup_counts != source_counts:
                raise RuntimeError(
                    "Source row counts changed after the pre-migration backup; "
                    "refusing conversion to avoid an inconsistent snapshot."
                )
            source_digests = {
                table: _table_data_fingerprint(source, table)
                for table in _LEGACY_LEARNING_DATA_TABLES
            }
            backup_digests = {
                table: _table_data_fingerprint(backup, table)
                for table in _LEGACY_LEARNING_DATA_TABLES
            }
            if backup_digests != source_digests:
                raise RuntimeError(
                    "Source data changed after the pre-migration backup; "
                    "refusing conversion to avoid migrating an unbacked snapshot."
                )

        with closing(sqlite3.connect(str(temporary), timeout=10)) as destination:
            destination.execute("PRAGMA foreign_keys = ON")
            destination.execute("PRAGMA busy_timeout = 10000")
            MigrationRunner(migrations).apply(destination)
            destination.execute("BEGIN IMMEDIATE")
            for table in _LEGACY_COPY_ORDER:
                source_columns = {
                    row[1] for row in source.execute(
                        f"PRAGMA table_info({_quote_identifier(table)})"
                    ).fetchall()
                }
                destination_columns = {
                    row[1] for row in destination.execute(
                        f"PRAGMA table_info({_quote_identifier(table)})"
                    ).fetchall()
                }
                columns = [
                    row[1] for row in source.execute(
                        f"PRAGMA table_info({_quote_identifier(table)})"
                    ).fetchall()
                    if row[1] in destination_columns
                ]
                if not columns or not set(columns) <= source_columns:
                    raise RuntimeError(f"No compatible columns found while migrating {table}.")
                quoted_columns = ", ".join(_quote_identifier(column) for column in columns)
                select_sql = (
                    f"SELECT {quoted_columns} FROM {_quote_identifier(table)} ORDER BY rowid"
                )
                insert_sql = (
                    f"INSERT INTO {_quote_identifier(table)} ({quoted_columns}) "
                    f"VALUES ({', '.join('?' for _ in columns)})"
                )
                cursor = source.execute(select_sql)
                while True:
                    batch = cursor.fetchmany(500)
                    if not batch:
                        break
                    destination.executemany(insert_sql, batch)

            # Preserve AUTOINCREMENT high-water marks, including IDs deleted
            # before migration. Copying only live rows would otherwise allow old IDs
            # to be reused after the migration.
            sequence_rows = source.execute(
                "SELECT name, seq FROM sqlite_sequence WHERE name IN ("
                + ", ".join("?" for _ in _LEGACY_COPY_ORDER)
                + ")",
                _LEGACY_COPY_ORDER,
            ).fetchall()
            for sequence_name, sequence_value in sequence_rows:
                current_sequence = destination.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name = ?",
                    (sequence_name,),
                ).fetchone()
                if current_sequence is None:
                    destination.execute(
                        "INSERT INTO sqlite_sequence(name, seq) VALUES (?, ?)",
                        (sequence_name, sequence_value),
                    )
                elif int(current_sequence[0]) < int(sequence_value):
                    destination.execute(
                        "UPDATE sqlite_sequence SET seq = ? WHERE name = ?",
                        (sequence_value, sequence_name),
                    )

            for table, expected_count in source_counts.items():
                if table in {"knowledge_sources", "knowledge_chunks", "learning_experiences", "learning_experience_versions"}:
                    continue
                actual_count = int(destination.execute(
                    f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
                ).fetchone()[0])
                if actual_count != expected_count:
                    raise RuntimeError(
                        f"Row-count validation failed for {table}: "
                        f"expected {expected_count}, got {actual_count}."
                    )
            integrity = destination.execute("PRAGMA integrity_check").fetchall()
            violations = destination.execute("PRAGMA foreign_key_check").fetchall()
            if [row[0] for row in integrity] != ["ok"] or violations:
                raise RuntimeError(
                    "Migrated learning database failed integrity or foreign-key validation."
                )
            expected_fingerprint = fingerprint_for_version(
                migrations, migrations[-1].version
            )
            if schema_fingerprint(destination) != expected_fingerprint:
                raise RuntimeError("Migrated learning schema does not match the registered current schema.")
            destination.commit()

        # Export legacy rows to versioned files first. Module packages consume
        # only their own export contracts and never open the Learning database.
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
        index_sequences = {}
        for table in ("knowledge_sources", "knowledge_chunks"):
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
            ).fetchone()
            index_sequences[table] = int(sequence_row[0]) if sequence_row else 0
        index_export = write_export(".knowledge-source-index.json", {
            "format": "knowledge-source-index-export",
            "version": 1,
            "sources": source_rows,
            "chunks": chunk_rows,
            "sequences": index_sequences,
        })
        from app.modules.knowledge import source_index as knowledge_source_index
        imported_index = knowledge_source_index.import_source_index_export(str(index_export))
        if imported_index != {
            "sources": source_counts["knowledge_sources"],
            "chunks": source_counts["knowledge_chunks"],
        }:
            raise RuntimeError("Legacy Knowledge source-index transfer failed row-count validation.")

        record_base_columns = (
            "id", "topic", "problem", "hypothesis", "status", "source_evidence_json",
            "test_plan_json", "test_results_json", "takeaway", "version", "created_at",
            "updated_at", "related_knowledge_id", "related_consensus_id", "originating_knowledge_id",
        )
        old_record_columns = {
            row[1] for row in source.execute("PRAGMA table_info(learning_experiences)")
        }
        record_columns = tuple(column for column in record_base_columns if column in old_record_columns)
        records = []
        for row in source.execute(
            "SELECT " + ",".join(record_columns) + " FROM learning_experiences ORDER BY id"
        ):
            item = dict(zip(record_columns, row))
            for optional in ("related_knowledge_id", "related_consensus_id", "originating_knowledge_id"):
                item.setdefault(optional, None)
            records.append(item)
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
        record_sequences = {}
        for source_table, target_table in (
            ("learning_experiences", "experience_records"),
            ("learning_experience_versions", "experience_versions"),
        ):
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (source_table,)
            ).fetchone()
            record_sequences[target_table] = int(sequence_row[0]) if sequence_row else 0
        records_export = write_export(".experience-records.json", {
            "format": "experience-records-export",
            "version": 1,
            "records": records,
            "versions": versions,
            "sequences": record_sequences,
        })
        from app.modules.experience import records as experience_records
        imported_experiences = experience_records.import_records_export(str(records_export))
        if imported_experiences != {
            "experiences": source_counts["learning_experiences"],
            "versions": source_counts["learning_experience_versions"],
        }:
            raise RuntimeError("Legacy Experience record transfer failed row-count validation.")

        embedding_export = write_export(".experience-embeddings.json", {
            "format": "experience-embedding-export",
            "version": 1,
            "records": [],
        })
        from app.modules.experience import embedding_cache as experience_embedding_cache
        imported_experience_embeddings = experience_embedding_cache.import_legacy_embedding_export(
            str(embedding_export)
        )
        if imported_experience_embeddings != 0:
            raise RuntimeError("Unexpected legacy embedding cache rows in reviewed schema fingerprint.")

        # The destination handle is closed above. Close the read-only source
        # connection explicitly as well: Windows may refuse replacement while
        # any handle to the original database remains open.
        source.close()
        source = None
        os.replace(temporary, target)
        return migrations[-1].version
    except Exception:
        try:
            with closing(sqlite3.connect(str(temporary), timeout=2)) as connection:
                connection.rollback()
        except sqlite3.Error:
            pass
        raise
    finally:
        if source is not None:
            try:
                source.close()
            except sqlite3.Error:
                pass
        for export_path in export_paths:
            try:
                export_path.unlink(missing_ok=True)
            except OSError:
                pass
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


from app.modules.cloud_resources import MIGRATIONS as _CLOUD_RESOURCE_MODULE_MIGRATIONS

CLOUD_RESOURCE_MIGRATIONS = tuple(
    Migration(migration.version, migration.name, migration.statements)
    for migration in _CLOUD_RESOURCE_MODULE_MIGRATIONS
)


def fingerprint_for_version(migrations: Iterable[Migration], version: int) -> str:
    """Build a canonical schema fixture in memory and return its exact fingerprint."""
    selected = tuple(migration for migration in migrations if migration.version <= version)
    if not selected or selected[-1].version != version:
        raise ValueError(f"No migration registry reaches version {version}.")
    with sqlite3.connect(":memory:") as connection:
        MigrationRunner(selected).apply(connection)
        return schema_fingerprint(connection)



def _read_legacy_table_export(
    source_path: Path,
    table: str,
    columns: tuple[str, ...],
    *,
    optional_columns: tuple[str, ...] = (),
) -> tuple[list[dict], int]:
    """Read one legacy table for a versioned file export in the Host migration layer."""
    uri = source_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=10)) as source:
        source.row_factory = sqlite3.Row
        exists = source.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
        if exists is None:
            return [], 0
        available = {
            str(row["name"]) for row in source.execute(
                f"PRAGMA table_info({_quote_identifier(table)})"
            )
        }
        missing = set(columns) - available - set(optional_columns)
        if missing:
            raise RuntimeError(
                f"Legacy export table {table} is missing required columns: {', '.join(sorted(missing))}."
            )
        selected = tuple(column for column in columns if column in available)
        rows = []
        for raw in source.execute(
            "SELECT " + ",".join(_quote_identifier(column) for column in selected)
            + f" FROM {_quote_identifier(table)} ORDER BY rowid"
        ):
            item = dict(zip(selected, tuple(raw)))
            for optional in optional_columns:
                item.setdefault(optional, None)
            rows.append(item)
        sequence = 0
        if source.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone():
            sequence_row = source.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
            ).fetchone()
            sequence = int(sequence_row[0]) if sequence_row else 0
    return rows, sequence


def _import_legacy_module_export(directory: Path, payload: dict, importer) -> object:
    """Bridge a legacy database to a module only through a versioned JSON file."""
    descriptor, name = tempfile.mkstemp(
        prefix=".module-export-", suffix=".json", dir=directory
    )
    os.close(descriptor)
    path = Path(name)
    try:
        path.write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False),
            encoding="utf-8",
        )
        return importer(str(path))
    finally:
        path.unlink(missing_ok=True)


def initialize_connection(connection: sqlite3.Connection, migrations: Iterable[Migration]) -> int:
    """Initialize a fresh DB or adopt an exact known migration schema before upgrading it."""
    migration_list = tuple(migrations)
    runner = MigrationRunner(migration_list)
    history_exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone() is not None
    has_user_schema = connection.execute(
        """
        SELECT 1 FROM sqlite_master
        WHERE type IN ('table', 'index', 'view', 'trigger')
          AND name NOT LIKE 'sqlite_%' AND name != 'schema_migrations'
        LIMIT 1
        """
    ).fetchone() is not None
    if history_exists or not has_user_schema:
        return runner.apply(connection)

    actual = schema_fingerprint(connection)
    for migration in migration_list:
        expected = fingerprint_for_version(migration_list, migration.version)
        if actual == expected:
            record_baseline(
                connection,
                migration=migration,
                expected_fingerprint=expected,
            )
            return runner.apply(connection)
    raise UntrackedSchemaError(
        "Existing database schema does not match any registered migration version; "
        "no history was written and no schema changes were applied. "
        f"Observed schema fingerprint: {actual}. "
        "Run the read-only diagnostic from the repository root: "
        "python scripts/inspect_sqlite_schema.py "
        "<database-path> --kind learning --output <report-path>. "
        "Do not reset, manually stamp, or migrate this database until the "
        "schema has been reviewed and a verified backup exists."
    )



def _needs_schema_backup(path: Path, migrations: tuple[Migration, ...]) -> bool:
    if not path.exists() or path.stat().st_size == 0:
        return False
    with closing(sqlite3.connect(str(path))) as connection:
        history_exists = connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone() is not None
        has_user_schema = connection.execute(
            """
            SELECT 1 FROM sqlite_master
            WHERE type IN ('table', 'index', 'view', 'trigger')
              AND name NOT LIKE 'sqlite_%' AND name != 'schema_migrations'
            LIMIT 1
            """
        ).fetchone() is not None
        if not has_user_schema:
            return False
        if not history_exists:
            return True
        columns = {
            row[1] for row in connection.execute("PRAGMA table_info(schema_migrations)")
        }
        if "version" not in columns:
            return True
        try:
            current_version = connection.execute(
                "SELECT MAX(version) FROM schema_migrations"
            ).fetchone()[0]
            return current_version is None or int(current_version) < migrations[-1].version
        except (sqlite3.DatabaseError, TypeError, ValueError):
            return True


def _create_pre_migration_backup(path: Path) -> Path:
    """Create and verify a unique SQLite backup before any schema adoption or upgrade."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    candidate = path.with_name(f"{path.name}.pre-migration-{stamp}.bak")
    suffix = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.name}.pre-migration-{stamp}-{suffix}.bak")
        suffix += 1

    with closing(sqlite3.connect(str(path))) as source, closing(
        sqlite3.connect(str(candidate))
    ) as destination:
        source_integrity = source.execute("PRAGMA integrity_check").fetchall()
        source_violations = source.execute("PRAGMA foreign_key_check").fetchall()
        if [row[0] for row in source_integrity] != ["ok"] or source_violations:
            raise RuntimeError(f"Source database failed pre-migration validation: {path}")

        def row_counts(connection: sqlite3.Connection) -> dict[str, int]:
            tables = connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            return {
                row[0]: int(connection.execute(
                    f"SELECT COUNT(*) FROM {_quote_identifier(row[0])}"
                ).fetchone()[0])
                for row in tables
            }

        source_counts = row_counts(source)
        source_fingerprint = schema_fingerprint(source)
        source.backup(destination)
        result = destination.execute("PRAGMA integrity_check").fetchall()
        violations = destination.execute("PRAGMA foreign_key_check").fetchall()
        if [row[0] for row in result] != ["ok"] or violations:
            raise RuntimeError(f"Pre-migration backup failed integrity validation: {candidate}")
        if schema_fingerprint(destination) != source_fingerprint:
            raise RuntimeError(f"Pre-migration backup schema verification failed: {candidate}")
        backup_counts = row_counts(destination)
        if backup_counts != source_counts:
            raise RuntimeError(
                f"Pre-migration backup row-count verification failed: {candidate}"
            )
        table_names = [
            row[0] for row in source.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
        ]
        for table in table_names:
            quoted = _quote_identifier(table)
            source_count = int(source.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
            backup_count = int(destination.execute(f"SELECT COUNT(*) FROM {quoted}").fetchone()[0])
            if source_count != backup_count:
                raise RuntimeError(
                    f"Pre-migration backup row-count verification failed for table {table}: "
                    f"source={source_count}, backup={backup_count}."
                )
    return candidate


def initialize_database_file(path: str | Path, migrations: Iterable[Migration]) -> int:
    """Back up existing schemas before baseline adoption/upgrades, then initialize safely."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    migration_list = tuple(migrations)
    if not migration_list:
        raise ValueError("At least one migration must be registered.")

    verified_backup: Path | None = None
    if _needs_schema_backup(target, migration_list):
        verified_backup = _create_pre_migration_backup(target)

    if target.is_file() and migration_list == LEARNING_MIGRATIONS:
        with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as probe:
            has_history = probe.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
            ).fetchone() is not None
            observed_fingerprint = schema_fingerprint(probe)
        if not has_history and observed_fingerprint == LEGACY_LEARNING_SCHEMA_FINGERPRINT:
            if verified_backup is None:
                verified_backup = _create_pre_migration_backup(target)
            try:
                return _migrate_recognized_legacy_learning_database(
                    target, migration_list, verified_backup=verified_backup
                )
            except Exception as exc:
                # Keep startup's fail-closed recovery path actionable without exposing
                # row values or replacing the original file after a failed conversion.
                raise UntrackedSchemaError(
                    "Recognized legacy learning database could not be migrated safely. "
                    f"Original database remains at {target}; verified backup: {verified_backup}. "
                    "No replacement was installed. Review the migration failure before retrying."
                ) from exc

    if target.is_file() and migration_list == LEARNING_MIGRATIONS:
        with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as probe:
            table_names = {
                row[0] for row in probe.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            has_history = "schema_migrations" in table_names
            current_version = (
                probe.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
                if has_history else None
            )
            pending_learning_upgrade = (
                has_history and current_version is not None
                and int(current_version) < migration_list[-1].version
            )
            if pending_learning_upgrade and {"knowledge_sources", "knowledge_chunks"} <= table_names:
                source_count = int(probe.execute("SELECT COUNT(*) FROM knowledge_sources").fetchone()[0])
                chunk_count = int(probe.execute("SELECT COUNT(*) FROM knowledge_chunks").fetchone()[0])
            else:
                source_count = chunk_count = 0
            usage_count = (
                int(probe.execute("SELECT COUNT(*) FROM model_usage_events").fetchone()[0])
                if pending_learning_upgrade and "model_usage_events" in table_names else 0
            )
            chat_audit_count = (
                int(probe.execute("SELECT COUNT(*) FROM chat_research_runs").fetchone()[0])
                if pending_learning_upgrade and "chat_research_runs" in table_names else 0
            )
            embedding_cache_count = (
                int(probe.execute("SELECT COUNT(*) FROM learning_experience_embeddings").fetchone()[0])
                if pending_learning_upgrade and "learning_experience_embeddings" in table_names else 0
            )
            experience_record_count = (
                int(probe.execute("SELECT COUNT(*) FROM learning_experiences").fetchone()[0])
                if pending_learning_upgrade and "learning_experiences" in table_names else 0
            )
            experience_version_count = (
                int(probe.execute("SELECT COUNT(*) FROM learning_experience_versions").fetchone()[0])
                if pending_learning_upgrade and "learning_experience_versions" in table_names else 0
            )
            experience_source_check_count = (
                int(probe.execute("SELECT COUNT(*) FROM learning_experience_source_checks").fetchone()[0])
                if pending_learning_upgrade and "learning_experience_source_checks" in table_names else 0
            )
            experience_feedback_count = (
                int(probe.execute("SELECT COUNT(*) FROM learning_experience_feedback").fetchone()[0])
                if pending_learning_upgrade and "learning_experience_feedback" in table_names else 0
            )
            factual_source_revalidation_count = (
                int(probe.execute("SELECT COUNT(*) FROM factual_source_revalidation_history").fetchone()[0])
                if pending_learning_upgrade and "factual_source_revalidation_history" in table_names else 0
            )
        if source_count or chunk_count:
            sources, source_sequence = _read_legacy_table_export(
                target, "knowledge_sources",
                ("id","url","title","content_hash","license_note","status","fetched_at","created_at"),
            )
            chunks, chunk_sequence = _read_legacy_table_export(
                target, "knowledge_chunks",
                ("id","source_id","chunk_index","content","embedding_json","embedding_model"),
            )
            from app.modules.knowledge import source_index as knowledge_source_index
            imported_index = _import_legacy_module_export(target.parent, {
                "format": "knowledge-source-index-export",
                "version": 1,
                "sources": sources,
                "chunks": chunks,
                "sequences": {
                    "knowledge_sources": source_sequence,
                    "knowledge_chunks": chunk_sequence,
                },
            }, knowledge_source_index.import_source_index_export)
            if imported_index != {"sources": source_count, "chunks": chunk_count}:
                raise RuntimeError("Learning-to-Knowledge source-index transfer failed validation.")

        if usage_count:
            usage_columns = (
                "id","task_id","purpose","model_name","prompt_tokens","completion_tokens",
                "total_duration_ns","load_duration_ns","prompt_eval_duration_ns",
                "eval_duration_ns","estimated_cost_microusd","created_at",
            )
            usage_rows, usage_sequence = _read_legacy_table_export(
                target, "model_usage_events", usage_columns
            )
            from app.modules.llm_runtime import usage_metrics as llm_usage_metrics
            imported_usage = _import_legacy_module_export(target.parent, {
                "format": "llm-usage-export", "version": 1,
                "records": usage_rows, "sequence": usage_sequence,
            }, llm_usage_metrics.import_usage_export)
            if imported_usage != usage_count:
                raise RuntimeError("Learning-to-LLM Runtime usage transfer failed validation.")

        if chat_audit_count:
            chat_columns = (
                "id","query_sha256","answer_sha256","route","source_count","sources_json",
                "review_status","review_summary_json","memory_refs_json","duration_ms","created_at",
            )
            chat_rows, chat_sequence = _read_legacy_table_export(
                target, "chat_research_runs", chat_columns
            )
            from app.modules.chat import import_research_audit_export
            imported_chat_audit = _import_legacy_module_export(target.parent, {
                "format": "chat-research-audit-export", "version": 1,
                "records": chat_rows, "sequence": chat_sequence,
            }, import_research_audit_export)
            if imported_chat_audit != chat_audit_count:
                raise RuntimeError("Learning-to-Chat audit transfer failed validation.")

        if embedding_cache_count:
            embedding_columns = (
                "experience_id","experience_version","model","dimensions","embedding_json","created_at",
            )
            embedding_rows, _ = _read_legacy_table_export(
                target, "learning_experience_embeddings", embedding_columns
            )
            from app.modules.experience import embedding_cache as experience_embedding_cache
            imported_embeddings = _import_legacy_module_export(target.parent, {
                "format": "experience-embedding-export", "version": 1,
                "records": embedding_rows,
            }, experience_embedding_cache.import_legacy_embedding_export)
            if imported_embeddings != embedding_cache_count:
                raise RuntimeError("Learning-to-Experience embedding cache transfer failed validation.")

        if experience_source_check_count:
            experience_check_columns = (
                "id","experience_id","experience_version","source_url","outcome",
                "content_sha256","previous_content_sha256","title","error_kind","checked_at","created_at",
            )
            experience_check_rows, _ = _read_legacy_table_export(
                target, "learning_experience_source_checks", experience_check_columns
            )
            from app.modules.experience import source_checks as experience_source_checks
            imported_checks = _import_legacy_module_export(target.parent, {
                "format": "experience-source-check-export", "version": 1,
                "records": experience_check_rows,
            }, experience_source_checks.import_source_checks_export)
            if imported_checks != experience_source_check_count:
                raise RuntimeError("Learning-to-Experience source-check transfer failed validation.")

        if experience_feedback_count:
            feedback_rows, _ = _read_legacy_table_export(
                target, "learning_experience_feedback",
                ("experience_id","rating","updated_at"),
            )
            from app.modules.experience import feedback as experience_feedback_store
            imported_feedback = _import_legacy_module_export(target.parent, {
                "format": "experience-feedback-export", "version": 1,
                "records": feedback_rows,
            }, experience_feedback_store.import_feedback_export)
            if imported_feedback != experience_feedback_count:
                raise RuntimeError("Learning-to-Experience feedback transfer failed validation.")

        if experience_record_count or experience_version_count:
            record_columns = (
                "id","topic","problem","hypothesis","status","source_evidence_json",
                "test_plan_json","test_results_json","takeaway","version","created_at",
                "updated_at","related_knowledge_id","related_consensus_id","originating_knowledge_id",
            )
            version_columns = (
                "id","experience_id","version","topic","problem","hypothesis","status",
                "source_evidence_json","test_plan_json","test_results_json","takeaway","created_at",
            )
            record_rows, record_sequence = _read_legacy_table_export(
                target, "learning_experiences", record_columns,
                optional_columns=("related_knowledge_id","related_consensus_id","originating_knowledge_id"),
            )
            version_rows, version_sequence = _read_legacy_table_export(
                target, "learning_experience_versions", version_columns
            )
            from app.modules.experience import records as experience_records
            imported_records = _import_legacy_module_export(target.parent, {
                "format": "experience-records-export", "version": 1,
                "records": record_rows, "versions": version_rows,
                "sequences": {
                    "experience_records": record_sequence,
                    "experience_versions": version_sequence,
                },
            }, experience_records.import_records_export)
            if imported_records != {
                "experiences": experience_record_count,
                "versions": experience_version_count,
            }:
                raise RuntimeError("Learning-to-Experience record transfer failed validation.")

        if factual_source_revalidation_count:
            factual_check_columns = (
                "id","knowledge_id","source_ref","outcome","previous_content_sha256",
                "current_content_sha256","evidence_excerpt_sha256","error_kind","checked_at",
            )
            factual_check_rows, _ = _read_legacy_table_export(
                target, "factual_source_revalidation_history", factual_check_columns
            )
            from app.modules.knowledge import source_checks as knowledge_source_checks
            imported_history = _import_legacy_module_export(target.parent, {
                "format": "knowledge-source-check-export", "version": 1,
                "records": factual_check_rows,
            }, knowledge_source_checks.import_source_checks_export)
            if imported_history != factual_source_revalidation_count:
                raise RuntimeError("Learning-to-Knowledge source-revalidation history transfer failed validation.")


    if target.is_file() and migration_list == CLOUD_RESOURCE_MIGRATIONS:
        with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as probe:
            table_names = {
                row[0] for row in probe.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            has_history = "schema_migrations" in table_names
            if has_history:
                current_version = probe.execute(
                    "SELECT MAX(version) FROM schema_migrations"
                ).fetchone()[0]
            else:
                observed_fingerprint = schema_fingerprint(probe)
                current_version = next(
                    (
                        migration.version for migration in migration_list
                        if fingerprint_for_version(migration_list, migration.version) == observed_fingerprint
                    ),
                    None,
                )
            pending_cloud_upgrade = (
                current_version is not None
                and int(current_version) < migration_list[-1].version
            )
            cloud_quota_tables = (
                "provider_access_consents","provider_access_consent_events","provider_quota_snapshots",
                "oci_limit_access_consents","oci_limit_consent_events","oci_limit_snapshots",
            )
            legacy_counts = {
                table: (
                    int(probe.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                    if pending_cloud_upgrade and table in table_names else 0
                )
                for table in cloud_quota_tables
            }
        if any(legacy_counts.values()):
            from app.modules.cloud_quota import provider_store as cloud_quota_store
            imported_counts = cloud_quota_store.import_legacy_cloud_resources(str(target))
            if imported_counts != legacy_counts:
                raise RuntimeError("Cloud Resources-to-Cloud Quota persistence transfer failed validation.")

    if target.is_file() and migration_list == SETTINGS_MIGRATIONS:
        with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as probe:
            probe.row_factory = sqlite3.Row
            table_names = {
                row[0] for row in probe.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                )
            }
            has_history = "schema_migrations" in table_names
            current_version = (
                probe.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0]
                if has_history else None
            )
            pending_settings_upgrade = (
                has_history and current_version is not None
                and int(current_version) < migration_list[-1].version
            )
            if pending_settings_upgrade and "sandbox_execution_consent" in table_names:
                state = probe.execute(
                    """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
                       FROM sandbox_execution_consent WHERE id=1"""
                ).fetchone()
                event_count = (
                    int(probe.execute("SELECT COUNT(*) FROM sandbox_execution_consent_events").fetchone()[0])
                    if "sandbox_execution_consent_events" in table_names else 0
                )
            else:
                state = None
                event_count = 0
            if pending_settings_upgrade and "experience_auto_capture_consent" in table_names:
                experience_state = probe.execute(
                    """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
                       FROM experience_auto_capture_consent WHERE id=1"""
                ).fetchone()
                experience_event_count = (
                    int(probe.execute("SELECT COUNT(*) FROM experience_auto_capture_consent_events").fetchone()[0])
                    if "experience_auto_capture_consent_events" in table_names else 0
                )
                experience_events = (
                    [
                        dict(row) for row in probe.execute(
                            """SELECT id,event_type,policy_version,created_at
                               FROM experience_auto_capture_consent_events ORDER BY id"""
                        )
                    ]
                    if "experience_auto_capture_consent_events" in table_names else []
                )
            else:
                experience_state = None
                experience_event_count = 0
                experience_events = []
        if (state is not None and bool(state["enabled"])) or event_count:
            from app.modules.sandbox import consent as sandbox_consent_store
            imported_consent = sandbox_consent_store.import_legacy_settings_consent(str(target))
            if imported_consent != {"events": event_count, "state": 1}:
                raise RuntimeError("Settings-to-Sandbox consent transfer failed validation.")
        if (experience_state is not None and bool(experience_state["enabled"])) or experience_event_count:
            if experience_state is None:
                raise RuntimeError("Legacy Experience consent events exist without a state record.")
            from app.modules.experience import consent as experience_consent_store
            imported_experience = _import_legacy_module_export(target.parent, {
                "format": "experience-consent-export",
                "version": 1,
                "state": dict(experience_state),
                "events": experience_events,
            }, experience_consent_store.import_consent_export)
            if imported_experience != {"events": experience_event_count, "state": 1}:
                raise RuntimeError("Settings-to-Experience consent transfer failed validation.")

    try:
        with closing(sqlite3.connect(str(target), timeout=10)) as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 10000")
            initialized_version = initialize_connection(connection, migration_list)

        if migration_list == LEARNING_MIGRATIONS:
            factual_domain_tables = (
                "factual_knowledge", "factual_evidence", "factual_tests",
                "knowledge_relations", "factual_review_cache", "factual_claim_revisions",
                "factual_knowledge_review_events", "factual_knowledge_manual_reviews",
                "factual_source_checks", "factual_oracle_reviews",
            )
            with closing(sqlite3.connect(target.resolve().as_uri() + "?mode=ro", uri=True)) as probe:
                probe_tables = {
                    str(row[0]) for row in probe.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    )
                }
                if set(factual_domain_tables) <= probe_tables:
                    factual_domain_counts = {
                        table: int(probe.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                        for table in factual_domain_tables
                    }
                else:
                    factual_domain_counts = {}
            if factual_domain_counts and any(factual_domain_counts.values()):
                from app.modules.knowledge import database as knowledge_database
                transfer_key = (
                    str(target.resolve()),
                    str(knowledge_database.database_path()),
                )
                if transfer_key not in _KNOWLEDGE_FACTUAL_TRANSFERRED:
                    from app.modules.knowledge import factual_knowledge as knowledge_factual_knowledge
                    imported_factual = knowledge_factual_knowledge.import_legacy_learning_store(str(target))
                    if imported_factual != factual_domain_counts:
                        raise RuntimeError(
                            "Learning-to-Knowledge factual-domain transfer failed row-count validation."
                        )
                    _KNOWLEDGE_FACTUAL_TRANSFERRED.add(transfer_key)
        return initialized_version
    except UntrackedSchemaError as exc:
        details = [
            str(exc),
            f"Database path: {target.resolve()}",
            "The existing database was not migrated or modified.",
        ]
        if verified_backup is not None:
            details.append(f"Verified pre-migration backup: {verified_backup.resolve()}")
        details.append(
            "Inspect the schema and use a reviewed migration for this exact schema; "
            "do not delete the database or manually write migration history."
        )
        raise UntrackedSchemaError(" ".join(details)) from exc



def restore_database_backup(
    backup_path: str | Path,
    target_path: str | Path,
    *,
    overwrite: bool = False,
) -> Path:
    """Restore a verified SQLite backup atomically; replacing a target requires opt-in."""
    source_path = Path(backup_path)
    target = Path(target_path)
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite backup does not exist: {source_path}")
    if target.exists() and not overwrite:
        raise FileExistsError(
            f"Restore target already exists; pass overwrite=True to replace it: {target}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.restore-", suffix=".tmp", dir=target.parent
    )
    os.close(descriptor)
    temporary = Path(temporary_name)
    try:
        with closing(sqlite3.connect(str(source_path))) as source:
            integrity = source.execute("PRAGMA integrity_check").fetchone()
            violations = source.execute("PRAGMA foreign_key_check").fetchall()
            if integrity is None or integrity[0] != "ok" or violations:
                raise RuntimeError(f"Backup failed validation and cannot be restored: {source_path}")
            with closing(sqlite3.connect(str(temporary))) as destination:
                source.backup(destination)
                integrity = destination.execute("PRAGMA integrity_check").fetchone()
                violations = destination.execute("PRAGMA foreign_key_check").fetchall()
                if integrity is None or integrity[0] != "ok" or violations:
                    raise RuntimeError(f"Restored database failed validation: {temporary}")
        if target.exists() and not overwrite:
            raise FileExistsError(f"Restore target appeared during restore: {target}")
        os.replace(temporary, target)
        return target
    finally:
        if temporary.exists():
            temporary.unlink()

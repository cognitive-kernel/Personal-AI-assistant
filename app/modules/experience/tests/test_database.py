import sqlite3
from pathlib import Path
import sys

import pytest

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from experience.database import (
    Migration, ModuleDatabaseError, UntrackedSchemaError,
    connection, database_path, initialize_store,
)


def test_experience_owns_a_separate_versioned_database(tmp_path, monkeypatch):
    path = tmp_path / "experience.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))
    migrations = (Migration(1, "experience-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(migrations)
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_experience_database_rejects_untracked_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE foreign_schema (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    with pytest.raises(UntrackedSchemaError):
        initialize_store()
    conn = sqlite3.connect(path)
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    )}
    conn.close()
    assert tables == {"foreign_schema"}


def test_experience_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "experience-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "experience-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_experience_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("EXPERIENCE_DB_PATH", raising=False)
    assert database_path().name == "experience.sqlite3"


def test_all_experience_features_share_one_ordered_migration_history(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    from experience import consent, feedback, source_checks, embedding_cache, records
    from experience.database import connection

    consent.get_consent()
    feedback.get_feedback_map()
    source_checks.list_source_checks(1)
    embedding_cache.cache_metrics()
    records.list_experiences(limit=1)

    with connection() as conn:
        versions = [
            row["version"] for row in conn.execute(
                "SELECT version FROM experience_schema_migrations ORDER BY version"
            )
        ]
        tables = {
            row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert versions == [1, 2, 3, 4, 5, 6, 7]
    assert {
        "experience_auto_capture_consent",
        "experience_auto_capture_consent_events",
        "experience_feedback",
        "experience_source_checks",
        "experience_embedding_cache",
        "experience_records",
        "experience_versions",
    } <= tables


def test_unified_schema_adopts_recognized_legacy_feature_history_without_rewriting_it(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPERIENCE_DB_PATH", str(tmp_path / "experience.sqlite3"))
    from experience import schema
    from experience.database import Migration, connection, initialize_store

    legacy = Migration(
        1,
        "experience-source-check-history",
        schema.MIGRATIONS[2].statements,
    )
    initialize_store((legacy,))
    schema.initialize_store()

    with connection() as conn:
        old_history = conn.execute(
            "SELECT migration_name, checksum FROM module_schema_migrations WHERE version=1"
        ).fetchone()
        new_versions = [
            row["version"] for row in conn.execute(
                "SELECT version FROM experience_schema_migrations ORDER BY version"
            )
        ]
    assert tuple(old_history) == (legacy.name, legacy.checksum)
    assert new_versions == [1, 2, 3, 4, 5, 6, 7]

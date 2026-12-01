import sqlite3

import pytest

from app.modules.cloud_resources.database import (
    Migration, ModuleDatabaseError, UntrackedSchemaError,
    connection, database_path, initialize_store,
)


def test_cloud_resources_owns_a_separate_versioned_database(tmp_path, monkeypatch):
    path = tmp_path / "cloud_resources.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
    migrations = (Migration(1, "cloud_resources-initial", (
        "CREATE TABLE module_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(migrations)
    with connection() as conn:
        conn.execute("INSERT INTO module_probe(value) VALUES ('owned')")
        assert conn.execute("SELECT value FROM module_probe").fetchone()["value"] == "owned"
        assert conn.execute("SELECT version FROM module_schema_migrations").fetchone()["version"] == 1
    assert path.is_file()


def test_cloud_resources_database_rejects_untracked_schema_without_mutation(tmp_path, monkeypatch):
    path = tmp_path / "untracked.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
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
    assert tables == {{"foreign_schema"}}


def test_cloud_resources_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "cloud_resources-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "cloud_resources-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_cloud_resources_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("CLOUD_RESOURCES_DB_PATH", raising=False)
    assert database_path().name == "cloud_resources.sqlite3"


def test_cloud_resources_private_schema_is_complete_and_idempotent(tmp_path, monkeypatch):
    from app.modules.cloud_resources import schema

    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "domain.sqlite3"))
    initialize_store(schema.MIGRATIONS)
    initialize_store(schema.MIGRATIONS)
    with connection() as conn:
        versions = conn.execute(
            "SELECT version FROM module_schema_migrations ORDER BY version"
        ).fetchall()
        tables = {
            row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        assert [row["version"] for row in versions] == list(range(1, 11))
        assert {
            "cloud_resource_candidates",
            "cloud_resource_claims",
            "cloud_resource_discovery_runs",
            "cloud_resource_selection_plans",
            "cloud_resource_selection_decisions",
        } <= tables
        assert not {
            "provider_access_consents",
            "provider_access_consent_events",
            "provider_quota_snapshots",
            "oci_limit_access_consents",
            "oci_limit_consent_events",
            "oci_limit_snapshots",
        } & tables
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_cloud_resources_domain_schema_rejects_tampered_history(tmp_path, monkeypatch):
    from app.modules.cloud_resources import schema

    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "tampered.sqlite3"))
    initialize_store(schema.MIGRATIONS)
    with connection() as conn:
        conn.execute(
            "UPDATE module_schema_migrations SET checksum=? WHERE version=3",
            ("0" * 64,),
        )
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store(schema.MIGRATIONS)

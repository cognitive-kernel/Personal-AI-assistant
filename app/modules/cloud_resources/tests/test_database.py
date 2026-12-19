import sqlite3
from pathlib import Path

import pytest

from cloud_resources.database import (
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
    assert tables == {"foreign_schema"}


def test_cloud_resources_database_rejects_changed_migration_checksum(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "checksum.sqlite3"))
    initialize_store((Migration(1, "cloud_resources-initial", ("CREATE TABLE sample (id INTEGER)",)),))
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store((Migration(1, "cloud_resources-initial", ("CREATE TABLE sample (id INTEGER, value TEXT)",)),))


def test_cloud_resources_default_database_path_is_module_scoped(monkeypatch):
    monkeypatch.delenv("CLOUD_RESOURCES_DB_PATH", raising=False)
    assert database_path().name == "cloud_resources.sqlite3"
    assert database_path().parent == Path(__file__).resolve().parents[1]


def test_cloud_resources_private_schema_is_complete_and_idempotent(tmp_path, monkeypatch):
    from cloud_resources import schema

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
    from cloud_resources import schema

    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(tmp_path / "tampered.sqlite3"))
    initialize_store(schema.MIGRATIONS)
    with connection() as conn:
        conn.execute(
            "UPDATE module_schema_migrations SET checksum=? WHERE version=3",
            ("0" * 64,),
        )
    with pytest.raises(ModuleDatabaseError, match="checksum mismatch"):
        initialize_store(schema.MIGRATIONS)



def test_cloud_resources_adopts_exact_legacy_history_without_rewriting_rows(tmp_path, monkeypatch):
    from cloud_resources.schema import MIGRATIONS

    path = tmp_path / "legacy-cloud-resources.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    for migration in MIGRATIONS:
        for statement in migration.statements:
            conn.execute(statement)
    conn.execute("""
        CREATE TABLE schema_migrations (
            version INTEGER PRIMARY KEY CHECK(version > 0),
            migration_id TEXT NOT NULL UNIQUE,
            checksum TEXT NOT NULL CHECK(length(checksum) = 64),
            baseline_fingerprint TEXT,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    for migration in MIGRATIONS:
        conn.execute(
            "INSERT INTO schema_migrations(version,migration_id,checksum) VALUES(?,?,?)",
            (migration.version, migration.name, migration.checksum),
        )
    conn.execute(
        """INSERT INTO cloud_resource_candidates(
               source_url,provider_domain,title,content_sha256,discovery_query
           ) VALUES(?,?,?,?,?)""",
        (
            "https://example.org/compute",
            "example.org",
            "Example compute",
            "a" * 64,
            "free compute",
        ),
    )
    conn.commit()
    conn.close()

    initialize_store(MIGRATIONS)

    with connection() as owned:
        assert owned.execute(
            "SELECT version FROM module_schema_migrations ORDER BY version"
        ).fetchall()[-1]["version"] == 10
        assert owned.execute(
            "SELECT title FROM cloud_resource_candidates WHERE source_url=?",
            ("https://example.org/compute",),
        ).fetchone()["title"] == "Example compute"
        assert owned.execute(
            "SELECT COUNT(*) FROM schema_migrations"
        ).fetchone()[0] == 10

    backups = list(tmp_path.glob("legacy-cloud-resources.sqlite3.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_cloud_resources_rejects_legacy_history_checksum_tampering(tmp_path, monkeypatch):
    from cloud_resources.schema import MIGRATIONS

    path = tmp_path / "tampered-legacy.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys=ON")
    for migration in MIGRATIONS:
        for statement in migration.statements:
            conn.execute(statement)
    conn.execute("""
        CREATE TABLE schema_migrations (
            version INTEGER PRIMARY KEY,
            migration_id TEXT NOT NULL UNIQUE,
            checksum TEXT NOT NULL,
            baseline_fingerprint TEXT,
            applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)
    for migration in MIGRATIONS:
        checksum = "0" * 64 if migration.version == 1 else migration.checksum
        conn.execute(
            "INSERT INTO schema_migrations(version,migration_id,checksum) VALUES(?,?,?)",
            (migration.version, migration.name, checksum),
        )
    conn.commit()
    conn.close()

    with pytest.raises(UntrackedSchemaError):
        initialize_store(MIGRATIONS)

    with sqlite3.connect(path) as unchanged:
        assert unchanged.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='module_schema_migrations'"
        ).fetchone() is None



def test_cloud_resources_upgrade_backup_is_pre_migration_snapshot(tmp_path, monkeypatch):
    path = tmp_path / "upgrade.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
    v1 = (Migration(1, "upgrade-v1", (
        "CREATE TABLE preserved (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",
    )),)
    initialize_store(v1)
    with connection() as conn:
        conn.execute("INSERT INTO preserved(value) VALUES ('keep')")

    v2 = v1 + (Migration(2, "upgrade-v2", (
        "ALTER TABLE preserved ADD COLUMN new_value TEXT",
    )),)
    initialize_store(v2)

    backups = list(tmp_path.glob("upgrade.sqlite3.pre-migration-*.bak"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as backup:
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert backup.execute(
            "SELECT value FROM preserved"
        ).fetchone()[0] == "keep"
        assert "new_value" not in {
            row[1] for row in backup.execute("PRAGMA table_info(preserved)")
        }
        assert backup.execute(
            "SELECT MAX(version) FROM module_schema_migrations"
        ).fetchone()[0] == 1

@pytest.mark.parametrize(
    "tamper_sql",
    [
        "ALTER TABLE module_schema_migrations ADD COLUMN unexpected TEXT",
        "CREATE INDEX unexpected_migration_index ON module_schema_migrations(checksum)",
        (
            "CREATE TRIGGER unexpected_migration_trigger "
            "AFTER INSERT ON module_schema_migrations BEGIN SELECT 1; END"
        ),
    ],
)
def test_cloud_resources_rejects_migration_ledger_schema_drift(
    tmp_path, monkeypatch, tamper_sql
):
    from cloud_resources import schema

    path = tmp_path / "ledger-drift.sqlite3"
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(path))
    initialize_store(schema.MIGRATIONS)
    with sqlite3.connect(path) as conn:
        conn.execute(tamper_sql)

    with pytest.raises(
        ModuleDatabaseError, match="migration history schema is incompatible"
    ):
        initialize_store(schema.MIGRATIONS)


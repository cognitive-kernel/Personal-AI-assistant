import json
import os
import sqlite3

import pytest

from app import cloud_resources, db, db_backup, task_manager
from app.db_backup import BackupRestoreError, backup_databases, restore_databases


@pytest.fixture
def initialized_databases(tmp_path, monkeypatch):
    settings_path = tmp_path / "live" / "settings.db"
    legacy_learning_path = tmp_path / "live" / "legacy_learning.db"
    learning_path = tmp_path / "live" / "learning.db"
    cloud_path = tmp_path / "live" / "cloud_resources.db"
    task_runtime_path = tmp_path / "live" / "task_runtime.db"
    monkeypatch.setattr(db.defaults, "settings_db_path", str(settings_path))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(legacy_learning_path))
    monkeypatch.setattr(db.defaults, "cloud_resources_db_path", str(cloud_path))
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(learning_path))
    monkeypatch.setenv("CLOUD_RESOURCES_DB_PATH", str(cloud_path))
    monkeypatch.setenv("TASK_RUNTIME_DB_PATH", str(task_runtime_path))
    db.init_databases()
    from app.modules.learning.infrastructure.database import ensure_initialized as initialize_learning_store
    initialize_learning_store()
    cloud_resources.initialize_store()
    task_manager.initialize_task_store()
    return settings_path, learning_path, cloud_path, task_runtime_path


def test_backup_and_restore_preserve_all_module_databases(initialized_databases, tmp_path):
    settings_path, learning_path, cloud_path, task_runtime_path = initialized_databases
    with db.settings_connection() as connection:
        connection.execute("INSERT INTO settings(key, value_json) VALUES ('backup_test', 'true')")
    from app.modules.learning.infrastructure.database import learning_connection
    with learning_connection() as connection:
        cursor = connection.execute("INSERT INTO learning_jobs(topic, status, source_kind) VALUES ('backup test', 'queued', 'test')")
        job_id = int(cursor.lastrowid)
    task = task_manager.create_task("test.backup", {"job_id": job_id}, dedupe_key=f"backup-test:{job_id}")
    bundle = tmp_path / "backups" / "snapshot-001"
    manifest = backup_databases(settings_path, learning_path, bundle, cloud_resources_path=cloud_path, task_runtime_path=task_runtime_path)
    assert manifest["format_version"] == 3
    assert set(manifest["databases"]) == {"settings", "learning", "cloud_resources", "task_runtime"}
    assert (bundle / "manifest.json").is_file()
    restored = restore_databases(bundle, tmp_path / "restored")
    assert set(restored) == {"settings", "learning", "cloud_resources", "task_runtime"}
    with sqlite3.connect(restored["settings"]) as connection:
        assert connection.execute("SELECT value_json FROM settings WHERE key='backup_test'").fetchone()[0] == "true"
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with sqlite3.connect(restored["learning"]) as connection:
        assert connection.execute("SELECT id FROM learning_jobs WHERE id=?", (job_id,)).fetchone()[0] == job_id
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    with sqlite3.connect(restored["task_runtime"]) as connection:
        saved_task = connection.execute("SELECT task_type, dedupe_key FROM task_queue WHERE id=?", (task["id"],)).fetchone()
        assert saved_task == ("test.backup", f"backup-test:{job_id}")
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

def test_restore_rejects_symlinked_manifest(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    external_manifest = tmp_path / "external-manifest.json"
    external_manifest.write_text((bundle / "manifest.json").read_text(encoding="utf-8"), encoding="utf-8")
    (bundle / "manifest.json").unlink()
    try:
        os.symlink(external_manifest, bundle / "manifest.json")
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symbolic links are unavailable on this runner: {type(exc).__name__}")

    with pytest.raises(BackupRestoreError, match="manifest.*symbolic link"):
        restore_databases(bundle, tmp_path / "restored")


def test_restore_rejects_symlinked_database_file(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    external_database = tmp_path / "external-settings.sqlite3"
    external_database.write_bytes((bundle / "settings.sqlite3").read_bytes())
    (bundle / "settings.sqlite3").unlink()
    try:
        os.symlink(external_database, bundle / "settings.sqlite3")
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"Symbolic links are unavailable on this runner: {type(exc).__name__}")

    with pytest.raises(BackupRestoreError, match="settings.*symbolic link"):
        restore_databases(bundle, tmp_path / "restored")


def test_restore_rejects_modified_backup_file(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    with (bundle / "settings.sqlite3").open("ab") as stream:
        stream.write(b"tampered")

    with pytest.raises(BackupRestoreError, match="checksum"):
        restore_databases(bundle, tmp_path / "restored")


def test_backup_and_restore_never_overwrite_existing_destinations(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    with pytest.raises(FileExistsError):
        backup_databases(settings_path, learning_path, bundle)
    # A destination equal to (or nested under) the source bundle is an
    # invalid restore layout, not an overwrite attempt.
    with pytest.raises(ValueError, match="outside the backup directory"):
        restore_databases(bundle, bundle)

    existing_destination = tmp_path / "already-restored"
    existing_destination.mkdir()
    sentinel = existing_destination / "keep.txt"
    sentinel.write_text("preserve existing data", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_databases(bundle, existing_destination)
    assert sentinel.read_text(encoding="utf-8") == "preserve existing data"


def test_backup_requires_distinct_database_paths(tmp_path):
    same_path = tmp_path / "same.db"
    with sqlite3.connect(same_path) as connection:
        connection.execute("CREATE TABLE sample (id INTEGER PRIMARY KEY)")
    with pytest.raises(ValueError, match="distinct"):
        backup_databases(same_path, same_path, tmp_path / "backup")



def test_full_backup_and_restore_include_cloud_resource_database(initialized_databases, tmp_path):
    settings_path, learning_path, cloud_path, task_runtime_path = initialized_databases
    with sqlite3.connect(cloud_path) as connection:
        connection.execute(
            """INSERT INTO cloud_resource_candidates(
                   source_url, provider_domain, title, content_sha256, discovery_query
               ) VALUES (?, ?, ?, ?, ?)""",
            (
                "https://provider.example/resources",
                "provider.example",
                "Example provider",
                "a" * 64,
                "test query",
            ),
        )

    bundle = tmp_path / "backups" / "full-snapshot"
    manifest = backup_databases(
        settings_path,
        learning_path,
        bundle,
        cloud_resources_path=cloud_path,
        task_runtime_path=task_runtime_path,
    )
    assert manifest["format_version"] == 3
    assert set(manifest["databases"]) == {"settings", "learning", "cloud_resources", "task_runtime"}

    restored = restore_databases(bundle, tmp_path / "restored-full")
    assert set(restored) == {"settings", "learning", "cloud_resources", "task_runtime"}
    with sqlite3.connect(restored["cloud_resources"]) as connection:
        row = connection.execute(
            "SELECT source_url, title FROM cloud_resource_candidates"
        ).fetchone()
        assert row == ("https://provider.example/resources", "Example provider")
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_configured_backup_includes_all_four_application_stores(initialized_databases, tmp_path):
    from app.db_backup import backup_configured_databases

    settings_path, learning_path, cloud_path, task_runtime_path = initialized_databases
    bundle = tmp_path / "backups" / "configured"
    manifest = backup_configured_databases(bundle)
    assert set(manifest["databases"]) == {"settings", "learning", "cloud_resources", "task_runtime"}
    assert manifest["databases"]["settings"]["filename"] == "settings.sqlite3"
    assert manifest["databases"]["learning"]["filename"] == "learning.sqlite3"
    assert manifest["databases"]["cloud_resources"]["filename"] == "cloud_resources.sqlite3"
    assert manifest["databases"]["task_runtime"]["filename"] == "task_runtime.sqlite3"


def test_restore_rejects_destination_inside_source_backup(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)

    with pytest.raises(ValueError, match="outside the backup directory"):
        restore_databases(bundle, bundle / "restored")

    assert sorted(path.name for path in bundle.iterdir()) == [
        "learning.sqlite3", "manifest.json", "settings.sqlite3"
    ]

def test_restore_revalidates_staged_snapshot_against_manifest(initialized_databases, tmp_path, monkeypatch):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    original_snapshot = db_backup._snapshot
    changed = False

    def mutate_backup_before_snapshot(source_path, destination_path):
        nonlocal changed
        if not changed and source_path.name == "settings.sqlite3":
            # Simulate a valid SQLite file changing after preflight verification
            # but before the actual restore snapshot is copied.
            with sqlite3.connect(source_path) as connection:
                connection.execute(
                    "INSERT INTO settings(key, value_json) VALUES ('restore-race', 'true')"
                )
            changed = True
        return original_snapshot(source_path, destination_path)

    monkeypatch.setattr(db_backup, "_snapshot", mutate_backup_before_snapshot)
    destination = tmp_path / "restored"

    with pytest.raises(BackupRestoreError, match="changed during restore"):
        restore_databases(bundle, destination)

    assert changed is True
    assert not destination.exists()
    assert not list(tmp_path.glob(".restored.restore-*"))


def test_restore_rejects_non_integer_manifest_format_version(initialized_databases, tmp_path):
    settings_path, learning_path, _cloud_path, _task_runtime_path = initialized_databases
    bundle = tmp_path / "backup"
    backup_databases(settings_path, learning_path, bundle)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["format_version"] = True
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(BackupRestoreError, match="Unsupported backup manifest format"):
        restore_databases(bundle, tmp_path / "restored")


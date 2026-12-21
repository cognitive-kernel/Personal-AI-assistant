import json
import sqlite3

import pytest

from storage.backup import BackupRestoreError, backup_databases, restore_databases


def _database(path, table):
    with sqlite3.connect(path) as connection:
        connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute(f"INSERT INTO {table}(value) VALUES ('verified')")


def _four_databases(tmp_path):
    paths = {
        "settings": tmp_path / "settings.sqlite3",
        "learning": tmp_path / "learning.sqlite3",
        "cloud_resources": tmp_path / "cloud.sqlite3",
        "task_runtime": tmp_path / "task_runtime.sqlite3",
    }
    for role, path in paths.items():
        _database(path, role)
    return paths


def _complete_backup(paths, destination):
    return backup_databases(
        paths["settings"],
        paths["learning"],
        destination,
        cloud_resources_path=paths["cloud_resources"],
        task_runtime_path=paths["task_runtime"],
    )


def test_portable_backup_engine_snapshots_and_restores_explicit_database_paths(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    manifest = _complete_backup(paths, backup)
    assert manifest["format_version"] == 3
    assert set(manifest["databases"]) == set(paths)

    restored = restore_databases(backup, tmp_path / "restored")
    assert set(restored) == set(paths)
    for path in restored.values():
        with sqlite3.connect(path) as connection:
            assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_portable_backup_engine_requires_explicit_database_path_provider(tmp_path):
    from storage import backup

    backup.configure_database_paths(lambda: {
        "settings": tmp_path / "settings.sqlite3",
        "learning": tmp_path / "learning.sqlite3",
        "cloud_resources": tmp_path / "cloud.sqlite3",
        "task_runtime": tmp_path / "task_runtime.sqlite3",
    })
    _four_databases(tmp_path)
    manifest = backup.backup_configured_databases(tmp_path / "configured")
    assert manifest["format_version"] == 3


@pytest.mark.parametrize(
    ("cloud", "expected_version", "expected_roles"),
    [
        (False, 1, {"settings", "learning"}),
        (True, 2, {"settings", "learning", "cloud_resources"}),
    ],
)
def test_restore_remains_compatible_with_legacy_backup_formats(
    tmp_path, cloud, expected_version, expected_roles
):
    settings = tmp_path / "settings.sqlite3"
    learning = tmp_path / "learning.sqlite3"
    cloud_path = tmp_path / "cloud.sqlite3"
    _database(settings, "settings")
    _database(learning, "learning")
    _database(cloud_path, "cloud_resources")
    kwargs = {"cloud_resources_path": cloud_path} if cloud else {}
    backup = tmp_path / f"legacy-v{expected_version}"
    manifest = backup_databases(settings, learning, backup, **kwargs)

    assert manifest["format_version"] == expected_version
    restored = restore_databases(backup, tmp_path / f"restored-v{expected_version}")
    assert set(restored) == expected_roles
    for role, path in restored.items():
        with sqlite3.connect(path) as connection:
            assert connection.execute(f"SELECT value FROM {role}").fetchone()[0] == "verified"


def test_restore_rejects_modified_backup_bytes_without_publishing_destination(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    _complete_backup(paths, backup)
    with (backup / "settings.sqlite3").open("ab") as stream:
        stream.write(b"tampered")

    destination = tmp_path / "restored"
    with pytest.raises(BackupRestoreError, match="checksum verification failed"):
        restore_databases(backup, destination)

    assert not destination.exists()
    assert not list(tmp_path.glob(".restored.restore-*"))
    with sqlite3.connect(paths["settings"]) as connection:
        assert connection.execute("SELECT value FROM settings").fetchone()[0] == "verified"


def test_restore_rejects_manifest_schema_metadata_drift_without_publishing(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    _complete_backup(paths, backup)
    manifest_path = backup / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["databases"]["settings"]["user_version"] += 1
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    destination = tmp_path / "restored"
    with pytest.raises(BackupRestoreError, match="schema metadata verification failed"):
        restore_databases(backup, destination)

    assert not destination.exists()
    assert not list(tmp_path.glob(".restored.restore-*"))


def test_restore_rejects_unknown_roles_and_unsupported_manifest_versions(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    _complete_backup(paths, backup)
    manifest_path = backup / "manifest.json"
    original = json.loads(manifest_path.read_text(encoding="utf-8"))

    invalid_manifests = []
    unknown_role = json.loads(json.dumps(original))
    unknown_role["databases"]["unexpected"] = unknown_role["databases"].pop("settings")
    invalid_manifests.append((unknown_role, "database roles do not match"))
    unsupported_version = json.loads(json.dumps(original))
    unsupported_version["format_version"] = 99
    invalid_manifests.append((unsupported_version, "Unsupported backup manifest format"))

    for invalid, message in invalid_manifests:
        manifest_path.write_text(json.dumps(invalid), encoding="utf-8")
        destination = tmp_path / "restored"
        with pytest.raises(BackupRestoreError, match=message):
            restore_databases(backup, destination)
        assert not destination.exists()

    manifest_path.write_text(json.dumps(original), encoding="utf-8")


def test_backup_and_restore_never_overwrite_existing_destinations(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    _complete_backup(paths, backup)
    with pytest.raises(FileExistsError):
        _complete_backup(paths, backup)

    existing = tmp_path / "existing-restore"
    existing.mkdir()
    marker = existing / "keep.txt"
    marker.write_text("preserve", encoding="utf-8")
    with pytest.raises(FileExistsError):
        restore_databases(backup, existing)
    assert marker.read_text(encoding="utf-8") == "preserve"


def test_backup_rejects_duplicate_database_paths_before_creating_destination(tmp_path):
    settings = tmp_path / "settings.sqlite3"
    _database(settings, "settings")
    destination = tmp_path / "backup"
    with pytest.raises(ValueError, match="distinct files"):
        backup_databases(
            settings,
            settings,
            destination,
            cloud_resources_path=settings,
            task_runtime_path=settings,
        )
    assert not destination.exists()
    assert not list(tmp_path.glob(".backup.tmp-*"))


def test_restore_destination_cannot_be_inside_backup_bundle(tmp_path):
    paths = _four_databases(tmp_path)
    backup = tmp_path / "backup"
    _complete_backup(paths, backup)
    with pytest.raises(ValueError, match="outside the backup directory"):
        restore_databases(backup, backup / "nested-restore")
    assert not (backup / "nested-restore").exists()


def test_failed_backup_cleans_temporary_directory_and_does_not_publish(tmp_path):
    settings = tmp_path / "settings.sqlite3"
    learning = tmp_path / "missing-learning.sqlite3"
    _database(settings, "settings")
    destination = tmp_path / "backup"
    with pytest.raises(BackupRestoreError, match="Source database is missing"):
        backup_databases(settings, learning, destination)
    assert not destination.exists()
    assert not list(tmp_path.glob(".backup.tmp-*"))



def test_backup_snapshots_only_committed_wal_state_while_writer_transaction_is_open(tmp_path):
    paths = _four_databases(tmp_path)
    settings_path = paths["settings"]

    with sqlite3.connect(settings_path, timeout=10) as setup:
        assert setup.execute("PRAGMA journal_mode=WAL").fetchone()[0].lower() == "wal"

    writer = sqlite3.connect(settings_path, timeout=10)
    try:
        writer.execute("BEGIN IMMEDIATE")
        writer.execute("INSERT INTO settings(value) VALUES ('uncommitted')")
        backup = tmp_path / "wal-backup"

        manifest = _complete_backup(paths, backup)
        assert manifest["format_version"] == 3

        writer.commit()
    finally:
        writer.close()

    with sqlite3.connect(settings_path) as source:
        source_values = {
            row[0] for row in source.execute("SELECT value FROM settings")
        }
    with sqlite3.connect(backup / "settings.sqlite3") as snapshot:
        snapshot_values = {
            row[0] for row in snapshot.execute("SELECT value FROM settings")
        }
        assert snapshot.execute("PRAGMA integrity_check").fetchone()[0] == "ok"

    assert source_values == {"verified", "uncommitted"}
    assert snapshot_values == {"verified"}

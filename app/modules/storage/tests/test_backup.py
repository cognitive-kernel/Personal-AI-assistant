import sqlite3

from storage.backup import backup_databases, restore_databases


def _database(path, table):
    with sqlite3.connect(path) as connection:
        connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY, value TEXT)")
        connection.execute(f"INSERT INTO {table}(value) VALUES ('verified')")


def test_portable_backup_engine_snapshots_and_restores_explicit_database_paths(tmp_path):
    settings = tmp_path / "settings.sqlite3"
    learning = tmp_path / "learning.sqlite3"
    cloud = tmp_path / "cloud.sqlite3"
    task_runtime = tmp_path / "task_runtime.sqlite3"
    _database(settings, "settings")
    _database(learning, "learning")
    _database(cloud, "cloud")
    _database(task_runtime, "task_runtime")
    backup = tmp_path / "backup"
    manifest = backup_databases(
        settings, learning, backup, cloud_resources_path=cloud, task_runtime_path=task_runtime
    )
    assert manifest["format_version"] == 3
    assert set(manifest["databases"]) == {"settings", "learning", "cloud_resources", "task_runtime"}

    restored = restore_databases(backup, tmp_path / "restored")
    assert set(restored) == {"settings", "learning", "cloud_resources", "task_runtime"}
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
    _database(tmp_path / "settings.sqlite3", "settings")
    _database(tmp_path / "learning.sqlite3", "learning")
    _database(tmp_path / "cloud.sqlite3", "cloud")
    _database(tmp_path / "task_runtime.sqlite3", "task_runtime")
    manifest = backup.backup_configured_databases(tmp_path / "configured")
    assert manifest["format_version"] == 3

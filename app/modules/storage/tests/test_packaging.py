import os
import subprocess
import sys
from pathlib import Path


def test_storage_package_installs_and_owns_private_database_and_backup_engine(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "storage.sqlite3"
    settings = tmp_path / "settings.sqlite3"
    learning = tmp_path / "learning.sqlite3"
    cloud = tmp_path / "cloud.sqlite3"
    task_runtime = tmp_path / "task_runtime.sqlite3"
    backup = tmp_path / "backup"
    for path, table in (
        (settings, "settings"),
        (learning, "learning"),
        (cloud, "cloud"),
        (task_runtime, "task_runtime"),
    ):
        import sqlite3
        with sqlite3.connect(path) as connection:
            connection.execute(f"CREATE TABLE {table}(id INTEGER PRIMARY KEY)")
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", 
             "--target", str(target), str(root),
        ],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["STORAGE_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "import importlib.util; assert importlib.util.find_spec('fastapi') is None; assert importlib.util.find_spec('pydantic') is None; assert importlib.util.find_spec('opentelemetry') is None; "
        "from storage import Migration, MigrationRunner; "
        "from storage.database import Migration as DbMigration, initialize_store, connection; "
        "from storage.backup import backup_databases, restore_databases; "
        "from storage.backup_scheduler import BackupScheduler; "
        "assert BackupScheduler(1, '.', lambda _path: {}).stop() is True; "
        "assert Migration(1, 'probe').checksum; "
        "assert MigrationRunner((Migration(1, 'probe'),)).migrations; "
        "initialize_store((DbMigration(1, 'storage-catalog', "
        "('CREATE TABLE storage_catalog(id INTEGER PRIMARY KEY)',)),)); "
        "with_db=connection(); "
        "row=with_db.__enter__(); "
        "assert row.execute('SELECT version FROM storage_module_migrations').fetchone()[0]==1; "
        "with_db.__exit__(None,None,None); "
        "manifest=backup_databases(r'%s',r'%s',r'%s',cloud_resources_path=r'%s',task_runtime_path=r'%s'); "
        "assert manifest['format_version']==3; "
        "assert set(manifest['databases'])=={'settings','learning','cloud_resources','task_runtime'}; "
        "restored=restore_databases(r'%s',r'%s'); "
        "assert set(restored)=={'settings','learning','cloud_resources','task_runtime'}"
    ) % (target, settings, learning, backup, cloud, task_runtime, backup, tmp_path / "restored")
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()
    assert (tmp_path / "restored" / "cloud_resources.sqlite3").is_file()

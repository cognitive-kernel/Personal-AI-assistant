import os
import subprocess
import sys
from pathlib import Path


def test_storage_package_installs_and_owns_private_database(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--no-build-isolation", "--target", str(target), str(root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    database = tmp_path / "isolated-storage.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["STORAGE_DB_PATH"] = str(database)
    probe = f"""
import sys
sys.path.insert(0, {str(target)!r})
from schema_migrations import Migration, MigrationRunner
from schema_migrations.backup import backup_databases, restore_databases
from schema_migrations.api.routes import create_storage_router
from schema_migrations.database import (
    Migration as DbMigration, initialize_store, connection
)
assert callable(backup_databases) and callable(restore_databases)
assert callable(create_storage_router)
assert Migration(1, "probe").checksum
assert MigrationRunner((Migration(1, "probe"),)).migrations
initialize_store((DbMigration(
    1, "storage-private-catalog",
    ("CREATE TABLE storage_catalog_probe (id INTEGER PRIMARY KEY, value TEXT NOT NULL)",),
),))
with connection() as conn:
    conn.execute("INSERT INTO storage_catalog_probe(value) VALUES ('portable')")
    assert conn.execute(
        "SELECT value FROM storage_catalog_probe"
    ).fetchone()[0] == "portable"
    assert conn.execute(
        "SELECT version FROM storage_module_migrations"
    ).fetchone()[0] == 1
"""
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    assert database.is_file()

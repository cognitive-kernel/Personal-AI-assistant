import os
import subprocess
import sys
from pathlib import Path


def test_storage_migrations_install_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--no-build-isolation",
            "--target",
            str(target),
            str(root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            (
                "import sys; "
                f"sys.path.insert(0, {str(target)!r}); "
                "from schema_migrations import Migration, MigrationRunner; from schema_migrations.backup import backup_databases, restore_databases; assert callable(backup_databases) and callable(restore_databases); from schema_migrations.api.routes import create_storage_router; assert callable(create_storage_router); "
                "assert Migration(1, 'probe').checksum; "
                "assert MigrationRunner((Migration(1, 'probe'),)).migrations"
            ),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )

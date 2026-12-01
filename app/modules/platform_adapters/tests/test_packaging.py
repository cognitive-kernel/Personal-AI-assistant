import os
import subprocess
import sys
from pathlib import Path


def test_platform_adapters_install_without_host_and_initialize_private_database(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "platform-adapters.sqlite3"
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--no-build-isolation", "--target", str(target), str(root),
        ],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PLATFORM_ADAPTERS_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "import platform_module; "
        "assert callable(platform_module.detect_hardware); "
        "assert callable(platform_module.windows_powershell_candidates); "
        "from platform_module.database import initialize_store, connection; "
        "initialize_store(); "
        "with connection() as db: "
        "assert db.execute('SELECT COUNT(*) FROM module_schema_migrations').fetchone()[0] == 0"
    ) % target
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()

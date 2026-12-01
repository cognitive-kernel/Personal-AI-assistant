import os
import subprocess
import sys
from pathlib import Path


def test_sandbox_runner_and_consent_store_install_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "sandbox.sqlite3"
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--no-build-isolation", "--target", str(target), str(root),
        ],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["SANDBOX_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); import sandbox_runner; from sandbox_runner.api.routes import create_router; assert callable(create_router); "
        "assert callable(sandbox_runner.run_python); assert callable(sandbox_runner.run_language); "
        "assert sandbox_runner.get_consent()['enabled'] is False; "
        "assert callable(sandbox_runner.grant_consent); assert callable(sandbox_runner.revoke_consent); assert callable(sandbox_runner.handler_from_environment); assert sandbox_runner.handler_from_environment() is None"
    ) % target
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()

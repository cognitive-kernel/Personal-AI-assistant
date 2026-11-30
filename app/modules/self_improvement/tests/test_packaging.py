import os
import subprocess
import sys
from pathlib import Path


def test_self_improvement_database_installs_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "self-improvement.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', '--target', str(target), str(module_root)], check=True, capture_output=True, text=True, env=env)
    probe = subprocess.run([sys.executable, '-c', 'import self_improvement; self_improvement.initialize_store()'], check=True, capture_output=True, text=True, env={**env, 'PYTHONPATH': str(target), 'SELF_IMPROVEMENT_DB_PATH': str(database)})
    assert probe.returncode == 0
    assert database.is_file()
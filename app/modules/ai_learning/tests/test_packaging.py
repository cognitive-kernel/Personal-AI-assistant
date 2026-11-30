import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "standalone-ai-learning.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, '-m', 'pip', 'install', '--no-deps', '--target', str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    probe = subprocess.run(
        [
            sys.executable, '-c',
            'import ai_learning; from ai_learning.infrastructure.database import initialize_store; '
            'initialize_store(); print(ai_learning.normalize_text("آزمون"))',
        ],
        check=True, capture_output=True, text=True,
        env={**env, 'PYTHONPATH': str(target), 'AI_LEARNING_DB_PATH': str(database)},
    )
    assert probe.stdout.strip() == "آزمون"
    assert database.is_file()
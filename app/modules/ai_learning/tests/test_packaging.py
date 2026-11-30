import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--no-deps', '--target', str(target), str(module_root)], check=True, capture_output=True, text=True, env=env)
    probe = subprocess.run([sys.executable, '-c', 'import ai_learning; print(ai_learning.normalize_text("آزمون"))'], check=True, capture_output=True, text=True, env={**env, 'PYTHONPATH': str(target)})
        assert probe.stdout.strip() == "آزمون"
    finally:
                shutil.rmtree(target, ignore_errors=True)
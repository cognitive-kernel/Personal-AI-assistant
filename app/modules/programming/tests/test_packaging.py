import os
import shutil
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(module_root)], check=True, capture_output=True, text=True, env=env)
    probe = subprocess.run([sys.executable, "-c", "import programming; print(programming.PROGRAMMING_TASK_TYPE); assert callable(programming.execute_assistance); from programming.api.routes import create_router; assert callable(create_router)"], check=True, capture_output=True, text=True, env={**env, "PYTHONPATH": str(target)})
    assert probe.stdout.strip() == "programming.assist"

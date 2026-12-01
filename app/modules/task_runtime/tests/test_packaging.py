import os
import subprocess
import sys
from pathlib import Path


def test_task_runtime_contracts_install_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--no-build-isolation",
         "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-I", "-c",
         f"import sys; sys.path.insert(0, {str(target)!r}); "
         "from task_runtime import TaskManagerError, _json; "
         "import json; assert json.loads(_json({'standalone': True})) == {'standalone': True}"],
        check=True, capture_output=True, text=True, env=env,
    )

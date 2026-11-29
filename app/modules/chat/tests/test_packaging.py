from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]


def test_chat_module_builds_and_imports_without_host_package(tmp_path):
    target = tmp_path / "installed"
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install",
            "--no-deps", "--no-build-isolation",
            "--target", str(target), str(MODULE_ROOT),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [
            sys.executable, "-I", "-c",
            (
                "import sys; "
                f"sys.path.insert(0, {str(target)!r}); "
                "import chat; "
                "from chat import audit, feedback, history, storage; "
                "assert callable(storage.configure); "
                "assert callable(history.create_conversation); "
                "assert callable(feedback.set_message_feedback); "
                "assert callable(audit.record_research_run)"
            ),
        ],
        cwd=tmp_path,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )

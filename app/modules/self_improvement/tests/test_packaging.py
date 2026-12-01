import os
import subprocess
import sys
from pathlib import Path


def test_self_improvement_package_installs_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "self-improvement.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    probe = subprocess.run(
        [
            sys.executable, "-I", "-c",
            f"import sys; sys.path.insert(0, {str(target)!r}); "
            "import self_improvement; self_improvement.initialize_store(); "
            "from self_improvement import validate_patch_format; "
            "from self_improvement.api.routes import create_self_improvement_router; "
            "assert callable(create_self_improvement_router); "
            "print(validate_patch_format('diff --git a/app/a.py b/app/a.py\\n--- a/app/a.py\\n+++ b/app/a.py\\n@@ -1 +1 @@\\n-a\\n+b\\n')['file_count'])",
        ],
        check=True, capture_output=True, text=True,
        env={**env, "SELF_IMPROVEMENT_DB_PATH": str(database)},
    )
    assert probe.stdout.strip() == "1"
    assert database.is_file()

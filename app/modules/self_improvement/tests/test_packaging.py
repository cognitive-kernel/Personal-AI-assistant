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
            "from self_improvement import validate_patch_format,create_proposal,get_proposal,proposal_events; "
            "patch='diff --git a/app/a.py b/app/a.py\\n--- a/app/a.py\\n+++ b/app/a.py\\n@@ -1 +1 @@\\n-a\\n+b\\n'; "
            "assert validate_patch_format(patch)['file_count']==1; "
            "p=create_proposal(title='probe',rationale='portable',patch=patch,base_commit_sha='a'*40); "
            "assert get_proposal(p['id'])['status']=='proposed'; "
            "assert proposal_events(p['id'])[0]['event_type']=='proposed'; "
            "print('ok')",
        ],
        check=True, capture_output=True, text=True,
        env={**env, "SELF_IMPROVEMENT_DB_PATH": str(database)},
    )
    assert probe.stdout.strip() == "ok"
    assert database.is_file()

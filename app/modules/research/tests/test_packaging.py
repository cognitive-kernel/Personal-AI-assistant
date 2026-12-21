import os
import subprocess
from importlib.metadata import distribution
import sys
from pathlib import Path


def test_research_package_installs_and_uses_private_plan_history(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "research.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", ".[http]", "--target", str(target)],
        check=True, capture_output=True, text=True, cwd=root,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["RESEARCH_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); import research; "
        "from research.repository import record_run,get_run; from research.api.routes import create_router; assert callable(create_router); "
        "assert callable(research.discover_sources); "
        "rid=record_run({'goal_sha256':'%s','plan':["
        "{'question':'q1','source_focus':'official','acceptance_criteria':'c1'},"
        "{'question':'q2','source_focus':'official','acceptance_criteria':'c2'}],"
        "'completed_steps':2,'total_steps':2,'status':'completed'}); "
        "assert get_run(rid)['completed_steps']==2"
    ) % (target, "b" * 64)
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()



def test_research_core_distribution_has_no_mandatory_runtime_dependencies():
    requirements = distribution("portable-research-sources").requires or []
    assert all("; extra ==" in requirement for requirement in requirements)


def test_research_manifest_declares_verified_standalone_contract():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert 'standalone = true' in manifest
    assert 'standalone = false' not in manifest
    assert 'external = []' in manifest
    assert 'owned = true' in manifest
    assert 'transport = "http"' in manifest
    assert 'contract = "module-task-execution"' in manifest

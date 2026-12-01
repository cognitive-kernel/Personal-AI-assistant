import os
import subprocess
import sys
from pathlib import Path


def test_research_sources_package_installs_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-deps","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import research; from research import web_sources, pinned_http, planner, task_contracts, plan_task; assert callable(research.discover_sources); assert callable(planner.build_plan); assert callable(task_contracts.run_research_task); assert callable(plan_task.run_research_plan_task); assert web_sources.PinnedHTTPSHandler is pinned_http.PinnedHTTPSHandler" % target],check=True,capture_output=True,text=True,env=env)

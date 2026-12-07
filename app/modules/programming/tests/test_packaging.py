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
    env["PROGRAMMING_DB_PATH"] = str(tmp_path / "installed-programming.sqlite3")
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(module_root)], check=True, capture_output=True, text=True, env=env)
    probe = subprocess.run(
        [
            sys.executable, "-I", "-c",
            "import sys,io,json; sys.path.insert(0, " + repr(str(target)) + "); "
            "import programming; assert callable(programming.execute_assistance); "
            "from programming.repository import record_run,list_runs; "
            "from programming.adapters.llm_runtime import LLMRuntimeClient; "
            "LLMRuntimeClient.chat=lambda self,prompt,*,system_prompt:'portable draft'; "
            "from programming.cli import main; "
            "sys.stdin=io.StringIO('{\\\"instruction\\\":\\\"write a test\\\"}'); "
            "output=io.StringIO(); sys.stdout=output; "
            "assert main([])==0; "
            "assert json.loads(output.getvalue())['reply']=='portable draft'; "
            "assert list_runs()[0]['run_status']=='completed'; "
            "sys.stdout=sys.__stdout__; print('portable draft')",
        ],
        check=True, capture_output=True, text=True, env=env, cwd=tmp_path,
    )
    assert probe.stdout.strip() == "programming.assist"

import os
import subprocess
import sys
from pathlib import Path


def test_llm_runtime_primitives_install_without_host(tmp_path):
    root=Path(__file__).resolve().parents[1]
    target=tmp_path/"target"; target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-deps","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import llm_runtime; assert callable(llm_runtime.select_context_window)" % target],check=True,capture_output=True,text=True,env=env)

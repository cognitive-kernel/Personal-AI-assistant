import os
import subprocess
import sys
from pathlib import Path


def test_llm_runtime_primitives_install_without_host(tmp_path):
    root=Path(__file__).resolve().parents[1]
    target=tmp_path/"target"; target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-deps","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import llm_runtime; from llm_runtime.urls import normalize_loopback_base_url, normalize_openai_base_url; from llm_runtime.transport import request_json; from llm_runtime.memory import _model_memory_estimate; assert callable(_model_memory_estimate); assert callable(request_json); assert callable(llm_runtime.select_context_window); assert normalize_loopback_base_url('http://localhost:11434') == 'http://127.0.0.1:11434'; assert normalize_openai_base_url('https://api.example.com/v1') == 'https://api.example.com/v1'" % target],check=True,capture_output=True,text=True,env=env)

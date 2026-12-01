import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-deps","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env = os.environ.copy(); env.pop("PYTHONPATH", None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import answer_quality; cases=answer_quality.load_cases(); assert len(cases)>=8; assert answer_quality.evaluate_answer_surface; assert answer_quality.run_evaluation; assert callable(answer_quality.evaluate_learning_value); from answer_quality.repository import save_report; assert callable(save_report)" % target],check=True,capture_output=True,text=True,env=env)

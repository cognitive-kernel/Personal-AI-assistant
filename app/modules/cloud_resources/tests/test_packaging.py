import os
import subprocess
import sys
from pathlib import Path


def test_cloud_resources_primitives_install_without_host(tmp_path):
    root=Path(__file__).resolve().parents[1]
    target=tmp_path/"target"; target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-deps","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import cloud_resources; assert callable(cloud_resources.extract_resource_claims); assert callable(cloud_resources.assess_candidate); assert callable(cloud_resources.build_selection_plan); from cloud_resources import candidate_extraction; assert callable(candidate_extraction.candidate_record)" % target],check=True,capture_output=True,text=True,env=env)

import os
import subprocess
import sys
from pathlib import Path


def test_engineering_primitives_install_without_host(tmp_path):
    root=Path(__file__).resolve().parents[1]
    target=tmp_path/"target"; target.mkdir()
    subprocess.run([sys.executable,"-m","pip","install","--no-build-isolation","--target",str(target),str(root)],check=True,capture_output=True,text=True)
    env=os.environ.copy(); env.pop("PYTHONPATH",None)
    subprocess.run([sys.executable,"-I","-c","import sys; sys.path.insert(0, r'%s'); import engineering_module; assert engineering_module.EngineeringSettings; assert engineering_module.sanitize_workflow_log; assert engineering_module.build_status_payload; assert engineering_module.has_open_autonomous_pr; assert engineering_module.validate_owner_record; assert engineering_module.claim_pending_task_owner_unlocked; assert engineering_module.workflow_runs; assert engineering_module.verified_workflow_run; assert engineering_module.archive_task; assert engineering_module.restore_task; assert engineering_module.exclusive_file_lock" % target],check=True,capture_output=True,text=True,env=env)

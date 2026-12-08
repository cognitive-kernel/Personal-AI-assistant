import os
import subprocess
import sys
from pathlib import Path


def test_cloud_resources_clean_copy_installs_and_runs_without_host_or_peer_modules(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "cloud-resources.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["CLOUD_RESOURCES_DB_PATH"] = str(database)
    env["CLOUD_RESOURCES_TASK_RUNTIME_ENABLED"] = "0"
    env["CLOUD_RESOURCES_RESEARCH_ENABLED"] = "0"
    env["CLOUD_RESOURCES_CLOUD_QUOTA_ENABLED"] = "0"
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "import cloud_resources; "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "assert callable(cloud_resources.extract_resource_claims); "
        "assert callable(cloud_resources.assess_candidate); "
        "assert callable(cloud_resources.build_selection_plan); "
        "from cloud_resources import database,schema,discovery,repository; "
        "assert discovery.initialize_store()==10; "
        "conn=database.connect(); "
        "assert conn.execute('SELECT MAX(version) FROM module_schema_migrations').fetchone()[0]==10; "
        "assert conn.execute('SELECT COUNT(*) FROM cloud_resource_candidates').fetchone()[0]==0; "
        "conn.close(); "
        "plan={'plan_version':'provider-neutral-selection-v1','status':'no_eligible_candidate',"
        "'requirements':{},'limitations':[],'candidates':[],'selected_candidate_id':None,"
        "'execution_authorized':False,'remote_execution_enabled':False}; "
        "saved=repository.save_resource_selection_plan(plan); "
        "assert repository.get_resource_selection_plan(saved['plan_id'])['status']=='no_eligible_candidate'; "
        "assert repository.list_resource_selection_plans(limit=1)[0]['plan_id']==saved['plan_id']; "
        "candidate={'source_url':'https://example.org/docs/free-compute','provider_domain':'example.org',"
        "'title':'Free cloud compute instance','content_sha256':'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',"
        "'resource_signals_json':'[\\\"specific_compute_offer_pattern_matched\\\",\\\"cpu_compute_mentioned\\\",\\\"free_tier_or_credits_mentioned\\\",\\\"quota_or_limit_mentioned\\\"]',"
        "'evidence_excerpt':'Free cloud compute instance with monthly usage quota and terms.'}; "
        "item=repository.add_manual_candidate(candidate); "
        "assert item['review_status']=='unreviewed'; "
        "reviewed=repository.review_candidate(item['id'],expected_content_sha256=candidate['content_sha256'],"
        "review_status='approved',terms_url='https://example.org/terms'); "
        "assert reviewed['review_status']=='approved'; "
        "assert repository.list_candidates(limit=5)[0]['id']==item['id']; "
        "assert repository.delete_candidate(item['id'])['id']==item['id']; "
        "from cloud_resources.infrastructure.http_clients import TaskManagerError,ExternalServiceUnavailable,CloudQuotaStoreError; "
        "assert isinstance(TaskManagerError, type); assert isinstance(CloudQuotaStoreError, type); "
        "try: discovery.enqueue_discovery_task(manual=True); raise AssertionError('disabled Task Runtime must fail closed'); "
        "except TaskManagerError: pass; "
        "assert database.database_path()==__import__('pathlib').Path(%r).resolve()"
    ) % (target, str(database))
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, (
        "Cloud Resources isolated package probe failed.\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert database.is_file()

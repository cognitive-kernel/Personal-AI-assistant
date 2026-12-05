import os
import subprocess
import sys
from pathlib import Path


def test_cloud_resources_primitives_install_and_initialize_private_schema(tmp_path):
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
    probe = (
        "import os,sys; sys.path.insert(0, r'%s'); assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); import cloud_resources; "
        "assert callable(cloud_resources.extract_resource_claims); "
        "assert callable(cloud_resources.assess_candidate); "
        "assert callable(cloud_resources.build_selection_plan); "
        "from cloud_resources import database,schema,discovery; "
        "from types import SimpleNamespace; "
        "defaults=SimpleNamespace(cloud_resources_db_path=os.environ['CLOUD_RESOURCES_DB_PATH']); "
        "task=SimpleNamespace(TaskManagerError=RuntimeError,_timestamp=lambda:'now',get_task=lambda *a,**k:None,create_task=lambda *a,**k:None,get_task_by_dedupe_key=lambda *a,**k:None); "
        "web=SimpleNamespace(SourceDocument=object,discover_sources=lambda *a,**k:[],fetch_public_document=lambda *a,**k:None,result_url_identity=lambda url:url); "
        "quota=SimpleNamespace(CloudQuotaStoreError=RuntimeError,KAGGLE_PROVIDER_ID='kaggle',KAGGLE_QUOTA_CONSENT_VERSION='kaggle-v1',OCI_PROVIDER_ID='oci',OCI_LIMIT_CONSENT_VERSION='oci-v1',import_legacy_cloud_resources=lambda *a,**k:None,get_provider_consent=lambda:None,record_provider_consent=lambda *a,**k:None,list_provider_consent_events=lambda *a,**k:[],save_provider_quota_snapshot=lambda *a,**k:[],list_provider_quota_snapshots=lambda *a,**k:[],get_oci_limit_consent=lambda:None,record_oci_limit_consent=lambda *a,**k:None,list_oci_limit_consent_events=lambda *a,**k:[],save_oci_limit_snapshot=lambda *a,**k:[],list_oci_limit_snapshots=lambda *a,**k:[]); "
        "discovery.configure_runtime(defaults_provider=defaults,task_manager_provider=task,web_sources_provider=web,task_interrupted_error=RuntimeError,cloud_quota_provider=quota); discovery.initialize_store(); "
        "conn=database.connect(); "
        "assert conn.execute('SELECT MAX(version) FROM module_schema_migrations').fetchone()[0]==10; "
        "assert conn.execute('SELECT COUNT(*) FROM cloud_resource_candidates').fetchone()[0]==0; "
        "conn.close(); "
        "from cloud_resources import repository; "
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
        "assert repository.delete_candidate(item['id'])['id']==item['id']"
    ) % target
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, (
        "Cloud Resources isolated package probe failed.\\n"
        f"stdout:\\n{result.stdout}\\n"
        f"stderr:\\n{result.stderr}"
    )
    assert database.is_file()

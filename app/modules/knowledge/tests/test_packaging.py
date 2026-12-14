import os
import subprocess
import sys
from pathlib import Path


def test_module_installs_and_imports_outside_host(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True,
    )
    database = tmp_path / "knowledge.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["KNOWLEDGE_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); import knowledge; from knowledge.api.source_routes import create_source_router; assert callable(create_source_router); from knowledge.api.factual_routes import create_factual_router; assert callable(create_factual_router); "
        "from knowledge.repository import connection; from knowledge.services.verification import build_handler; assert callable(build_handler); "
        "from knowledge.scripts.run_acceptance_eval import evaluate_dataset; "
        "assert callable(knowledge.evaluate_claim_test_coverage); "
        "assert callable(knowledge.source_checks.refresh_claim_sources); "
        "assert callable(knowledge.factual_knowledge.create_claim); "
        "assert callable(knowledge.factual_knowledge.transition_lifecycle); "
        "assert callable(knowledge.factual_knowledge.import_factual_knowledge_export); "
        "assert callable(knowledge.factual_knowledge.import_legacy_learning_store); "
        "assert callable(connection); "
        "assert callable(knowledge.semantic_review.review_claim_against_source); "
        "assert evaluate_dataset()['passed_cases'] == 10; "
        "ctx=connection(); conn=ctx.__enter__(); "
        "assert conn.execute('SELECT COUNT(*) FROM factual_knowledge').fetchone()[0] == 0; "
        "assert conn.execute('SELECT MAX(version) FROM module_schema_migrations').fetchone()[0] == 3; "
        "ctx.__exit__(None,None,None)"
    ) % target
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False, capture_output=True, text=True, env=env,
    )
    assert result.returncode == 0, (
        "Knowledge isolated import/database probe failed.\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert database.is_file()

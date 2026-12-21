import os
import subprocess
import sys
from pathlib import Path


def _install(module_root: Path, target: Path, extra: str | None = None) -> None:
    target.mkdir()
    requirement = f".[{extra}]" if extra else str(module_root)
    command = [sys.executable, "-m", "pip", "install", "--target", str(target), requirement]
    if extra is None:
        command.insert(4, "--no-deps")
    subprocess.run(
        command,
        cwd=module_root if extra else None,
        check=True,
        capture_output=True,
        text=True,
    )


def test_module_installs_and_imports_outside_host_without_optional_dependencies(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    _install(module_root, target)
    database = tmp_path / "knowledge.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["KNOWLEDGE_DB_PATH"] = str(database)
    probe = (
        "import importlib.util, sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "import knowledge; "
        "from knowledge.repository import connection; "
        "from knowledge.services.verification import build_handler; "
        "from knowledge.scripts.run_acceptance_eval import evaluate_dataset; "
        "assert callable(knowledge.evaluate_claim_test_coverage); "
        "assert callable(knowledge.source_checks.refresh_claim_sources); "
        "assert callable(knowledge.factual_knowledge.create_claim); "
        "assert callable(knowledge.factual_knowledge.transition_lifecycle); "
        "assert callable(knowledge.factual_knowledge.import_factual_knowledge_export); "
        "assert callable(knowledge.factual_knowledge.import_legacy_learning_store); "
        "assert callable(connection) and callable(build_handler); "
        "assert callable(knowledge.semantic_review.review_claim_against_source); "
        "assert evaluate_dataset()['passed_cases'] == 10; "
        "ctx=connection(); conn=ctx.__enter__(); "
        "assert conn.execute('SELECT COUNT(*) FROM factual_knowledge').fetchone()[0] == 0; "
        "assert conn.execute('SELECT MAX(version) FROM module_schema_migrations').fetchone()[0] == 3; "
        "ctx.__exit__(None,None,None); "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "assert all(importlib.util.find_spec(name) is None for name in ('fastapi','pydantic','httpx','opentelemetry'))"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, (
        "Knowledge isolated core probe failed.\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert database.is_file()


def test_http_extra_exposes_host_free_route_factories(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    _install(module_root, target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from knowledge.api.source_routes import create_source_router; "
        "from knowledge.api.factual_routes import create_factual_router; "
        "from knowledge.api.claim_review import review_answer_claims; "
        "from knowledge.api.verification import build_handler; "
        "assert callable(create_source_router) and callable(create_factual_router); "
        "assert callable(review_answer_claims) and callable(build_handler)"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )


def test_knowledge_manifest_declares_verified_standalone_ownership():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert 'standalone = true' in manifest
    assert 'standalone = false' not in manifest
    assert 'external = []' in manifest
    assert 'owned = true' in manifest
    assert 'remaining_host_maintenance_callbacks = []' in manifest
    assert 'transport = "http"' in manifest
    assert 'knowledge-factual-legacy-learning-cutover' in (
        root / "api" / "learning_legacy_schema.py"
    ).read_text(encoding="utf-8")

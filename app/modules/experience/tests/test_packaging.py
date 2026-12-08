import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_runs_from_clean_copy_without_host_or_peer_modules(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "experience.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    for key in (
        "EXPERIENCE_TASK_RUNTIME_ENABLED",
        "EXPERIENCE_RESEARCH_ENABLED",
        "EXPERIENCE_LLM_ENABLED",
        "EXPERIENCE_SANDBOX_ENABLED",
        "EXPERIENCE_LEARNING_ENABLED",
    ):
        env[key] = "0"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    probe = f"""
import sys
from pathlib import Path
sys.path.insert(0, {str(target)!r})
import experience
assert not any(name == "app" or name.startswith("app.") for name in sys.modules)
from experience import service, retrieval, task_handlers, source_checks, records
assert callable(service.propose_hypotheses)
assert callable(service.task_mutation_guard)
assert callable(retrieval.search_relevant_experiences)
assert callable(retrieval.get_settings)
assert callable(source_checks.refresh_experience_sources)
assert callable(task_handlers.validate_test_harness)
assert callable(task_handlers.handle_experience_test_task)
from experience.api import create_app
app = create_app()
paths = {{route.path for route in app.routes if hasattr(route, "path")}}
assert "/healthz" in paths
assert "/api/experience/v1/tasks/execute" in paths
from experience.infrastructure import http_clients, sandbox_client
assert http_clients.task_runtime is not None
assert http_clients.research is not None
assert http_clients.llm_runtime is not None
assert sandbox_client.is_enabled() is False
from experience import database, schema
schema.initialize_store()
assert database.database_path() == Path({str(database)!r}).resolve()
with database.connection() as conn:
    tables = {{row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}}
    assert "experience_records" in tables
    assert "experience_source_checks" in tables
    assert "experience_embedding_cache" in tables
    assert "experience_schema_migrations" in tables
assert records.list_experiences(limit=10) == []
"""
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False, capture_output=True, text=True,
        env={**env, "EXPERIENCE_DB_PATH": str(database)},
    )
    assert result.returncode == 0, (
        "Experience isolated package probe failed.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert database.is_file()

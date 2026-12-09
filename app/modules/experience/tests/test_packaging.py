from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]


def _install(target: Path, extra: str | None = None) -> None:
    target.mkdir()
    requirement = f".[{extra}]" if extra else str(MODULE_ROOT)
    command = [sys.executable, "-m", "pip", "install", "--target", str(target), requirement]
    if extra is None:
        command.insert(4, "--no-deps")
    subprocess.run(command, cwd=MODULE_ROOT if extra else None, check=True, capture_output=True, text=True)


def test_core_package_installs_without_host_or_optional_dependencies(tmp_path):
    target = tmp_path / "core-target"
    _install(target)
    database = tmp_path / "experience.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["EXPERIENCE_DB_PATH"] = str(database)
    for key in (
        "EXPERIENCE_TASK_RUNTIME_ENABLED",
        "EXPERIENCE_RESEARCH_ENABLED",
        "EXPERIENCE_LLM_ENABLED",
        "EXPERIENCE_SANDBOX_ENABLED",
        "EXPERIENCE_LEARNING_ENABLED",
    ):
        env[key] = "0"
    probe = f"""
import importlib.util
import sqlite3
import sys
from pathlib import Path
sys.path.insert(0, {str(target)!r})
import experience
from experience import service, retrieval, task_handlers, source_checks, records
from experience.infrastructure import http_clients
assert callable(service.propose_hypotheses)
assert callable(retrieval.search_relevant_experiences)
assert callable(source_checks.refresh_experience_sources)
assert callable(task_handlers.validate_test_harness)
assert callable(task_handlers.handle_experience_test_task)
assert http_clients.task_runtime is not None
assert records.list_experiences(limit=10) == []
from experience import database, schema
schema.initialize_store()
assert database.database_path() == Path({str(database)!r}).resolve()
with database.connection() as conn:
    tables = {{row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}}
    assert "experience_records" in tables
    assert "experience_source_checks" in tables
    assert "experience_embedding_cache" in tables
    assert "experience_schema_migrations" in tables
assert all(importlib.util.find_spec(name) is None for name in ("fastapi", "pydantic", "uvicorn", "httpx2"))
assert not any(name == "app" or name.startswith("app.") for name in sys.modules)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, (
        "Experience core clean-install probe failed.\n"
        f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
    )
    assert database.is_file()
    installed = target / "experience"
    assert (installed / "assets" / "ui" / "experience.html").is_file()
    assert (installed / "assets" / "ui" / "experience.js").is_file()


def test_http_extra_exposes_host_free_api(tmp_path):
    target = tmp_path / "http-target"
    _install(target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "from experience.api import create_app; "
        "paths = set(create_app().openapi()['paths']); "
        "assert '/healthz' in paths; "
        "assert '/api/experience/v1/tasks/execute' in paths"
    )
    result = subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_server_extra_declares_standalone_console_command():
    import tomllib

    pyproject = tomllib.loads((MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["scripts"]["experience-api"] == "experience.api.app:main"
    assert "fastapi" in pyproject["project"]["optional-dependencies"]["server"][0]

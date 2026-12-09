from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


def _run_probe(code: str, *, target: Path, database: Path, isolated_no_site: bool) -> None:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["RESEARCH_DB_PATH"] = str(database)
    flags = ["-I", "-S"] if isolated_no_site else ["-I"]
    probe = f"import sys; sys.path.insert(0, {str(target)!r}); " + code
    subprocess.run(
        [sys.executable, *flags, "-c", probe],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


def test_research_core_installs_without_optional_dependencies_and_owns_database(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "core-target"
    target.mkdir()
    database = tmp_path / "research-core.sqlite3"

    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--target", str(target), str(root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    code = """
import importlib.util
for name in ("fastapi", "pydantic", "uvicorn", "opentelemetry"):
    assert importlib.util.find_spec(name) is None, name
import research
from research import discover_sources, validate_plan_payload
from research.repository import record_run, get_run
assert callable(discover_sources)
assert callable(validate_plan_payload)
rid = record_run({
    "goal_sha256": "b" * 64,
    "plan": [
        {"question": "q1", "source_focus": "official", "acceptance_criteria": "c1"},
        {"question": "q2", "source_focus": "official", "acceptance_criteria": "c2"},
    ],
    "completed_steps": 2,
    "total_steps": 2,
    "status": "completed",
})
assert get_run(rid)["completed_steps"] == 2
"""
    _run_probe(code, target=target, database=database, isolated_no_site=True)
    assert database.is_file()


def test_research_http_api_is_available_with_optional_test_dependencies(tmp_path):
    pytest.importorskip("fastapi")
    pytest.importorskip("pydantic")
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    target.mkdir()
    database = tmp_path / "research-http.sqlite3"

    subprocess.run(
        [
            sys.executable, "-m", "pip", "install", "--no-deps",
            "--target", str(target), str(root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    code = """
from research.api import create_router, create_source_router
assert callable(create_router)
assert callable(create_source_router)
"""
    _run_probe(code, target=target, database=database, isolated_no_site=False)

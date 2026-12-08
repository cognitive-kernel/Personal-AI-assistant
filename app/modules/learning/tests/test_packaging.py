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


def test_learning_core_installs_without_host_or_optional_http_dependencies(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    _install(module_root, target)
    database = tmp_path / "learning.sqlite3"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["LEARNING_MODULE_DB_PATH"] = str(database)
    isolated_probe = f"""
import importlib.util
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, {str(target)!r})

import learning_module
from learning_module import assessment_review, retained_knowledge
from learning_module.domain import (
    costs, curricula, curricula_expansion, evidence_gate,
    prompt_registry, oracles, oracle_evaluation,
)
from learning_module.infrastructure.migrations import initialize_learning_store

assert learning_module.score_with_rubric
assert callable(assessment_review.review_assessment_attempt)
assert callable(assessment_review.get_assessment_review)
assert callable(retained_knowledge.get_retained_knowledge_item)
assert curricula.CURRICULA
assert callable(curricula_expansion.extend_curricula)
assert callable(costs.estimate_usage_cost)
assert callable(evidence_gate.evaluate_lesson_evidence)
assert callable(prompt_registry.fingerprint_prompt)
assert callable(oracles.evaluate_candidate_claim)
assert callable(oracle_evaluation.evaluate_oracle_cases)

initialize_learning_store()
db_path = Path({str(database)!r})
with sqlite3.connect(db_path) as connection:
    assert connection.execute("SELECT MAX(version) FROM module_schema_migrations").fetchone()[0] == 4

package_root = Path(learning_module.__file__).parent
ui_assets = package_root / "assets" / "ui"
assert (ui_assets / "learning.js").is_file()
assert (ui_assets / "learning-candidates.js").is_file()
assert (package_root / "docs" / "learning-artifacts.json").is_file()
assert (package_root / "docs" / "prompts" / "learning-review.fa.md").is_file()
assert (package_root / "fixtures" / "learning_oracles_golden_v1.json").is_file()
assert (package_root / "fixtures" / "learning_rubric_calibration.json").is_file()

assert all(importlib.util.find_spec(name) is None for name in ("fastapi", "pydantic", "httpx", "opentelemetry"))
assert not any(name == "app" or name.startswith("app.") for name in sys.modules)
"""
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-c", isolated_probe],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, (
        "Learning core isolated install failed.\n"
        f"stdout:\n{result.stdout}\n"
        f"stderr:\n{result.stderr}"
    )
    assert database.is_file()


def test_http_extra_exposes_learning_route_modules_without_host(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "http-target"
    _install(module_root, target, "http")
    probe = (
        "import sys; "
        f"sys.path.insert(0, {str(target)!r}); "
        "import learning_module.api.candidate_routes; "
        "import learning_module.api.candidate_review_routes; "
        "import learning_module.api.review_routes; "
        "import learning_module.api.browser_learning; "
        "import learning_module.api.claim_test_coverage; "
        "from fastapi import FastAPI; "
        "assert FastAPI is not None"
    )
    subprocess.run(
        [sys.executable, "-I", "-S", "-c", probe],
        check=True,
        capture_output=True,
        text=True,
    )

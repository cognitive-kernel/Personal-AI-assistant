import os
import subprocess
import sys
from pathlib import Path


def test_learning_rubric_installs_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--target",
            str(target),
            str(root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    isolated_probe = """
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
modules_before_learning_import = set(sys.modules)

import learning_module
from learning_module import assessment_review, retained_knowledge
from learning_module.domain import (
    costs,
    curricula,
    curricula_expansion,
    evidence_gate,
    prompt_registry,
    oracles,
    oracle_evaluation,
)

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

ui_assets = Path(learning_module.__file__).parent / "assets" / "ui"
assert (ui_assets / "learning.js").is_file()
assert (ui_assets / "learning-candidates.js").is_file()
assert not any(
    name == "app" or name.startswith("app.")
    for name in (set(sys.modules) - modules_before_learning_import)
)
"""
    subprocess.run(
        [sys.executable, "-I", "-c", isolated_probe, str(target)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )


def test_learning_manifest_declares_verified_standalone_contract():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert 'standalone = true' in manifest
    assert 'standalone = false' not in manifest
    assert 'external = []' in manifest
    assert 'owned = true' in manifest
    assert 'transport = "http"' in manifest
    assert 'contract = "module-task-execution"' in manifest
    assert 'contract = "learning-reviewers/v1"' in manifest

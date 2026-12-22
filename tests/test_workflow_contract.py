from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "autonomous-codex-engineering.yml"


def test_autonomous_engineering_workflow_step_ids_are_unique():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    step_ids = re.findall(r"^\s+id:\s*([A-Za-z0-9_-]+)\s*$", workflow, re.MULTILINE)

    duplicates = sorted({step_id for step_id in step_ids if step_ids.count(step_id) > 1})
    assert not duplicates, f"GitHub Actions step IDs must be unique: {duplicates}"
    assert step_ids.count("context_preflight") == 1
    assert step_ids.count("execute") == 1


def test_autonomous_engineering_prompt_allows_justified_project_wide_fixes():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "You may modify any tracked product source, module, test, documentation, script, project" in workflow
    assert "packaging/build manifest, dependency declaration, or lockfile" in workflow
    assert "relevant tests plus dependency/security audits" in workflow
    assert "Protected control-plane paths are immutable to the Codex task" in workflow


def test_autonomous_engineering_git_publication_stays_with_trusted_controller():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "The Codex process never receives the workflow token" in workflow
    assert "trusted workflow controller alone creates the isolated task" in workflow
    assert ".github/workflows/" in workflow
    assert ".agent-github-state.json" in workflow
    assert "leaves the PR open for owner review" in workflow



def test_autonomous_control_plane_changes_require_full_cross_platform_acceptance():
    tests_workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")

    assert "autonomous_control_plane_change = any(" in tests_workflow
    assert "linux-full-suite:" in tests_workflow
    assert "windows-full-suite:" in tests_workflow
    assert tests_workflow.count("if: needs.scope.outputs.full == 'true'") >= 2

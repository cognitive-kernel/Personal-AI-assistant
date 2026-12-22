from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "autonomous-engineering-cloud.yml"


def test_cloud_engineering_uses_hosted_runner_and_accepts_persian_tasks():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "workflow_dispatch:" in workflow
    assert "Engineering instruction in Persian or any supported language" in workflow
    assert "runs-on: ubuntu-latest" in workflow
    assert "self-hosted" not in workflow
    assert "AUTONOMOUS_ENGINEERING_PROVIDER: openai-compatible" in workflow
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV: AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY" in workflow
    secret_binding = workflow.index("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY: ${{ secrets.AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY }}")
    codex_step = workflow.index("Analyze and implement the requested task")
    review_step = workflow.index("Verify the task report")
    assert codex_step < secret_binding < review_step
    assert "persist-credentials: false" in workflow
    assert "autonomous_engineering_cloud_runtime.py" in workflow


def test_cloud_codex_process_never_receives_the_github_publication_token():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    codex_step = workflow.index("Analyze and implement the requested task")
    publish_step = workflow.index("Push the candidate and open a review-only pull request")
    token_binding = workflow.index("GH_TOKEN: ${{ github.token }}")
    assert codex_step < publish_step < token_binding
    assert "gh pr create" in workflow
    assert "git push --set-upstream origin" in workflow


def test_cloud_workflow_protects_controller_and_dispatches_acceptance_checks():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert '".github/workflows/"' in workflow
    assert "app/modules/autonomous_engineering/infrastructure/state" in workflow
    assert "TASK_COMPLETE" in workflow
    assert "gh workflow run tests.yml" in workflow
    assert "gh workflow run independent-module-tests.yml" in workflow
    assert "gh workflow run dependency-audit.yml" in workflow

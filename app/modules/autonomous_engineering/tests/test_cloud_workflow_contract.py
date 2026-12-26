from __future__ import annotations

from pathlib import Path

import pytest


def _repository_root() -> Path:
    test_path = Path(__file__).resolve()
    for candidate in test_path.parents:
        if (candidate / "app" / "modules" / "autonomous_engineering").is_dir():
            return candidate
    pytest.skip("Autonomous Engineering package root could not be located.", allow_module_level=True)


ROOT = _repository_root()
WORKFLOW = ROOT / ".github" / "workflows" / "autonomous-engineering-cloud.yml"


def _workflow_text() -> str:
    if not WORKFLOW.is_file():
        pytest.skip("GitHub-hosted workflow is validated only in the full repository checkout.")
    return WORKFLOW.read_text(encoding="utf-8")


def test_cloud_engineering_uses_hosted_runner_and_accepts_persian_tasks():
    workflow = _workflow_text()
    assert "workflow_dispatch:" in workflow
    assert "Engineering instruction in Persian or any supported language" in workflow
    assert "runs-on: ubuntu-latest" in workflow
    assert "self-hosted" not in workflow
    assert "AUTONOMOUS_ENGINEERING_PROVIDER: ${{ vars.AUTONOMOUS_ENGINEERING_PROVIDER || 'ollama-local' }}" in workflow
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL: ${{ vars.AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL || 'http://127.0.0.1:11434/v1/' }}" in workflow
    assert 'parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}' in workflow
    assert 'parsed.scheme == "https" and bool(parsed.hostname)' in workflow
    assert "HTTP on a loopback host" in workflow
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API: ${{ vars.AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API || 'chat' }}" in workflow
    assert workflow.count("AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY: ${{ secrets.AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY }}") == 2
    assert "Provision local Ollama inference only when selected" in workflow
    assert "if: env.AUTONOMOUS_ENGINEERING_PROVIDER == 'ollama-local'" in workflow
    assert "maximum_context = 1048576" in workflow
    assert "Remote providers require an HTTPS endpoint and a GitHub Actions API-key secret." in workflow
    assert "ollama pull \"$MODEL\"" in workflow
    assert "OLLAMA_VERSION=0.15.0" in workflow
    assert "AUTONOMOUS_ENGINEERING_CLOUD_OLLAMA_MODEL" in workflow
    assert "AUTONOMOUS_ENGINEERING_CLOUD_OLLAMA_CONTEXT_LENGTH" in workflow
    assert "AUTONOMOUS_ENGINEERING_MODEL" in workflow
    assert "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH" in workflow
    assert "OLLAMA_NO_CLOUD=1" in workflow
    codex_step = workflow.index("Analyze and implement the requested task")
    review_step = workflow.index("Verify the task report")
    assert codex_step < review_step
    assert "persist-credentials: false" in workflow
    assert "autonomous_engineering_cloud_runtime.py" in workflow
    assert "Provision an unprivileged workspace identity" in workflow
    assert 'sudo chmod -R u+rwX "$GITHUB_WORKSPACE"' in workflow
    assert 'sudo --user "$AUTONOMOUS_ENGINEERING_AGENT_USER" -- test -r' in workflow
    assert "AUTONOMOUS_ENGINEERING_AGENT_USER: autonomous-agent" in workflow
    assert "AUTONOMOUS_ENGINEERING_PROGRESS_DIR: /tmp/autonomous-engineering-progress-" in workflow
    assert "AUTONOMOUS_ENGINEERING_PROGRESS_DIR: /tmp/autonomous-engineering-${{ github.run_id }}" not in workflow
    assert "Restore trusted runner ownership of the workspace" in workflow
    assert "Restore trusted Git metadata before reviewing the agent workspace" in workflow
    assert 'BASE_SHA: ${{ github.sha }}' in workflow
    assert "git -c core.hooksPath=/dev/null commit" in workflow
    assert 'git -c core.hooksPath=/dev/null push' in workflow


def test_cloud_codex_process_never_receives_the_github_publication_token():
    workflow = _workflow_text()
    codex_step = workflow.index("Analyze and implement the requested task")
    publish_step = workflow.index("Push the candidate and open a review-only pull request")
    token_binding = workflow.index("GH_TOKEN: ${{ github.token }}")
    assert codex_step < publish_step < token_binding
    assert "gh pr create" in workflow
    assert "git push --set-upstream origin" in workflow


def test_cloud_workflow_protects_controller_and_dispatches_acceptance_checks():
    workflow = _workflow_text()
    assert '".github/workflows/autonomous-engineering-cloud.yml"' in workflow
    assert "app/modules/autonomous_engineering/infrastructure/state" in workflow
    assert "app/modules/autonomous_engineering/scripts/autonomous_engineering_cloud_runtime.py" in workflow
    assert "app/modules/autonomous_engineering/api/host_adapter.py" in workflow
    assert "app/modules/autonomous_engineering/tests/test_cloud_workflow_contract.py" in workflow
    assert "TASK_COMPLETE" in workflow
    assert '{"run_full_suite":true}' in workflow
    assert "gh workflow run tests.yml" in workflow
    assert '--json' in workflow
    assert "gh workflow run independent-module-tests.yml" in workflow
    assert "gh workflow run dependency-audit.yml" in workflow
    assert "gh workflow run browser-e2e.yml" in workflow


def test_dashboard_cloud_button_dispatches_without_local_runner_readiness():
    required_host_files = (
        ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "index.html",
        ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "autonomous-engineering-controls.js",
    )
    if not all(path.is_file() for path in required_host_files):
        pytest.skip("Dashboard assets are not included in the standalone module test package.")
    html = (ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "index.html").read_text(encoding="utf-8")
    controls = (ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "autonomous-engineering-controls.js").read_text(encoding="utf-8")
    routes = (ROOT / "app" / "modules" / "autonomous_engineering" / "api" / "routes.py").read_text(encoding="utf-8")
    adapter = (ROOT / "app" / "modules" / "autonomous_engineering" / "api" / "host_adapter.py").read_text(encoding="utf-8")
    auth = (ROOT / "app" / "modules" / "autonomous_engineering" / "infrastructure" / "github_app_auth.py").read_text(encoding="utf-8")
    contracts = (ROOT / "app" / "modules" / "autonomous_engineering" / "domain" / "contracts.py").read_text(encoding="utf-8")

    assert 'href="https://github.com/cognitive-kernel/Personal-AI-assistant/actions/workflows/autonomous-engineering-cloud.yml"' in html
    assert "actions/workflows/autonomous-codex-engineering.yml" not in html
    assert 'id="send-cloud-task"' in html
    assert 'id="cloud-model"' in html
    assert 'id="cloud-provider-form"' in html
    assert 'id="cloud-provider-api-key"' in html
    assert "autonomous-engineering-cloud-provider.js" in html
    provider_ui = (ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "autonomous-engineering-cloud-provider.js").read_text(encoding="utf-8")
    assert 'request("cloud/provider-settings")' in provider_ui
    assert 'request("cloud/provider-settings", {' in provider_ui
    assert "api_key: $(\"cloud-provider-api-key\").value" in provider_ui
    assert "Runnerهای GitHub" in html
    assert 'request("cloud/dispatch"' in controls
    assert "JSON.stringify({task, model})" in controls
    assert '@router.post("/cloud/dispatch", status_code=202)' in routes
    assert "_github_app_auth.get_installation_token()" in adapter
    assert "AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN" in auth
    assert "AUTONOMOUS_ENGINEERING_DISPATCH_TOKEN_FILE" in auth
    assert "AUTONOMOUS_ENGINEERING_GITHUB_APP_ID" in auth
    assert "AUTONOMOUS_ENGINEERING_GITHUB_INSTALLATION_ID" in auth
    assert "AUTONOMOUS_ENGINEERING_GITHUB_APP_PRIVATE_KEY_FILE" in auth
    assert "actions/workflows/" in adapter
    dispatch = adapter.split("def _dispatch_cloud_task", 1)[1].split("def _dispatch_autonomous_engineering_locked", 1)[0]
    assert "_github_app_auth.get_installation_token()" in dispatch
    assert "ورود شخصی GitHub CLI برای اجرای ابری پذیرفته نمی‌شود" in dispatch
    assert "_authenticated_gh()" not in dispatch
    assert "class CloudTaskRequest" in contracts
    assert 'model: StrictStr = Field(default="", max_length=120)' in contracts
    assert "max_length=20000" in contracts
    assert 'inputs["model"] = model' in adapter


def test_dashboard_describes_cloud_execution_as_primary_and_ollama_as_optional():
    html_path = ROOT / "app" / "modules" / "autonomous_engineering" / "assets" / "ui" / "index.html"
    html = html_path.read_text(encoding="utf-8")

    assert "پیش‌نیازهای اجرای محلی اختیاری (فقط حالت Ollama)" in html
    assert "برای اجرای ابری، Ollama روی Runner موقت GitHub نصب می‌شود" in html
    assert "مسیر اصلی، اجرای ابری است" in html
    assert "Runner موقت Ubuntu" in html
    assert "مدل متن‌باز Ollama روی Runner ابری اجرا می‌شود و به API Key نیاز ندارد" in html
    assert "خاموش‌شدن رایانهٔ کاربر، توقف Ollama محلی یا نبود GPU، اجرای ابری را متوقف نمی‌کند." in html
    assert "Codex با حالت OSS و مدل انتخاب‌شدهٔ Ollama روی رایانهٔ شما اجرا می‌شود" not in html

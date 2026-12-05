from app.modules.autonomous_engineering.scripts.autonomous_engineering_recovery_policy import (
    MANUAL_TASK_PERSIST_STEP,
    TASK_EXECUTION_STEP,
    UNKNOWN,
    classify_failed_run,
)

def test_recovery_message_covers_preflight_failures_without_mislabeling_them_as_schedule_gate():
    from pathlib import Path

    source = (
        Path(__file__).resolve().parents[1]
        / "app"
        / "modules"
        / "autonomous_engineering"
        / "scripts"
        / "autonomous_engineering_recovery.py"
    ).read_text(encoding="utf-8")

    assert "schedule admission" in source
    assert "preflight" in source
    assert "postcondition check" in source
    assert "failed in the schedule gate before task execution" not in source


def test_classifier_names_match_the_autonomous_workflow_contract():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")

    assert "  schedule-gate:" in workflow
    assert "  codex:" in workflow
    assert MANUAL_TASK_PERSIST_STEP in workflow
    assert TASK_EXECUTION_STEP in workflow


def test_malformed_job_or_step_records_are_not_silently_ignored():
    assert classify_failed_run([
        {"name": "codex", "conclusion": "failure", "steps": []},
        None,
    ]) == UNKNOWN
    assert classify_failed_run([
        {"name": "codex", "conclusion": "failure", "steps": [None]},
    ]) == UNKNOWN



def test_runner_runtime_dependencies_are_ready_before_codex_sandbox_smoke():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")

    bootstrap_step = workflow.index(
        "      - name: Bootstrap project-local managed Python runtime for this Runner job"
    )
    resolve_step = workflow.index(
        "      - name: Resolve managed Python runtime under the Runner service identity"
    )
    runtime_step = workflow.index(
        "      - name: Prepare Runner virtual environment and install runtime dependencies"
    )
    codex_smoke_step = workflow.index(
        "      - name: Verify Ollama and a real workspace-confined Codex tool call"
    )
    development_dependencies_step = workflow.index(
        "      - name: Install project dependencies for local test execution"
    )

    assert bootstrap_step < resolve_step < runtime_step < codex_smoke_step < development_dependencies_step

    bootstrap_setup = workflow[bootstrap_step:resolve_step]
    resolved_runtime = workflow[resolve_step:runtime_step]
    runtime_setup = workflow[runtime_step:codex_smoke_step]

    assert '& $bootstrap -RuntimeOnly' in bootstrap_setup
    assert "PAA_VENV_DIR=$selectedVenv" in resolved_runtime
    assert '$venvScripts | Out-File -FilePath $env:GITHUB_PATH' in resolved_runtime
    assert 'Join-Path $candidate "Scripts\\python.exe"' in resolved_runtime
    assert '& $venvPython -m pip install --disable-pip-version-check --retries 10 --timeout 120 -e .' in runtime_setup
    assert 'import psutil, fastapi, uvicorn' in runtime_setup
    assert "python -m venv .venv" not in runtime_setup

    development_setup = workflow[development_dependencies_step:]
    assert '$venvPython -m pip install --disable-pip-version-check --retries 10 --timeout 120 -e ".[dev]"' in development_setup



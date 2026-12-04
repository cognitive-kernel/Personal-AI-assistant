from __future__ import annotations

import pytest

from scripts.autonomous_engineering_recovery_policy import (
    ADMISSION_REJECTED,
    NON_EXECUTION,
    RETRYABLE,
    UNKNOWN,
    MANUAL_TASK_PERSIST_STEP,
    TASK_EXECUTION_STEP,
    classify_failed_run,
    retryable_failure_streak,
)


def _job(name: str, conclusion: str, failed_step: str | None = None) -> dict:
    steps = []
    if failed_step:
        steps.append({"name": failed_step, "conclusion": "failure"})
    return {"name": name, "conclusion": conclusion, "steps": steps}


def test_manual_task_slot_rejection_is_not_an_execution_failure():
    jobs = [_job("schedule-gate", "success"), _job("codex", "failure", MANUAL_TASK_PERSIST_STEP)]

    assert classify_failed_run(jobs) == ADMISSION_REJECTED


def test_schedule_gate_failure_is_not_an_execution_failure():
    jobs = [_job("schedule-gate", "failure", "Apply the configured daily execution frequency")]

    assert classify_failed_run(jobs) == NON_EXECUTION


@pytest.mark.parametrize(
    "failed_step",
    [
        "Use preinstalled system Python under the Runner service identity",
        "Capture live GitHub state with the read-only workflow token",
        "Ensure Codex CLI is installed for the Runner service account",
        "Verify local Ollama and Codex prerequisites",
        "Verify the selected model's allocated Ollama context",
        "Verify Ollama and a real workspace-confined Codex tool call",
        "Install project dependencies for local test execution",
        "Prepare bounded engineering instructions",
        "Recheck durable pause state immediately before task start",
        "Verify persistent Ollama context after autonomous Codex task",
    ],
)
def test_preflight_and_postcondition_failures_do_not_count_as_task_execution(failed_step):
    jobs = [_job("schedule-gate", "success"), _job("codex", "failure", failed_step)]

    assert classify_failed_run(jobs) == NON_EXECUTION


def test_failure_of_the_exact_task_execution_step_is_retryable():
    jobs = [_job("schedule-gate", "success"), _job("codex", "failure", TASK_EXECUTION_STEP)]

    assert classify_failed_run(jobs) == RETRYABLE


def test_job_timeout_without_failed_step_is_unknown_not_guessed_as_execution():
    jobs = [_job("codex", "timed_out")]

    assert classify_failed_run(jobs) == UNKNOWN


def test_ambiguous_failed_job_shape_fails_closed():
    assert classify_failed_run([_job("unknown-job", "failure", "some step")]) == UNKNOWN
    assert classify_failed_run([_job("codex", "failure")]) == UNKNOWN


def test_failure_streak_ignores_admission_and_preflight_failures():
    runs = [
        {"id": 10, "run_number": 10, "head_branch": "main", "conclusion": "failure"},
        {"id": 9, "run_number": 9, "head_branch": "main", "conclusion": "failure"},
        {"id": 8, "run_number": 8, "head_branch": "main", "conclusion": "failure"},
        {"id": 7, "run_number": 7, "head_branch": "main", "conclusion": "success"},
    ]
    jobs = {
        10: [_job("codex", "failure", TASK_EXECUTION_STEP)],
        9: [_job("codex", "failure", MANUAL_TASK_PERSIST_STEP)],
        8: [_job("codex", "failure", "Verify local Ollama and Codex prerequisites")],
    }

    assert retryable_failure_streak(runs, jobs, failed_run_id=10) == 1


def test_success_resets_execution_failure_streak():
    runs = [
        {"id": 12, "run_number": 12, "head_branch": "main", "conclusion": "failure"},
        {"id": 11, "run_number": 11, "head_branch": "main", "conclusion": "success"},
        {"id": 10, "run_number": 10, "head_branch": "main", "conclusion": "failure"},
    ]
    jobs = {
        12: [_job("codex", "failure", TASK_EXECUTION_STEP)],
    }

    assert retryable_failure_streak(runs, jobs, failed_run_id=12) == 1


def test_unknown_historical_failure_blocks_recovery():
    runs = [
        {"id": 10, "run_number": 10, "head_branch": "main", "conclusion": "failure"},
        {"id": 9, "run_number": 9, "head_branch": "main", "conclusion": "failure"},
    ]
    jobs = {
        10: [_job("codex", "failure", TASK_EXECUTION_STEP)],
        9: [_job("unexpected", "failure", "unknown")],
    }

    with pytest.raises(ValueError, match="Unknown workflow failure"):
        retryable_failure_streak(runs, jobs, failed_run_id=10)


def test_triggering_run_must_exist_in_main_history():
    with pytest.raises(ValueError, match="missing from history"):
        retryable_failure_streak([], {}, failed_run_id=123)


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


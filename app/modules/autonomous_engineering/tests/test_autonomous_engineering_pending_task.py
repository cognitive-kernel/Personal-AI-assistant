from scripts.autonomous_engineering_pending_task import validate_manual_task_submission


REPOSITORY = "cognitive-kernel/Personal-AI-assistant"


def _open_pr():
    return {
        "state": "open",
        "user": {"login": "github-actions[bot]"},
        "head": {
            "ref": "codex/local-engineering-123-1-task-1",
            "repo": {"full_name": REPOSITORY},
        },
        "base": {"ref": "main"},
    }


def test_manual_task_is_rejected_while_previous_autonomous_pr_is_open():
    try:
        validate_manual_task_submission(
            manual_task="new task",
            pending_task="",
            open_pull_requests=[_open_pr()],
            repository=REPOSITORY,
        )
    except ValueError as exc:
        assert "previous autonomous task PR is still open" in str(exc)
    else:
        raise AssertionError("A new manual task must not supersede an unaccepted PR.")


def test_powershell_reconciles_github_pr_state_before_rejecting_a_replacement_task():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    script = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "persist_autonomous_manual_task.ps1").read_text(encoding="utf-8")
    pr_reconciliation = script.index("if ($pendingPrFound)")
    replacement_guard = script.index("Another manual task is still pending")
    owner_validation = script.index("Repair-AutonomousTaskOwnerRecord")

    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")
    assert pr_reconciliation < replacement_guard < owner_validation
    assert 'REPLACE_PENDING_TASK: ${{ inputs.replace_pending_task && \'true\' || \'false\' }}' in workflow
    assert 'replace_pending_task=true' in script
    assert 'quarantine-$replacementStamp' in script
    merged_recovery_guard = script.index("merged and awaiting exact post-merge validation")
    assert pr_reconciliation < merged_recovery_guard < replacement_guard
    assert "compare/$mergeSha...main" not in script
    assert "clear_after_verified_post_merge" not in script
    assert 'Repair-AutonomousPendingStateCleanup -StateDirectory $stateDir' in script
    assert 'submitted_correlation_id' in script
    assert 'Add-Member -NotePropertyName correlation_id' in script


def test_different_manual_task_cannot_replace_existing_pending_task():
    try:
        validate_manual_task_submission(
            manual_task="new task",
            pending_task="original task",
            open_pull_requests=[],
            repository=REPOSITORY,
        )
    except ValueError as exc:
        assert "cannot be replaced" in str(exc)
    else:
        raise AssertionError("Pending task replacement must fail closed.")


def test_same_manual_task_can_resume_after_interrupted_run_without_open_pr():
    validate_manual_task_submission(
        manual_task="original task",
        pending_task="original task",
        open_pull_requests=[],
        repository=REPOSITORY,
    )


def test_unrelated_pull_request_does_not_block_manual_task():
    unrelated = _open_pr()
    unrelated["user"]["login"] = "contributor"
    validate_manual_task_submission(
        manual_task="new task",
        pending_task="",
        open_pull_requests=[unrelated],
        repository=REPOSITORY,
    )


def test_empty_recovery_dispatch_preserves_pending_task():
    validate_manual_task_submission(
        manual_task="",
        pending_task="original task",
        open_pull_requests=[_open_pr()],
        repository=REPOSITORY,
    )


def test_manual_task_is_persisted_before_codex_and_ollama_preflight():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")
    capture = workflow.index("Capture live GitHub state with the read-only workflow token")
    codex_install = workflow.index("Ensure Codex CLI is installed for the Runner service account")
    ollama_check = workflow.index("Verify local Ollama and Codex prerequisites")
    sandbox_smoke = workflow.index("Verify Ollama and a real workspace-confined Codex tool call")

    assert capture < codex_install < ollama_check < sandbox_smoke



def test_manual_task_persistence_is_inside_the_single_owned_runner_job():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")
    assert "  persist-manual-task:" not in workflow

    gate_start = workflow.index("  schedule-gate:")
    codex_start = workflow.index("  codex:")
    gate_job = workflow[gate_start:codex_start]
    codex_job = workflow[codex_start:]

    assert "needs: [schedule-gate, prepare-python]" in codex_job
    assert "concurrency:" in codex_job
    assert "group: autonomous-local-engineering-${{ github.repository }}" in codex_job
    assert "runs-on: [self-hosted, Windows, X64, ollama, autonomous-state-owner]" in codex_job

    correlation_step = codex_job.index("Initialize and publish the run correlation ID")
    python_bootstrap = codex_job.index(
        "Bootstrap project-local managed Python runtime for this Runner job"
    )
    node_setup = codex_job.index("Provision the repository-pinned Node.js runtime for this Runner job")
    persist_step = codex_job.index(
        "Persist manual task under the controller's runner and concurrency ownership"
    )
    ollama_preflight = codex_job.index("Verify local Ollama and Codex prerequisites")
    assert correlation_step < python_bootstrap < node_setup < persist_step < ollama_preflight
    assert "      correlation_id:" in workflow
    assert "AUTONOMOUS_ENGINEERING_CORRELATION_ID" in workflow
    assert "AUTONOMOUS_ENGINEERING_JOB_ID" in workflow
    assert "id: correlation" in workflow
    assert "id: execute" in workflow
    assert "AUTONOMOUS_ENGINEERING_STEP_ID: autonomous-engineering-cycle" in workflow
    assert '"--correlation-id", env["AUTONOMOUS_ENGINEERING_CORRELATION_ID"]' in workflow

    assert "A manual task was not accepted because autonomous engineering is paused" in gate_job
    assert "A manual task was not accepted because another run is active or queued" in gate_job
    assert "needs: persist-manual-task" not in workflow

def test_early_manual_task_persistence_script_is_protected_and_validated_in_ci():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    script = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "persist_autonomous_manual_task.ps1").read_text(encoding="utf-8")
    controller = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "autonomous_engineering_cycle.py").read_text(encoding="utf-8")
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")

    assert "app/modules/autonomous_engineering/scripts/windows/persist_autonomous_manual_task.ps1" in controller
    assert "Invoke-RestMethod" in script
    assert "Move-Item -LiteralPath $temporaryPath -Destination $pendingPath -Force" in script
    assert "persist_autonomous_manual_task.ps1" in workflow
    assert "pending-autonomous-pr.json" in script
    assert "AUTONOMOUS_ENGINEERING_PROGRESS_DIR" in script
    assert "still open and must be reviewed before another task can be accepted" in script
    assert "Write-RecoveredPendingPrRecord" in script
    assert "Multiple open autonomous PRs exist" in script
    assert "quarantine-" in script


def test_manual_task_state_uses_one_cross_process_lock_and_capture_is_read_only():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")
    script = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "persist_autonomous_manual_task.ps1").read_text(encoding="utf-8")
    task_state_module = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "AutonomousEngineeringTaskState.psm1").read_text(encoding="utf-8")
    capture_start = workflow.index("from scripts.autonomous_engineering_state_paths import execution_state_directory")
    capture_end = workflow.index("Ensure Codex CLI is installed", capture_start)
    capture = workflow[capture_start:capture_end]

    assert "autonomous-durable-state.lock" in script
    assert "$stateLockStream.Lock(0, 1)" in script
    assert "$stateLockStream.Unlock(0, 1)" in script
    assert "$stateMutex" not in script
    assert 'Local\\PersonalAIAssistant.AutonomousEngineering.State.v1' not in script
    assert "Another autonomous run is active or queued" in script
    assert "AutonomousEngineeringTaskState.psm1" in script
    assert "pending-manual-task-owner.json" in script
    assert "Get-AutonomousTaskDigest" in task_state_module
    assert "$cr = [string][char]13" in task_state_module
    assert "$lf = [string][char]10" in task_state_module
    assert "$Task.Replace($cr + $lf, $lf).Replace($cr, $lf)" in task_state_module
    assert "digest does not match the durable task" in task_state_module
    assert "Repair-AutonomousTaskOwnerRecord" in task_state_module
    assert "schema_version = 2" in task_state_module
    assert "lease_epoch" in task_state_module
    assert "lease_expires_at" in task_state_module
    assert "cannot safely fence" not in task_state_module
    assert "claim_count" in task_state_module
    assert "Repair-AutonomousPendingStateCleanup" in task_state_module
    assert "pending-state-cleanup.json" in task_state_module
    assert "with durable_state_lock(state_dir)" in capture
    assert "The manual task input was not durably persisted" in capture
    assert "temporary.replace(pending_path)" not in capture
    assert "execution_state_directory()" in capture
    assert "reconcile_pending_task_owner_unlocked" in capture
    assert "validate_pending_task_owner_unlocked" in capture
    assert "recover_pending_state_cleanup_unlocked" in capture
    assert "owner_path = pending_task_owner_path(state_dir)" in capture


def test_workflow_pins_local_durable_state_to_one_runner_and_rejects_dropped_manual_tasks():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "autonomous-codex-engineering.yml").read_text(encoding="utf-8")
    provision = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "provision_autonomous_runner.ps1").read_text(encoding="utf-8")

    assert "runs-on: [self-hosted, Windows, X64, ollama, autonomous-state-owner]" in workflow
    assert '"--labels", "ollama,autonomous-state-owner"' in provision
    assert "Ensure-AutonomousStateOwnerLabel" in provision
    assert "Another Runner already owns the autonomous-state-owner label" in provision
    assert "A manual task was not accepted because autonomous engineering is paused" in workflow
    assert "A manual task was not accepted because another run is active or queued" in workflow


def test_owner_record_reader_separates_structural_validation_from_task_digest_matching():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    module = (root / "app" / "modules" / "autonomous_engineering" / "scripts" / "windows" / "AutonomousEngineeringTaskState.psm1").read_text(encoding="utf-8")
    reader_start = module.index("function Get-AutonomousTaskOwnerRecord")
    reader_end = module.index("function Repair-AutonomousTaskOwnerRecord", reader_start)
    reader = module[reader_start:reader_end]

    assert "[AllowEmptyString()][string]$Task" in reader
    assert "if (-not [string]::IsNullOrEmpty($Task))" in reader
    assert reader.index("schema_version") < reader.index("if (-not [string]::IsNullOrEmpty($Task))")
    assert "Get-AutonomousTaskDigest -Task $Task" in reader
    assert "digest does not match the durable task" in reader

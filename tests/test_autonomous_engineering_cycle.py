from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from scripts import autonomous_engineering_cycle as cycle


@pytest.fixture(autouse=True)
def allow_direct_publish_state_machine_tests(monkeypatch: pytest.MonkeyPatch):
    from scripts import autonomous_engineering_pull_requests as pull_requests

    monkeypatch.setattr(pull_requests, "require_parent_repository_execution_lock", lambda run_id: None)


def test_timed_stage_reports_started_and_elapsed_duration(monkeypatch, capsys):
    timestamps = iter((10.0, 12.5))
    monkeypatch.setattr(cycle.time, "monotonic", lambda: next(timestamps))

    with cycle.timed_stage("local tests"):
        pass

    output = capsys.readouterr().out
    assert "[autonomous-timing] stage=local_tests status=started" in output
    assert (
        "[autonomous-timing] stage=local_tests status=finished elapsed_seconds=2.5"
        in output
    )


@pytest.mark.parametrize(
    ("report", "expected"),
    [("TASK_COMPLETE", "TASK_COMPLETE"), ("QUEUE_EMPTY", "QUEUE_EMPTY"), ("TASK_BLOCKED", "TASK_BLOCKED")],
)
def test_task_marker_accepts_exactly_one_marker(tmp_path: Path, report: str, expected: str):
    path = tmp_path / "report.md"
    path.write_text(f"Task result\n{report}\n", encoding="utf-8")
    assert cycle.task_marker(path) == expected


@pytest.mark.parametrize("report", ["", "TASK_UNKNOWN"])
def test_task_marker_rejects_missing_or_ambiguous_marker(tmp_path: Path, report: str):
    path = tmp_path / "report.md"
    path.write_text(report, encoding="utf-8")
    with pytest.raises(RuntimeError):
        cycle.task_marker(path)


def test_task_marker_validates_only_the_last_nonempty_line(tmp_path: Path):
    path = tmp_path / "report.md"
    path.write_text("TASK_COMPLETE\nQUEUE_EMPTY\n", encoding="utf-8")
    assert cycle.task_marker(path) == "QUEUE_EMPTY"
    path.write_text("TASK_COMPLETE\nTASK_COMPLETE\n", encoding="utf-8")
    assert cycle.task_marker(path) == "TASK_COMPLETE"


def test_context_queue_preserves_steps_and_scales_optional_evidence(tmp_path):
    from scripts.autonomous_engineering_cycle_workspace import checkpoint_plan, context_evidence_bytes, evidence_tail, continuation_problem

    path = tmp_path / ".agent-progress.json"
    steps = [{"id": str(i), "status": "pending"} for i in range(4)]
    payload = {"schema_version": 1, "plan": steps}
    path.write_text(json.dumps(payload), encoding="utf-8")
    before = checkpoint_plan(path)
    assert before is not None
    assert continuation_problem(path, before) is not None
    steps[0]["status"] = "completed"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert continuation_problem(path, before) is None
    steps[1]["id"] = "replacement"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert continuation_problem(path, before) is not None

    assert context_evidence_bytes("1024") == 128
    assert context_evidence_bytes("8192") == 1024
    assert context_evidence_bytes("invalid") is None
    assert evidence_tail("abcdefسلام", 5) == "ام"


@pytest.mark.parametrize(
    "detail",
    [
        r'Invalid switch - \ENGINEERING_LOG.md',
        "The syntax of the command is incorrect.",
        "'tool.exe' is not recognized as an internal or external command",
        "Unknown option --bad-flag",
        "Too many parameters",
    ],
)
def test_recoverable_command_usage_errors_are_not_valid_blockers(detail: str):
    from scripts.autonomous_engineering_cycle_workspace import has_recoverable_command_usage_error

    assert has_recoverable_command_usage_error(detail)


@pytest.mark.parametrize(
    "detail",
    [
        "Access is denied by the state directory ACL.",
        "The selected checkpoint has a mismatched patch digest.",
        "The required remote workflow is still running.",
    ],
)
def test_real_operational_blockers_are_not_misclassified_as_command_usage_errors(detail: str):
    from scripts.autonomous_engineering_cycle_workspace import has_recoverable_command_usage_error

    assert not has_recoverable_command_usage_error(detail)


def test_task_marker_classifies_empty_report_missing_marker_and_nonterminal_marker(tmp_path: Path):
    from scripts.autonomous_engineering_cycle_workspace import TaskReportError, TaskReportFailureKind

    report = tmp_path / "report.md"
    report.write_text("", encoding="utf-8")
    with pytest.raises(TaskReportError) as empty:
        cycle.task_marker(report)
    assert empty.value.kind == TaskReportFailureKind.NO_LAST_AGENT_MESSAGE

    report.write_text("Implementation summary without a marker.\n", encoding="utf-8")
    with pytest.raises(TaskReportError) as missing:
        cycle.task_marker(report)
    assert missing.value.kind == TaskReportFailureKind.MISSING_TERMINAL_MARKER

    report.write_text("TASK_COMPLETE\nMore prose after the marker.\n", encoding="utf-8")
    with pytest.raises(TaskReportError) as misplaced:
        cycle.task_marker(report)
    assert misplaced.value.kind == TaskReportFailureKind.MARKER_NOT_FINAL_LINE

    report.write_text("- quoted marker: TASK_COMPLETE\nMore prose after the quote.\n", encoding="utf-8")
    with pytest.raises(TaskReportError) as quoted:
        cycle.task_marker(report)
    assert quoted.value.kind == TaskReportFailureKind.MARKER_NOT_FINAL_LINE

    report.write_text("TASK_COMPLETE.\n", encoding="utf-8")
    with pytest.raises(TaskReportError) as punctuation:
        cycle.task_marker(report)
    assert punctuation.value.kind == TaskReportFailureKind.MARKER_NOT_FINAL_LINE

    report.write_text("- quoted marker: TASK_COMPLETE\nTASK_BLOCKED\n", encoding="utf-8")
    assert cycle.task_marker(report) == "TASK_BLOCKED"


def test_validate_paths_accepts_project_source_tests_and_root_configuration():
    cycle.validate_paths([
        "app/example.py",
        "tests/test_example.py",
        "docs/example.md",
        "scripts/example.py",
        "pyproject.toml",
        "requirements-dev.txt",
        "package-lock.json",
        ".env.example",
    ])


@pytest.mark.parametrize(
    "path",
    [
        "../outside.py",
        ".github/workflows/autonomous-codex-engineering.yml",
        ".github/workflows/tests.yml",
        ".github/CODEOWNERS",
        ".github/dependabot.yml",
        "deploy/production.yml",
        "scripts/autonomous_engineering_cycle.py",
        "scripts/AutonomousWindowsIdentity.psm1",
        "scripts/AutonomousStateBrokerService.csproj",
        "scripts/ensure_autonomous_state_broker.ps1",
        "scripts/autonomous_state_broker_service_posix.py",
        "app/modules/autonomous_engineering/scripts/autonomous_engineering_cycle.py",
        "app/modules/autonomous_engineering/scripts/autonomous_engineering_pull_requests.py",
        "app/modules/autonomous_engineering/infrastructure/state.py",
        "app/modules/autonomous_engineering/scripts/windows/AutonomousWindowsIdentity.psm1",
        "secrets/token.txt",
        "config/secrets.json",
        "secrets.json",
        "token.json",
        ".npmrc",
        ".agent-progress.json",
        "app/.npmrc",
        "app/.env",
        ".env",
        "app/.env.production",
        "data/learning.db",
        "data/modules/chat.sqlite3",
        "logs/agent.log",
        "uploads/user-file.txt",
        "app/../outside.py",
        "app\\outside.py",
        "C:/outside.py",
    ],
)
def test_validate_paths_rejects_control_plane_data_secrets_and_traversal(path: str):
    with pytest.raises(RuntimeError):
        cycle.validate_paths([path])


def test_validate_paths_rejects_symlink_parent_to_protected_path(tmp_path: Path):
    from scripts import autonomous_engineering_cycle_workspace as workspace

    protected_directory = tmp_path / ".github" / "workflows"
    protected_directory.mkdir(parents=True)
    alias = tmp_path / "ordinary"
    try:
        alias.symlink_to(protected_directory, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Directory symlinks are unavailable in this environment: {exc}")

    with pytest.raises(RuntimeError):
        workspace.validate_paths(
            ["ordinary/tests.yml"],
            root=tmp_path,
            allowed=("",),
            protected={".github/workflows/**"},
        )


def test_prepare_commit_stages_all_validated_project_paths_as_literal_pathspecs():
    from scripts import autonomous_engineering_cycle_workspace as workspace

    paths = ["pyproject.toml", "tests/test_workflow_contract.py"]
    commands = []
    validated = []

    def checked(command):
        commands.append(command)
        if "--name-only" in command:
            return "\0".join(paths) + "\0"
        if "--numstat" in command:
            return "\0".join(f"1\t0\t{path}" for path in paths) + "\0"
        if command[:3] == ["git", "rev-parse", "HEAD"]:
            return "candidate-sha"
        return ""

    def validate(candidate_paths):
        validated.append(list(candidate_paths))

    result = workspace.prepare_commit(
        7,
        checked=checked,
        changed_paths=lambda: paths,
        validate_paths=validate,
    )

    assert result == "candidate-sha"
    add_command = next(command for command in commands if command[:2] == ["git", "add"])
    assert add_command == [
        "git", "add", "-A", "--",
        ":(literal)pyproject.toml",
        ":(literal)tests/test_workflow_contract.py",
    ]
    assert validated == [paths, paths]


def test_failed_local_and_github_checks_stop_at_retry_budget_and_preserve_task(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shared_state_tmp_path: Path):
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Complete the selected task.", encoding="utf-8")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    monkeypatch.setattr(cycle, "start_checkpoint_watcher", lambda *args: None)
    stopped = []
    monkeypatch.setattr(cycle, "stop_checkpoint_watcher", lambda *args: stopped.append(args))
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(
        cycle, "api",
        lambda token, repo, method, path, payload=None: [] if path == "pulls?state=open&per_page=100" else {},
    )
    monkeypatch.setattr(cycle, "find_open_autonomous_pr", lambda *args: None)
    head = ["base-sha"]

    def fake_checked(command, **kwargs):
        if command[:3] == ["git", "rev-parse", "HEAD"]:
            return head[0]
        if command[1:3] == ["branch", "--show-current"]:
            return "codex/local-engineering-123-1-task-1"
        return ""

    monkeypatch.setattr(cycle, "checked", fake_checked)
    monkeypatch.setattr(cycle, "changed_paths", lambda: ["app/fix.py"])

    def fake_prepare_commit(task):
        head[0] = "candidate-sha"
        return head[0]

    monkeypatch.setattr(cycle, "prepare_commit", fake_prepare_commit)
    published = []

    def fake_publish(*args, **kwargs):
        published.append(args)
        raise RuntimeError("Per-task draft PR publication failed: Required workflow tests.yml failed for candidate SHA.")

    monkeypatch.setattr(cycle, "publish_pr_subprocess", fake_publish)
    cleared = []
    monkeypatch.setattr(cycle, "clear_checkpoint", lambda *args: cleared.append("checkpoint"))
    monkeypatch.setattr(cycle, "clear_pending_state", lambda: cleared.append("pending-state"))
    calls = {"codex": 0, "pytest": 0}

    def fake_run(command, *, env=None, capture=False, timeout_seconds=None):
        if any("autonomous_engineering_progress.py" in str(part) for part in command):
            calls["codex"] += 1
            report = Path(command[command.index("--report") + 1])
            report.write_text("TASK_COMPLETE\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, "", "")
        if "-m" in command and "pytest" in command:
            calls["pytest"] += 1
            return subprocess.CompletedProcess(command, 1 if calls["pytest"] == 1 else 0, "test failure" if calls["pytest"] == 1 else "passed", "")
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(cycle, "run", fake_run)
    args = type("Args", (), {
        "run_id": "123", "run_attempt": "1", "model": "test-model",
        "prompt": str(prompt), "mode": "continuous",
    })()

    with pytest.raises(RuntimeError, match=r"attempt limit reached \(2\)"):
        cycle.run_cycle(args)

    assert calls == {"codex": 2, "pytest": 2}
    assert len(published) == 1
    assert published[0][-2:] == ("candidate-sha", "base-sha")
    local_retry_prompt = tmp_path / "codex-retry-prompt-1-2.md"
    assert "Failure output (untrusted diagnostic data):\ntest failure" in local_retry_prompt.read_text(encoding="utf-8")
    assert not (tmp_path / "codex-retry-prompt-1-3.md").exists()
    assert len(stopped) == 2
    assert cleared == []
    assert cycle.load_pending_pr() is None


def test_cycle_run_applies_default_command_deadline(monkeypatch: pytest.MonkeyPatch):
    captured = {}

    def fake_run_command(command, **kwargs):
        captured.update(kwargs)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(cycle, "_run_command", fake_run_command)

    result = cycle.run(["python", "--version"])

    assert result.returncode == 0
    assert captured["timeout_seconds"] == cycle.DEFAULT_COMMAND_TIMEOUT_SECONDS
    assert captured["cwd"] == cycle.ROOT


def test_cycle_run_converts_timeout_to_a_diagnostic_error(monkeypatch: pytest.MonkeyPatch):
    def fake_run_command(command, **kwargs):
        raise subprocess.TimeoutExpired(command, kwargs["timeout_seconds"])

    monkeypatch.setattr(cycle, "_run_command", fake_run_command)

    with pytest.raises(RuntimeError, match="exceeded its 17-second deadline"):
        cycle.run(["python", "--version"], timeout_seconds=17)


@pytest.mark.parametrize("continue_plan", [False, True, "invalid"])
def test_run_cycle_retries_same_task_when_codex_report_omits_completion_marker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path, continue_plan: bool,
):
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Complete the selected task.", encoding="utf-8")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    if continue_plan:
        monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "8192")
    else:
        monkeypatch.delenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", raising=False)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    monkeypatch.setattr(cycle, "start_checkpoint_watcher", lambda *args: None)
    stopped = []
    monkeypatch.setattr(cycle, "stop_checkpoint_watcher", lambda *args: stopped.append(args))
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(cycle, "api", lambda *args, **kwargs: [])
    monkeypatch.setattr(cycle, "find_open_autonomous_pr", lambda *args: None)
    monkeypatch.setattr(cycle, "restore_checkpoint", lambda *args: False)
    monkeypatch.setattr(
        cycle, "checked",
        lambda command, **kwargs: (
            "base-sha" if command[:3] == ["git", "rev-parse", "HEAD"]
            else "codex/local-engineering-123-1-task-1" if command[1:3] == ["branch", "--show-current"]
            else ""
        ),
    )
    monkeypatch.setattr(
        cycle, "clear_checkpoint",
        lambda *args: (_ for _ in ()).throw(AssertionError("invalid report must not clear the task checkpoint")),
    )
    calls = {"codex": 0}
    codex_invocations = []

    def fake_run(command, *, env=None, capture=False, timeout_seconds=None):
        assert any("autonomous_engineering_progress.py" in str(part) for part in command)
        codex_invocations.append((command, capture, timeout_seconds))
        calls["codex"] += 1
        if calls["codex"] == 1:
            report = Path(command[command.index("--report") + 1])
            if continue_plan == "invalid":
                report.write_text("Still working.\nTASK_CONTINUE\n", encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, "", "")
            if continue_plan:
                (tmp_path / ".agent-progress.json").write_text(json.dumps({
                    "schema_version": 1,
                    "plan": [{"id": item, "status": status} for item, status in zip(
                        ("audit", "implement", "test", "review"),
                        ("completed", "in_progress", "pending", "pending"),
                    )],
                }), encoding="utf-8")
                report.write_text("Completed audit.\nTASK_CONTINUE\n", encoding="utf-8")
                return subprocess.CompletedProcess(command, 0, "", "")
            report.write_text("The implementation is described, but the terminal marker is missing.\n", encoding="utf-8")
            return subprocess.CompletedProcess(command, 0, "", "")
        return subprocess.CompletedProcess(command, 1, "", "simulated failure in the repair attempt")

    monkeypatch.setattr(cycle, "run", fake_run)
    args = type("Args", (), {
        "run_id": "123", "run_attempt": "1", "model": "test-model",
        "prompt": str(prompt), "mode": "continuous",
    })()

    with pytest.raises(RuntimeError, match=r"attempt limit reached \(2\)"):
        cycle.run_cycle(args)

    if continue_plan == "invalid":
        assert calls["codex"] == len(stopped) == 2
        command, _, timeout = codex_invocations[1]
        assert "--timeout-seconds" in command and timeout <= 630
        retry = Path(command[command.index("--prompt") + 1]).read_text(encoding="utf-8")
        assert "TASK_CONTINUE was rejected" in retry
        assert "Repair the saved .agent-progress.json for this SAME task." in retry
        return

    if continue_plan:
        assert calls["codex"] == len(stopped) == 2
        retry_prompt = Path(codex_invocations[1][0][codex_invocations[1][0].index("--prompt") + 1])
        retry_text = retry_prompt.read_text(encoding="utf-8")
        assert "Continue the checkpointed plan" in retry_text
        assert "next unfinished step of the SAME task" in retry_text
        assert "1024 UTF-8 bytes" in retry_text
        assert "Required repair after failed verification" not in retry_text
        assert cycle.load_pending_pr() is None
        return

    retry_prompt = tmp_path / "codex-retry-prompt-1-2.md"
    retry_text = retry_prompt.read_text(encoding="utf-8")
    assert calls["codex"] == 2
    assert codex_invocations[0][1] is True
    assert "--timeout-seconds" not in codex_invocations[0][0]
    assert codex_invocations[1][1] is True
    timeout_index = codex_invocations[1][0].index("--timeout-seconds")
    assert 1 <= int(codex_invocations[1][0][timeout_index + 1]) <= 600
    assert codex_invocations[1][2] <= 630
    assert "valid terminal completion marker" in retry_text
    assert "do not reset or discard the existing worktree/checkpoint" in retry_text
    assert "do not repeat completed implementation or rerun broad tests" in retry_text
    assert "Fix the root cause, add or update regression tests" not in retry_text
    assert cycle.CODEX_RETRY_POLICY.max_elapsed_seconds == 45 * 60
    assert cycle.TASK_RETRY_POLICY.max_elapsed_seconds == 90 * 60
    assert "last non-empty line is exactly one plain marker" in retry_text
    assert "TASK_COMPLETE, QUEUE_EMPTY, TASK_BLOCKED" in retry_text
    assert "SAME task" in retry_text
    assert "Do not select or start another task" in retry_text
    assert len(stopped) == 2
    assert prompt.read_text(encoding="utf-8") == "Complete the selected task."
    assert cycle.load_pending_pr() is None


def test_run_cycle_stops_without_blind_retry_when_codex_has_no_final_agent_message(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Complete the selected task.", encoding="utf-8")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    state_root = shared_state_tmp_path / "autonomous-state"
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state_root))
    monkeypatch.setattr(cycle, "start_checkpoint_watcher", lambda *args: None)
    stopped = []
    monkeypatch.setattr(cycle, "stop_checkpoint_watcher", lambda *args: stopped.append(args))
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(cycle, "api", lambda *args, **kwargs: [])
    monkeypatch.setattr(cycle, "find_open_autonomous_pr", lambda *args: None)
    monkeypatch.setattr(cycle, "restore_checkpoint", lambda *args: False)
    monkeypatch.setattr(cycle, "checked", lambda command, **kwargs: (
        "base-sha" if command[:3] == ["git", "rev-parse", "HEAD"]
        else "codex/local-engineering-123-1-task-1" if command[1:3] == ["branch", "--show-current"]
        else ""
    ))
    calls = []

    def fake_run(command, *, env=None, capture=False, timeout_seconds=None):
        calls.append(command)
        report = Path(command[command.index("--report") + 1])
        report.with_suffix(report.suffix + ".status.json").write_text(json.dumps({
            "schema_version": 1,
            "final_agent_message_present": False,
            "missing_message_reason": "turn_failed_or_tool_error",
            "turn_completed": False,
            "turn_failed": True,
            "jsonl_event_count": 19,
            "process_exit_code": 1,
        }), encoding="utf-8")
        return subprocess.CompletedProcess(command, 1, "", "tool call did not complete")

    monkeypatch.setattr(cycle, "run", fake_run)
    args = type("Args", (), {
        "run_id": "123", "run_attempt": "1", "model": "test-model",
        "prompt": str(prompt), "mode": "continuous",
    })()
    with pytest.raises(RuntimeError, match="no final agent message"):
        cycle.run_cycle(args)

    assert len(calls) == 1
    assert len(stopped) == 1
    saved = json.loads((state_root / "run-diagnostics" / "123.json").read_text(encoding="utf-8"))
    entry = saved["diagnostics"][-1]
    assert entry["category"] == "no_last_agent_message"
    assert "reason=turn_failed_or_tool_error" in entry["summary"]
    assert "turn_failed=True" in entry["summary"]
    assert "jsonl_event_count=19" in entry["summary"]
    assert "tool call did not complete" in entry["detail"]
    assert prompt.read_text(encoding="utf-8") == "Complete the selected task."


def test_run_cycle_bounds_failed_codex_attempts_and_preserves_task(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path):
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Complete the selected task.", encoding="utf-8")
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    monkeypatch.setattr(cycle, "start_checkpoint_watcher", lambda *args: None)
    stopped = []
    monkeypatch.setattr(cycle, "stop_checkpoint_watcher", lambda *args: stopped.append(args))
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(cycle, "api", lambda *args, **kwargs: [])
    monkeypatch.setattr(cycle, "find_open_autonomous_pr", lambda *args: None)
    monkeypatch.setattr(cycle, "restore_checkpoint", lambda *args: False)
    monkeypatch.setattr(
        cycle, "checked",
        lambda command, **kwargs: (
            "base-sha" if command[:3] == ["git", "rev-parse", "HEAD"]
            else "codex/local-engineering-123-1-task-1" if command[1:3] == ["branch", "--show-current"]
            else ""
        ),
    )
    monkeypatch.setattr(
        cycle, "clear_checkpoint",
        lambda *args: (_ for _ in ()).throw(AssertionError("failed task checkpoint must not be cleared")),
    )
    calls = {"codex": 0}

    def fake_run(command, *, env=None, capture=False, timeout_seconds=None):
        assert any("autonomous_engineering_progress.py" in str(part) for part in command)
        assert timeout_seconds == cycle.CODEX_TASK_TIMEOUT_SECONDS + 30
        calls["codex"] += 1
        return subprocess.CompletedProcess(command, 1, "", "simulated Codex failure")

    monkeypatch.setattr(cycle, "run", fake_run)
    args = type("Args", (), {
        "run_id": "123", "run_attempt": "1", "model": "test-model",
        "prompt": str(prompt), "mode": "continuous",
    })()

    with pytest.raises(RuntimeError, match=r"attempt limit reached \(2\)"):
        cycle.run_cycle(args)

    assert calls["codex"] == 2
    assert len(stopped) == 2
    retry_prompt = tmp_path / "codex-retry-prompt-1-2.md"
    retry_text = retry_prompt.read_text(encoding="utf-8")
    assert "Codex process exited with code 1" in retry_text
    assert "simulated Codex failure" in retry_text
    assert "Sanitized diagnostic from the failed Codex attempt" in retry_text
    assert prompt.read_text(encoding="utf-8") == "Complete the selected task."


def test_find_open_autonomous_pr_detects_pending_generated_review(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(cycle, "api", lambda *args: [{
        "number": 77,
        "html_url": "https://github.com/owner/repository/pull/77",
        "head": {
            "ref": "codex/local-engineering-100-1-task-1",
            "sha": "a" * 40,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": "b" * 40},
        "user": {"login": "github-actions[bot]"},
        "draft": False,
        "node_id": "PR_node",
    }])

    result = cycle.find_open_autonomous_pr("token", "owner/repository")

    assert result == {
        "number": 77,
        "url": "https://github.com/owner/repository/pull/77",
        "head_sha": "a" * 40,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-100-1-task-1",
        "draft": False,
        "node_id": "PR_node",
    }


def test_find_open_autonomous_pr_ignores_non_controller_authored_branches(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(cycle, "api", lambda *args: [{
        "number": 78,
        "html_url": "https://github.com/owner/repository/pull/78",
        "head": {
            "ref": "codex/local-engineering-101-1-task-1",
            "sha": "a" * 40,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": "b" * 40},
        "user": {"login": "untrusted-contributor"},
    }])

    assert cycle.find_open_autonomous_pr("token", "owner/repository") is None


def test_complete_pending_pr_rejects_non_controller_author(monkeypatch: pytest.MonkeyPatch):
    head_sha = "a" * 40
    base_sha = "b" * 40
    current = {
        "number": 79,
        "state": "open",
        "user": {"login": "untrusted-contributor"},
        "head": {
            "ref": "codex/local-engineering-102-1-task-1",
            "sha": head_sha,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": base_sha},
    }
    monkeypatch.setattr(cycle, "api", lambda *args, **kwargs: current)

    with pytest.raises(RuntimeError, match="Pending PR identity or base changed"):
        cycle.complete_pending_pr("token", "owner/repository", {
            "number": 79,
            "head_sha": head_sha,
            "base_sha": base_sha,
        }, "102", 1)


def test_run_cycle_recovers_open_task_pr_and_waits_for_owner_merge(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    records = []
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    live_pr = {
        "number": 77,
        "html_url": "https://github.com/owner/repository/pull/77",
        "state": "open",
        "merged": False,
        "user": {"login": "github-actions[bot]"},
        "head": {
            "ref": "codex/local-engineering-77-1-task-1",
            "sha": "a" * 40,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": "b" * 40},
    }
    monkeypatch.setattr(cycle, "complete_pending_pr", lambda *args: {
        "number": 77, "url": "https://github.com/owner/repository/pull/77",
        "head_sha": "a" * 40, "base_sha": "b" * 40,
        "validated": True, "merged": False, "awaiting_review": True,
    })
    monkeypatch.setattr(cycle, "clear_checkpoint", lambda *args: (_ for _ in ()).throw(AssertionError("checkpoint cleared before owner merge")))
    monkeypatch.setattr(cycle, "clear_pending_state", lambda: (_ for _ in ()).throw(AssertionError("pending state cleared before owner merge")))
    monkeypatch.setattr(
        cycle, "api",
        lambda token, repo, method, path, payload=None: (
            [live_pr] if path == "pulls?state=open&per_page=100"
            else live_pr if path == "pulls/77"
            else {}
        ),
    )
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: records.append((args, kwargs)))

    args = type("Args", (), {
        "run_id": "200", "run_attempt": "1", "model": "test-model",
        "prompt": "unused", "mode": "continuous",
    })()

    assert cycle.run_cycle(args) == 0
    assert len(records) == 2
    assert records[-1][0][2] == "publication"
    assert "بازبینی مالک" in records[-1][0][4]


def test_publish_pull_request_leaves_exact_sha_validated_pr_open_for_owner_merge(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path):
    base_sha = "b" * 40
    head_sha = "c" * 40
    calls = []
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    created = {
        "number": 12,
        "state": "open",
        "merged": False,
        "draft": False,
        "html_url": "https://github.com/owner/repository/pull/12",
        "user": {"login": "github-actions[bot]"},
        "merged_by": {"login": "repository-owner", "type": "User"},
        "head": {"sha": head_sha, "repo": {"full_name": "owner/repository"}},
        "base": {"ref": "main", "sha": base_sha},
    }
    refreshed = {**created}

    monkeypatch.setattr(cycle, "git_auth_env", lambda token: {})
    monkeypatch.setattr(cycle, "checked", lambda command, **kwargs: calls.append(("git", command)) or "")

    def fake_api(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        if method == "GET" and path.startswith("pulls?state=open"):
            return []
        if method == "POST" and path == "pulls":
            assert payload["draft"] is False
            return created
        if method == "GET" and path == "pulls/12":
            return refreshed
        if method == "GET" and path == "branches/main":
            return {"commit": {"sha": base_sha}}
        raise AssertionError((method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)
    validations = []

    def dispatch_after_owner_record(*args):
        validations.append(args)
        assert cycle.load_pending_pr()["number"] == 12

    monkeypatch.setattr(cycle, "dispatch_and_wait_all", dispatch_after_owner_record)

    result = cycle.publish_pull_request(
        "token", "owner/repository", "codex/local-engineering-1-1-task-1",
        1, "123", head_sha, base_sha,
    )

    assert result == {
        "number": 12,
        "url": "https://github.com/owner/repository/pull/12",
        "head_sha": head_sha,
        "base_sha": base_sha,
        "branch": "codex/local-engineering-1-1-task-1",
        "run_id": "123",
        "task": 1,
        "validated": True,
        "merged": False,
        "awaiting_review": True,
        "draft": False,
    }
    assert len(validations) == 1
    assert not any(call[0] == "PUT" and str(call[1]).endswith("/merge") for call in calls if len(call) > 1)
    created_payload = next(call[2] for call in calls if call[0] == "POST" and call[1] == "pulls")
    assert "\n" in created_payload["body"]
    assert "\\n" not in created_payload["body"]
    assert cycle.load_pending_pr()["number"] == 12

def test_publish_pull_request_rejects_non_controller_authored_pr(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    base_sha = "b" * 40
    head_sha = "c" * 40
    monkeypatch.setattr(cycle, "_autonomous_state_dir", lambda: tmp_path / "state")
    pr = {
        "number": 14,
        "draft": False,
        "user": {"login": "untrusted-contributor"},
        "head": {"sha": head_sha, "repo": {"full_name": "owner/repository"}},
        "base": {"ref": "main", "sha": base_sha},
    }
    monkeypatch.setattr(cycle, "git_auth_env", lambda token: {})
    monkeypatch.setattr(cycle, "checked", lambda command, **kwargs: "")
    monkeypatch.setattr(
        cycle,
        "api",
        lambda token, repo, method, path, payload=None:
            [] if method == "GET" and path.startswith("pulls?state=open")
            else pr if method == "POST" and path == "pulls"
            else None,
    )

    with pytest.raises(RuntimeError, match="Refusing publication"):
        cycle.publish_pull_request(
            "token", "owner/repository", "codex/local-engineering-1-1-task-1",
            1, "123", head_sha, base_sha,
        )


def test_publish_pull_request_rejects_head_changed_after_exact_sha_checks(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    base_sha = "b" * 40
    head_sha = "c" * 40
    changed_sha = "d" * 40
    monkeypatch.setattr(cycle, "_autonomous_state_dir", lambda: tmp_path / "state")
    pr = {
        "number": 13,
        "draft": False,
        "user": {"login": "github-actions[bot]"},
        "head": {"sha": head_sha, "repo": {"full_name": "owner/repository"}},
        "base": {"ref": "main", "sha": base_sha},
        "html_url": "https://github.com/owner/repository/pull/13",
    }
    refreshed = {
        **pr,
        "head": {"sha": changed_sha},
    }

    monkeypatch.setattr(cycle, "git_auth_env", lambda token: {})
    monkeypatch.setattr(cycle, "checked", lambda command, **kwargs: "")
    monkeypatch.setattr(
        cycle, "api",
        lambda token, repo, method, path, payload=None:
            [] if method == "GET" and path.startswith("pulls?state=open")
            else pr if method == "POST" and path == "pulls"
            else refreshed if method == "GET" and path == "pulls/13"
            else {"commit": {"sha": base_sha}},
    )
    monkeypatch.setattr(cycle, "dispatch_and_wait_all", lambda *args: None)

    with pytest.raises(RuntimeError, match="PR head changed during exact-SHA validation"):
        cycle.publish_pull_request(
            "token", "owner/repository", "codex/local-engineering-1-1-task-1",
            1, "123", head_sha, base_sha,
        )

    # The durable owner record must be written under the exact same root whose
    # lock protected publication, even when later exact-SHA validation fails.
    import json
    saved = json.loads((tmp_path / "state" / "pending-autonomous-pr.json").read_text(encoding="utf-8"))
    assert saved["number"] == 13
    assert saved["head_sha"] == head_sha


def test_git_auth_environment_keeps_token_out_of_child_environment(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GH_TOKEN", "secret-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GITHUB_TOKEN", "secret-token")

    env = cycle.git_auth_env("secret-token")

    assert "GH_TOKEN" not in env
    assert "GITHUB_TOKEN" not in env
    assert env["GIT_CONFIG_KEY_0"] == "http.extraheader"
    assert env["GIT_CONFIG_VALUE_0"].startswith("AUTHORIZATION: basic ")

def test_durable_checkpoint_restores_modified_and_new_files(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    import subprocess
    from scripts import autonomous_engineering_checkpoint as checkpoint

    root = tmp_path / "repo"
    (root / "app").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "docs").mkdir()
    (root / "scripts").mkdir()
    (root / "docs" / ".keep").write_text("docs\\n", encoding="utf-8")
    (root / "scripts" / ".keep").write_text("scripts\\n", encoding="utf-8")
    subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Checkpoint Test"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "checkpoint@example.invalid"], cwd=root, check=True)
    source = root / "app" / "module.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=root, check=True, capture_output=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

    source.write_text("VALUE = 2\n", encoding="utf-8")
    new_test = root / "tests" / "test_new.py"
    new_test.write_text("def test_new():\n    assert True\n", encoding="utf-8")
    state = tmp_path / "ProgramData"
    monkeypatch.setattr(checkpoint, "ROOT", root)
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)

    shared_index = root / ".git" / "index"
    index_before = shared_index.read_bytes()
    checkpoint.write_snapshot(base_sha, "101", 1)
    assert shared_index.read_bytes() == index_before, (
        "Checkpoint snapshotting must not mutate the shared Git index"
    )
    subprocess.run(["git", "reset", "--hard", base_sha], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "clean", "-fd"], cwd=root, check=True, capture_output=True)

    assert checkpoint.restore(base_sha) is True
    assert source.read_text(encoding="utf-8") == "VALUE = 2\n"
    assert new_test.read_text(encoding="utf-8") == "def test_new():\n    assert True\n"


def test_durable_checkpoint_restores_onto_a_new_main_when_patch_context_is_unchanged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    import subprocess
    from scripts import autonomous_engineering_checkpoint as checkpoint

    root = tmp_path / "repo"
    (root / "app").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "docs").mkdir()
    (root / "scripts").mkdir()
    (root / "docs" / ".keep").write_text("docs\\n", encoding="utf-8")
    (root / "scripts" / ".keep").write_text("scripts\\n", encoding="utf-8")
    subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Checkpoint Test"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "checkpoint@example.invalid"], cwd=root, check=True)
    source = root / "app" / "module.py"
    source.write_text("VALUE = 1\\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=root, check=True, capture_output=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    source.write_text("VALUE = 2\\n", encoding="utf-8")
    monkeypatch.setattr(checkpoint, "ROOT", root)
    state = tmp_path / "ProgramData"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)
    checkpoint.write_snapshot(base_sha, "102", 1)

    (root / "docs" / "main-update.md").write_text("unrelated main update\\n", encoding="utf-8")
    subprocess.run(["git", "add", "docs/main-update.md"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "unrelated main update"], cwd=root, check=True, capture_output=True)
    current_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(["git", "reset", "--hard", current_sha], cwd=root, check=True, capture_output=True)

    assert current_sha != base_sha
    assert checkpoint.restore(current_sha) is True
    assert source.read_text(encoding="utf-8") == "VALUE = 2\\n"
    assert (root / "docs" / "main-update.md").read_text(encoding="utf-8") == "unrelated main update\\n"


def test_durable_checkpoint_refreshes_watcher_metadata_when_patch_is_unchanged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    import json
    import subprocess
    from scripts import autonomous_engineering_checkpoint as checkpoint

    root = tmp_path / "repo"
    (root / "app").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "docs").mkdir()
    (root / "scripts").mkdir()
    source = root / "app" / "module.py"
    source.write_text("VALUE = 1\\n", encoding="utf-8")
    subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Checkpoint Test"], cwd=root, check=True)
    subprocess.run(["git", "config", "user.email", "checkpoint@example.invalid"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "commit", "-m", "base"], cwd=root, check=True, capture_output=True)
    base_sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True).stdout.strip()

    source.write_text("VALUE = 2\\n", encoding="utf-8")
    monkeypatch.setattr(checkpoint, "ROOT", root)
    state = tmp_path / "ProgramData"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)

    checkpoint.write_snapshot(base_sha, "103", 1)
    original_patch = checkpoint.paths("103", 1)["patch"].read_bytes()
    checkpoint.write_snapshot(base_sha, "103", 1, watcher_pid=4321)

    metadata = json.loads(checkpoint.paths("103", 1)["metadata"].read_text(encoding="utf-8"))
    assert metadata["watcher_pid"] == 4321
    assert checkpoint.paths("103", 1)["patch"].read_bytes() == original_patch


def test_checkpoint_watcher_persists_initial_snapshot_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from scripts import autonomous_engineering_checkpoint as checkpoint

    state = tmp_path / "ProgramData"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)

    def fail_snapshot(*args, **kwargs):
        raise RuntimeError("simulated snapshot failure")

    monkeypatch.setattr(checkpoint, "_write_snapshot_unlocked", fail_snapshot)

    with pytest.raises(RuntimeError, match="simulated snapshot failure"):
        checkpoint.watch("a" * 40, "104", 1, 5)

    assert "simulated snapshot failure" in (state / "worktree-checkpoint-104-1.error").read_text(encoding="utf-8")
    assert not (state / "worktree-checkpoint-104-1.ready").exists()


def test_checkpoint_watcher_real_process_publishes_run_scoped_readiness(checkpoint_workspace):
    import sys
    import sysconfig
    import time

    from scripts import autonomous_engineering_checkpoint as checkpoint

    root = Path(__file__).resolve().parents[1]
    repository, state, launcher, base_sha = checkpoint_workspace
    env = os.environ.copy()
    runtime = sysconfig.get_paths()
    env["PYTHONPATH"] = os.pathsep.join([str(root), runtime["purelib"], runtime["platlib"]])
    run_id = f"integration-{os.getpid()}"
    task = 91
    # Match the production launch path: on Windows, bypass the venv launcher
    # so the process PID recorded by the watcher is the Popen PID.
    watcher_executable = getattr(sys, "_base_executable", sys.executable)
    process = subprocess.Popen(
        [
            watcher_executable,
            str(launcher),
            "watch",
            "--base-sha", base_sha,
            "--run-id", run_id,
            "--task", str(task),
            "--interval", "5",
        ],
        cwd=repository,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    ready_path = state / f"worktree-checkpoint-{run_id}-{task}.ready"
    error_path = state / f"worktree-checkpoint-{run_id}-{task}.error"
    metadata_path = checkpoint.paths(run_id, task)["metadata"]
    try:
        deadline = time.monotonic() + 20
        metadata = None
        while time.monotonic() < deadline and process.poll() is None:
            if error_path.is_file():
                break
            if metadata_path.is_file():
                try:
                    candidate = json.loads(metadata_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    candidate = None
                if isinstance(candidate, dict) and candidate.get("watcher_ready") is True:
                    metadata = candidate
                    break
            time.sleep(0.1)
        assert not error_path.exists(), (
            error_path.read_text(encoding="utf-8") if error_path.exists() else ""
        )
        assert metadata is not None, (
            process.stdout.read() if process.poll() is not None else "watcher readiness timed out"
        )
        assert metadata["schema_version"] == 4
        assert metadata["base_sha"] == base_sha
        assert metadata["run_id"] == run_id
        assert metadata["task"] == task
        assert metadata["watcher_pid"] == process.pid
        assert isinstance(metadata["watcher_started_at"], (int, float))
        assert metadata["watcher_started_at"] > 0
        assert not ready_path.exists(), "Readiness must not depend on a secondary marker file"
    finally:
        checkpoint.paths(run_id, task)["stop"].write_text("stop\\n", encoding="utf-8")
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def test_checkpoint_readiness_is_committed_without_a_secondary_marker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    import json
    from scripts import autonomous_engineering_checkpoint as checkpoint
    from scripts.autonomous_engineering_checkpoint_contract import build_checkpoint_metadata

    state_root = tmp_path / "ProgramData"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state_root)

    def prepare_snapshot(base_sha, run_id, task, watcher_pid, watcher_started_at, *, state=None):
        paths = state if state is not None else checkpoint.paths(run_id, task)
        state_root.mkdir(parents=True, exist_ok=True)
        metadata = build_checkpoint_metadata(
            base_sha=base_sha,
            run_id=run_id,
            task=task,
            watcher_pid=watcher_pid,
            watcher_started_at=watcher_started_at,
            updated_at=1.0,
            patch_bytes=0,
        )
        checkpoint._atomic_write(
            paths["metadata"], json.dumps(metadata, sort_keys=True) + "\n"
        )
        paths["stop"].write_text("stop\n", encoding="utf-8")

    monkeypatch.setattr(checkpoint, "_write_snapshot_unlocked", prepare_snapshot)
    assert checkpoint.watch("a" * 40, "106", 1, 5) == 0

    metadata = json.loads(
        (state_root / "worktree-checkpoint-106-1.json").read_text(encoding="utf-8")
    )
    assert metadata["watcher_ready"] is True
    assert metadata["watcher_pid"] == __import__("os").getpid()
    assert not (state_root / "worktree-checkpoint-106-1.ready").exists()
    assert not (state_root / "worktree-checkpoint-106-1.error").exists()

def test_checkpoint_watcher_cannot_lose_a_fast_readiness_signal(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path):
    import json
    import os
    from types import SimpleNamespace
    from scripts import autonomous_engineering_checkpoint as checkpoint

    state = shared_state_tmp_path / "ProgramData" / "PersonalAIAssistant" / "autonomous-engineering"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)
    state.mkdir(parents=True)
    monkeypatch.setenv("PROGRAMDATA", str(shared_state_tmp_path / "ProgramData"))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", raising=False)
    monkeypatch.setattr(
        cycle, "os",
        SimpleNamespace(name="nt", getenv=os.getenv, environ=os.environ, path=os.path, pathsep=os.pathsep),
    )
    ticks = iter((0.0, 0.0, 31.0))
    monkeypatch.setattr(cycle.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(cycle.time, "sleep", lambda _: None)

    class FakeProcess:
        pid = 4321

        def __init__(self, *args, **kwargs):
            checkpoint.paths("105", 1)["metadata"].write_text(
                json.dumps({
                    "schema_version": 4,
                    "watcher_ready": True,
                    "run_id": "105",
                    "task": 1,
                    "base_sha": "a" * 40,
                    "watcher_pid": 4321,
                    "watcher_started_at": 1234.5,
                }),
                encoding="utf-8",
            )

        def poll(self):
            return None

        def terminate(self):
            return None

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(cycle.subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(cycle, "process_start_time", lambda pid: 1234.5)

    assert cycle.start_checkpoint_watcher("a" * 40, "105", 1) is not None


def test_complete_pending_draft_pr_revalidates_checks_and_leaves_pr_open(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path):
    base_sha = "b" * 40
    head_sha = "c" * 40
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "autonomous-state"))
    current = {
        "number": 77,
        "state": "open",
        "node_id": "PR_node",
        "draft": True,
        "user": {"login": "github-actions[bot]"},
        "head": {
            "ref": "codex/local-engineering-77-1-task-1",
            "sha": head_sha,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": base_sha},
        "html_url": "https://github.com/owner/repository/pull/77",
    }
    ready = {**current, "draft": False}
    calls = []
    responses = [current, ready, {"commit": {"sha": base_sha}}]

    def fake_api(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        if method == "GET" and path in {"pulls/77", "branches/main"}:
            return responses.pop(0)
        raise AssertionError((method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "graphql", lambda token, query, variables: {
        "convertPullRequestToReadyForReview": {"pullRequest": {"isDraft": False}}
    })
    validations = []
    monkeypatch.setattr(cycle, "dispatch_and_wait_all", lambda *args: validations.append(args))
    monkeypatch.setattr(cycle, "clear_checkpoint", lambda *args: (_ for _ in ()).throw(AssertionError("checkpoint cleared before owner merge")))

    result = cycle.complete_pending_pr("token", "owner/repository", {
        "number": 77,
        "url": "https://github.com/owner/repository/pull/77",
        "head_sha": head_sha,
        "base_sha": base_sha,
        "branch": "codex/local-engineering-77-1-task-1",
        "draft": True,
        "node_id": "PR_node",
    }, "77", 1)

    assert result["validated"] is True
    assert result["merged"] is False
    assert result["awaiting_review"] is True
    assert len(validations) == 1
    assert not any(call[0] == "PUT" and str(call[1]).endswith("/merge") for call in calls)
    assert cycle.load_pending_pr()["number"] == 77



def test_checkpoint_readiness_contract_rejects_wrong_owner_or_base():
    from scripts.autonomous_engineering_checkpoint_contract import (
        build_checkpoint_metadata,
        metadata_confirms_watcher_ready,
    )

    metadata = build_checkpoint_metadata(
        base_sha="a" * 40,
        run_id="run-1",
        task=2,
        watcher_pid=4321,
        watcher_started_at=1234.5,
        updated_at=1.0,
        patch_bytes=0,
    )
    assert metadata_confirms_watcher_ready(
        metadata, base_sha="a" * 40, run_id="run-1", task=2, watcher_pid=4321
    )
    assert not metadata_confirms_watcher_ready(
        metadata, base_sha="b" * 40, run_id="run-1", task=2, watcher_pid=4321
    )
    assert not metadata_confirms_watcher_ready(
        metadata, base_sha="a" * 40, run_id="run-2", task=2, watcher_pid=4321
    )
    assert not metadata_confirms_watcher_ready(
        metadata, base_sha="a" * 40, run_id="run-1", task=2, watcher_pid=4322
    )
    assert not metadata_confirms_watcher_ready(
        metadata, base_sha="a" * 40, run_id="run-1", task=2,
        watcher_pid=4321, watcher_started_at=9999.0,
    )

def test_checkpoint_paths_are_isolated_for_each_run_and_task(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    from scripts import autonomous_engineering_checkpoint as checkpoint

    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    first = checkpoint.paths("run-100", 1)
    second = checkpoint.paths("run-200", 1)
    third = checkpoint.paths("run-100", 2)

    assert first["patch"] != second["patch"]
    assert first["metadata"] != second["metadata"]
    assert first["stop"] != second["stop"]
    assert first["patch"] != third["patch"]
    assert first["plan"] != third["plan"]


def test_repository_execution_lock_rejects_a_second_process(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path, isolated_lock_child):
    import os
    import sys
    from scripts import autonomous_engineering_cycle as cycle

    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path))
    code = isolated_lock_child + (
        "from scripts.autonomous_engineering_cycle import repository_execution_lock; "
        "lock=repository_execution_lock('second-run','1'); lock.__enter__(); lock.__exit__(None,None,None)"
    )
    with cycle.repository_execution_lock("first-run", "1"):
        child = subprocess.run(
            [sys.executable, "-c", code],
            cwd=Path(__file__).resolve().parents[1],
            env=os.environ.copy(),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        assert child.returncode != 0
        assert "Another autonomous execution owns this repository worktree" in child.stderr



def test_checkpoint_watcher_uses_base_interpreter_with_venv_dependencies(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    import json
    import os
    import sys
    from types import SimpleNamespace
    from scripts import autonomous_engineering_checkpoint as checkpoint
    from scripts import autonomous_engineering_cycle as cycle

    state = shared_state_tmp_path / "ProgramData" / "PersonalAIAssistant" / "autonomous-engineering"
    monkeypatch.setattr(checkpoint, "store_dir", lambda: state)
    monkeypatch.setenv("PROGRAMDATA", str(shared_state_tmp_path / "ProgramData"))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", raising=False)
    monkeypatch.setattr(
        cycle, "os",
        SimpleNamespace(name="nt", getenv=os.getenv, environ=os.environ, path=os.path, pathsep=os.pathsep),
    )
    monkeypatch.setattr(cycle.sys, "_base_executable", str(tmp_path / "python.exe"), raising=False)
    monkeypatch.setattr(cycle.sys, "executable", str(tmp_path / ".venv" / "Scripts" / "python.exe"))
    monkeypatch.setattr(cycle.sysconfig, "get_paths", lambda: {
        "purelib": str(tmp_path / ".venv" / "Lib" / "site-packages")
    })
    monkeypatch.setenv("PYTHONPATH", "existing-python-path")
    captured = {}

    class FakeProcess:
        pid = 4321

        def __init__(self, command, **kwargs):
            captured["command"] = command
            captured["env"] = kwargs["env"]
            checkpoint.paths("107", 1)["metadata"].write_text(
                json.dumps({
                    "schema_version": 4, "watcher_ready": True,
                    "run_id": "107", "task": 1, "base_sha": "a" * 40,
                    "watcher_pid": self.pid,
                    "watcher_started_at": 1234.5,
                }),
                encoding="utf-8",
            )

        def poll(self):
            return None

        def terminate(self):
            return None

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(cycle.subprocess, "Popen", FakeProcess)
    monkeypatch.setattr(cycle, "process_start_time", lambda pid: 1234.5)
    monkeypatch.setattr(cycle.time, "monotonic", lambda: 0.0)

    assert cycle.start_checkpoint_watcher("a" * 40, "107", 1) is not None
    assert captured["command"][0] == str(tmp_path / "python.exe")
    assert captured["env"]["PYTHONPATH"].split(os.pathsep) == [
        str(cycle.ROOT.resolve()),
        str(tmp_path / ".venv" / "Lib" / "site-packages"),
        "existing-python-path",
    ]



def test_windows_codex_command_uses_call_without_nested_cmd_quoting(monkeypatch, tmp_path: Path):
    from scripts import autonomous_engineering_progress as progress

    monkeypatch.setenv("COMSPEC", r"C:\Windows\System32\cmd.exe")
    executable = str(tmp_path / "profile" / "AppData" / "Roaming" / "npm" / "codex.CMD")
    command = progress.codex_command(executable, ["exec", "--json", "-"])

    assert command[0] == progress.sys.executable
    assert command[1].endswith("autonomous_engineering_codex_runner.py")
    assert command[command.index("--timeout-seconds") + 1] == "1800"
    native_start = command.index("--") + 1
    assert command[native_start:] == [
        r"C:\Windows\System32\cmd.exe", "/d", "/c", "call",
        executable, "exec", "--json", "-",
    ]


def test_codex_arguments_pin_ollama_and_selected_windows_sandbox(monkeypatch):
    from scripts import autonomous_engineering_progress as progress

    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "64000")
    monkeypatch.setenv("CODEX_WINDOWS_SANDBOX_BACKEND", "elevated")
    arguments = progress.codex_arguments("gpt-oss:20b", "codex-report.md")

    assert arguments[:5] == [
        "exec", "-c", 'model_provider="ollama-local"',
        "-c", 'windows.sandbox="elevated"',
    ]
    overrides = [
        arguments[i + 1] for i, value in enumerate(arguments[:-1]) if value == "-c"
    ]
    assert "sandbox_workspace_write.exclude_slash_tmp=true" in overrides
    assert any(value.startswith("model_catalog_json=") for value in overrides)
    assert 'model_providers.ollama-local.name="Ollama local"' in overrides
    assert 'model_providers.ollama-local.base_url="http://127.0.0.1:11434/v1/"' in overrides
    assert 'model_providers.ollama-local.wire_api="responses"' in overrides
    assert "model_providers.ollama-local.requires_openai_auth=false" in overrides
    assert "--oss" not in arguments
    assert arguments[arguments.index("--sandbox"):arguments.index("--sandbox") + 2] == [
        "--sandbox", "workspace-write",
    ]
    # Keep the custom provider separate from Codex's reserved built-in namespace.
    assert not any(value.startswith("model_providers.ollama.") for value in overrides)
    assert arguments[arguments.index("--model") + 1] == "gpt-oss:20b"


def test_codex_arguments_reject_unverified_windows_sandbox_backend(monkeypatch):
    import pytest
    from scripts import autonomous_engineering_progress as progress

    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "64000")
    monkeypatch.setenv("CODEX_WINDOWS_SANDBOX_BACKEND", "danger-full-access")
    with pytest.raises(ValueError, match=r"must be 'mxc', 'elevated', or 'unelevated'"):
        progress.codex_arguments("gpt-oss:20b", "codex-report.md")


def test_codex_arguments_allow_restricted_unelevated_backend(monkeypatch):
    from scripts import autonomous_engineering_progress as progress

    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "64000")
    monkeypatch.setenv("CODEX_WINDOWS_SANDBOX_BACKEND", "unelevated")
    arguments = progress.codex_arguments("gpt-oss:20b", "codex-report.md")

    assert 'windows.sandbox="unelevated"' in arguments
    assert arguments[arguments.index("--sandbox") + 1] == "workspace-write"


def test_autonomous_workflow_gates_unelevated_sandbox_behind_explicit_opt_in():
    workflow = (
        Path(__file__).resolve().parents[1]
        / ".github" / "workflows" / "autonomous-codex-engineering.yml"
    ).read_text(encoding="utf-8")

    assert "AUTONOMOUS_ENGINEERING_ALLOW_UNELEVATED_SANDBOX" in workflow
    assert "$sandboxBackends = @(\"mxc\")" in workflow
    assert 'if ($env:AUTONOMOUS_ENGINEERING_ALLOW_UNELEVATED_SANDBOX -eq "true")' in workflow
    assert "weaker network isolation" in workflow
    assert "disabled by default" in workflow


def test_run_codex_handles_early_child_exit_without_broken_pipe_traceback(monkeypatch, tmp_path, shared_state_tmp_path):
    from types import SimpleNamespace
    from scripts import autonomous_engineering_progress as progress

    prompt = tmp_path / "prompt.md"
    prompt.write_text("Do the task", encoding="utf-8")
    monkeypatch.setattr(progress.shutil, "which", lambda _: r"C:\\npm\\codex.CMD")
    monkeypatch.setattr(progress, "codex_command", lambda executable, arguments, **kwargs: ["cmd.exe", "/d", "/c", "call", executable, *arguments])
    monkeypatch.setattr(progress, "persist", lambda record: True)
    class NoOpProcessJob:
        CREATE_SUSPENDED = progress.WindowsProcessJob.CREATE_SUSPENDED

        def __enter__(self):
            return self

        def assign_and_resume(self, process):
            return None

        def terminate_remaining_processes(self, exit_code, timeout_seconds=5.0):
            return False

        def close(self):
            return None

    monkeypatch.setattr(progress, "WindowsProcessJob", NoOpProcessJob)
    monkeypatch.setattr(progress, "PLAN_FILE", tmp_path / ".agent-progress.json")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "progress"))
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "64000")

    class BrokenInput:
        def write(self, value):
            raise BrokenPipeError(32, "pipe closed")

        def close(self):
            return None

    class FakeProcess:
        stdin = BrokenInput()
        stdout = iter(())
        returncode = 1

        def wait(self):
            return self.returncode

        def poll(self):
            return self.returncode

    monkeypatch.setattr(progress.subprocess, "Popen", lambda *args, **kwargs: FakeProcess())
    args = SimpleNamespace(
        model="gpt-oss:20b", prompt=str(prompt), report=str(tmp_path / "report.md"),
        run_id="123", run_attempt="1",
    )

    assert progress.run_codex(args) == 1


def test_codex_smoke_evidence_requires_a_real_successful_command_and_final_turn():
    from scripts import autonomous_engineering_progress as progress

    command_text = (
        "python -c from pathlib import Path; p=Path('.codex-sandbox-probe.tmp'); "
        "p.write_text('ok'); assert p.read_text() == 'ok'; p.unlink(); "
        "print('CODEX_WORKSPACE_SANDBOX_OK')"
    )
    events = [
        {"type": "item.started", "item": {
            "id": "command-1", "type": "command_execution",
            "command": command_text, "status": "in_progress",
        }},
        # Codex CLI completion events may omit command; correlate by item.id.
        {"type": "item.completed", "item": {
            "id": "command-1", "type": "command_execution",
            "aggregated_output": "CODEX_WORKSPACE_SANDBOX_OK\\n",
            "exit_code": 0, "status": "completed",
        }},
        {"type": "item.completed", "item": {
            "type": "agent_message", "text": "OLLAMA_PROVIDER_AND_SANDBOX_OK",
        }},
        {"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}},
    ]

    evidence = progress.codex_smoke_evidence(
        events, "CODEX_WORKSPACE_SANDBOX_OK", "OLLAMA_PROVIDER_AND_SANDBOX_OK",
        [".codex-sandbox-probe.tmp", "write_text", "read_text", "unlink"],
    )

    assert evidence["passed"] is True
    assert all(evidence["checks"].values())
    assert evidence["command_exit_code"] == 0
    assert evidence["command_started_count"] == 1
    assert evidence["command_completed_count"] == 1
    assert evidence["agent_message_count"] == 1
    assert evidence["turn_usage"] == {"input_tokens": 10, "output_tokens": 2}
    assert "command" not in evidence
    assert "agent_message" not in evidence
    assert all("command" not in item for item in evidence["command_summaries"])




def test_codex_smoke_evidence_exposes_only_sanitized_command_failure_details():
    from scripts import autonomous_engineering_progress as progress

    events = [
        {"type": "item.started", "item": {
            "id": "command-1", "type": "command_execution",
            "command": "python -c private-command", "status": "in_progress",
        }},
        {"type": "item.completed", "item": {
            "id": "command-1", "type": "command_execution",
            "aggregated_output": (
                "The system cannot find the path specified: "
                "C:\\Users\\runner-svc\\AppData\\Local\\Temp\\private.tmp"
            ),
            "exit_code": 1, "status": "failed",
        }},
        {"type": "turn.completed"},
    ]

    evidence = progress.codex_smoke_evidence(
        events, "CODEX_WORKSPACE_SANDBOX_OK", "", ["private-command"],
    )

    failure = evidence["command_summaries"][0]
    assert evidence["passed"] is False
    assert failure["failure_category"] == "path_not_found"
    assert "aggregated_output" in failure["failure_field_names"]
    assert "<windows-path>" in failure["failure_signature"]
    assert "runner-svc" not in failure["failure_signature"]
    assert "private-command" not in failure["failure_signature"]
    assert "private.tmp" not in failure["failure_signature"]

def test_codex_smoke_evidence_accepts_multiple_successful_calls_with_one_verified_probe():
    from scripts import autonomous_engineering_progress as progress

    probe = (
        "python -c from pathlib import Path; p=Path('.codex-sandbox-probe.tmp'); "
        "p.write_text('ok'); assert p.read_text() == 'ok'; p.unlink(); "
        "print('CODEX_WORKSPACE_SANDBOX_OK')"
    )
    events = [
        {"type": "item.started", "item": {
            "id": "command-1", "type": "command_execution",
            "command": "python -c print('bounded-precheck')", "status": "in_progress",
        }},
        {"type": "item.completed", "item": {
            "id": "command-1", "type": "command_execution",
            "aggregated_output": "bounded-precheck", "exit_code": 0, "status": "completed",
        }},
        {"type": "item.started", "item": {
            "id": "command-2", "type": "command_execution",
            "command": probe, "status": "in_progress",
        }},
        {"type": "item.completed", "item": {
            "id": "command-2", "type": "command_execution",
            "aggregated_output": "CODEX_WORKSPACE_SANDBOX_OK", "exit_code": 0, "status": "completed",
        }},
        {"type": "item.completed", "item": {
            "type": "agent_message", "text": "OLLAMA_PROVIDER_AND_SANDBOX_OK",
        }},
        {"type": "turn.completed"},
    ]

    evidence = progress.codex_smoke_evidence(
        events, "CODEX_WORKSPACE_SANDBOX_OK", "OLLAMA_PROVIDER_AND_SANDBOX_OK",
        [".codex-sandbox-probe.tmp", "write_text", "read_text", "unlink"],
    )

    assert evidence["passed"] is True
    assert evidence["command_started_count"] == 2
    assert evidence["command_completed_count"] == 2
    assert evidence["checks"]["command_events_are_paired"] is True
    assert evidence["checks"]["all_commands_completed_successfully"] is True
    assert evidence["checks"]["exactly_one_verified_workspace_probe"] is True


def test_codex_tool_smoke_does_not_require_a_final_text_message():
    from scripts import autonomous_engineering_progress as progress

    command = (
        "python -c from pathlib import Path; p=Path('.codex-sandbox-probe.tmp'); "
        "p.write_text('ok'); assert p.read_text() == 'ok'; p.unlink(); "
        "print('CODEX_WORKSPACE_SANDBOX_OK')"
    )
    events = [
        {"type": "item.started", "item": {
            "id": "command-1", "type": "command_execution",
            "command": command, "status": "in_progress",
        }},
        {"type": "item.completed", "item": {
            "id": "command-1", "type": "command_execution",
            "aggregated_output": "CODEX_WORKSPACE_SANDBOX_OK",
            "exit_code": 0, "status": "completed",
        }},
        {"type": "turn.completed"},
    ]

    evidence = progress.codex_smoke_evidence(
        events, "CODEX_WORKSPACE_SANDBOX_OK", "",
        [".codex-sandbox-probe.tmp", "write_text", "read_text", "unlink"],
    )

    assert evidence["passed"] is True
    assert evidence["agent_message_count"] == 0
    assert evidence["checks"]["expected_agent_message"] is True
    assert evidence["agent_message_matches_expected"] is True



@pytest.mark.parametrize(
    "mutation",
    [
        "no_command",
        "nonzero_exit",
        "missing_output_marker",
        "no_turn_completed",
        "turn_failed",
        "duplicate_command",
        "wrong_command",
        "missing_command_start",
        "mismatched_command_start",
        "wrong_agent_message",
        "item_error",
    ],
)
def test_codex_smoke_evidence_rejects_unproven_or_failed_execution(mutation: str):
    from scripts import autonomous_engineering_progress as progress

    command_text = (
        "python -c from pathlib import Path; p=Path('.codex-sandbox-probe.tmp'); "
        "p.write_text('ok'); assert p.read_text() == 'ok'; p.unlink(); "
        "print('CODEX_WORKSPACE_SANDBOX_OK')"
    )
    command = {
        "type": "item.completed",
        "item": {
            "id": "command-1", "type": "command_execution",
            "command": command_text,
            "aggregated_output": "CODEX_WORKSPACE_SANDBOX_OK\\n",
            "exit_code": 0, "status": "completed",
        },
    }
    command_started = {"type": "item.started", "item": {
        "id": "command-1", "type": "command_execution",
        "command": command_text, "status": "in_progress",
    }}
    message = {
        "type": "item.completed",
        "item": {"type": "agent_message", "text": "OLLAMA_PROVIDER_AND_SANDBOX_OK"},
    }
    events = [command_started, command, message, {"type": "turn.completed"}]

    if mutation == "no_command":
        events.remove(command)
    elif mutation == "nonzero_exit":
        command["item"]["exit_code"] = 1
        command["item"]["status"] = "failed"
    elif mutation == "missing_output_marker":
        command["item"]["aggregated_output"] = "different output"
    elif mutation == "no_turn_completed":
        events.remove(events[-1])
    elif mutation == "turn_failed":
        events.append({"type": "turn.failed", "error": {"message": "failed"}})
    elif mutation == "duplicate_command":
        events.insert(1, dict(command))
    elif mutation == "wrong_command":
        command["item"]["command"] = "python -c print(CODEX_WORKSPACE_SANDBOX_OK)"
    elif mutation == "missing_command_start":
        events.remove(command_started)
    elif mutation == "mismatched_command_start":
        command_started["item"]["command"] = "python -c print(CODEX_WORKSPACE_SANDBOX_OK)"
    elif mutation == "wrong_agent_message":
        message["item"]["text"] = "I think it worked"
    elif mutation == "item_error":
        events.append({
            "type": "item.completed",
            "item": {"type": "error", "message": "tool execution failed"},
        })

    evidence = progress.codex_smoke_evidence(
        events, "CODEX_WORKSPACE_SANDBOX_OK", "OLLAMA_PROVIDER_AND_SANDBOX_OK",
        [".codex-sandbox-probe.tmp", "write_text", "read_text", "unlink"],
    )

    assert evidence["passed"] is False
    assert not all(evidence["checks"].values())

def test_codex_smoke_evidence_report_is_written_atomically(tmp_path: Path):
    import json
    from scripts import autonomous_engineering_progress as progress

    destination = tmp_path / "nested" / "evidence.json"
    evidence = {"passed": True, "checks": {"command_exit_code_zero": True}}

    progress.write_smoke_evidence(str(destination), evidence)

    assert json.loads(destination.read_text(encoding="utf-8")) == evidence
    assert not destination.with_suffix(".json.tmp").exists()

def test_windows_sandbox_diagnostic_cancels_only_older_queued_runs_and_uses_unique_probe_paths():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github" / "workflows" / "codex-windows-sandbox-diagnostic.yml").read_text(encoding="utf-8")
    cleanup_start = workflow.index("  cancel-stale-diagnostics:")
    sandbox_start = workflow.index("  sandbox-diagnostic:")
    cleanup_job = workflow[cleanup_start:sandbox_start]
    sandbox_job = workflow[sandbox_start:]

    assert "runs-on: ubuntu-latest" in cleanup_job
    assert "actions: write" in cleanup_job
    assert "continue-on-error: true" in cleanup_job
    assert "run.status -eq \"queued\"" in cleanup_job
    assert "actions/runs/$($run.id)/jobs?per_page=100" in cleanup_job
    assert "run.status -eq \"in_progress\"" in cleanup_job
    assert "activeSandbox" in cleanup_job
    assert "sandboxJobs | Where-Object { $_.status -eq \"in_progress\" }" in cleanup_job
    assert "$shouldCancel = -not $activeSandbox" in cleanup_job
    assert "run.run_number -ge" in cleanup_job
    assert "continue" in cleanup_job
    assert "/cancel" in cleanup_job
    assert "/force-cancel" in cleanup_job
    assert "concurrency:" not in cleanup_job
    assert "needs: cancel-stale-diagnostics" in sandbox_job
    sandbox_job_header = sandbox_job.split("steps:", 1)[0]
    assert "if: always()" not in sandbox_job_header
    assert "scripts/verify_ollama_context.ps1" in workflow.replace("\\", "/")
    assert "GITHUB_RUN_ID" in sandbox_job
    assert "GITHUB_RUN_ATTEMPT" in sandbox_job
    assert ".codex-sandbox-probe-$($env:GITHUB_RUN_ID)-$($env:GITHUB_RUN_ATTEMPT).tmp" in sandbox_job
    assert "--require-command-fragment \"$probeFileName\"" in sandbox_job
    assert ".codex-sandbox-probe.tmp" not in sandbox_job

def test_complete_merged_pr_requires_owner_merge_and_post_merge_exact_sha_checks(monkeypatch: pytest.MonkeyPatch):
    merge_sha = "e" * 40
    head_sha = "c" * 40
    pending = {
        "number": 88,
        "url": "https://github.com/owner/repository/pull/88",
        "head_sha": head_sha,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-88-1-task-1",
        "run_id": "88",
        "task": 1,
    }
    current = {
        "number": 88,
        "state": "closed",
        "merged": True,
        "merge_commit_sha": merge_sha,
        "html_url": "https://github.com/owner/repository/pull/88",
        "user": {"login": "github-actions[bot]"},
        "merged_by": {"login": "repository-owner", "type": "User"},
        "head": {
            "ref": pending["branch"],
            "sha": head_sha,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": merge_sha},
    }
    calls = []
    monkeypatch.setattr(cycle, "api", lambda token, repo, method, path, payload=None: (
        calls.append((method, path, payload))
        or current if path == "pulls/88"
        else {"commit": {"sha": merge_sha}}
    ))
    validations = []
    cleared = []
    monkeypatch.setattr(cycle, "dispatch_and_wait_all", lambda *args: validations.append(args))
    monkeypatch.setattr(cycle, "clear_checkpoint", lambda *args: cleared.append(("checkpoint", *args)))
    def fake_clear_pending_state(*, expected_pr, retire_checkpoint):
        assert expected_pr == pending
        retire_checkpoint()
        cleared.append("pending-state")

    monkeypatch.setattr(cycle, "clear_pending_state", fake_clear_pending_state)

    result = cycle.complete_merged_pr("token", "owner/repository", pending)

    assert result["merged"] is True
    assert result["post_merge_validated"] is True
    assert result["merge_sha"] == merge_sha
    assert validations == [("token", "owner/repository", ("tests.yml", "browser-e2e.yml", "dependency-audit.yml"), "main", merge_sha)]
    assert cleared == [("checkpoint", "88", 1), "pending-state"]
    assert not any(method == "PUT" and str(path).endswith("/merge") for method, path, _ in calls)


def test_complete_merged_pr_rejects_bot_merge_actor(monkeypatch: pytest.MonkeyPatch):
    merge_sha = "f" * 40
    pending = {
        "number": 89,
        "url": "https://github.com/owner/repository/pull/89",
        "head_sha": "d" * 40,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-89-1-task-1",
        "run_id": "89",
        "task": 1,
    }
    current = {
        "number": 89,
        "state": "closed",
        "merged": True,
        "merge_commit_sha": merge_sha,
        "html_url": pending["url"],
        "user": {"login": "github-actions[bot]"},
        "merged_by": {"login": "github-actions[bot]", "type": "Bot"},
        "head": {"ref": pending["branch"], "sha": pending["head_sha"], "repo": {"full_name": "owner/repository"}},
        "base": {"ref": "main", "sha": merge_sha},
    }
    calls = []
    monkeypatch.setattr(cycle, "api", lambda token, repo, method, path, payload=None: (
        calls.append((method, path, payload)) or current
    ))
    cleared = []
    monkeypatch.setattr(cycle, "clear_checkpoint", lambda *args: cleared.append("checkpoint"))
    monkeypatch.setattr(cycle, "clear_pending_state", lambda: cleared.append("pending-state"))
    monkeypatch.setattr(cycle, "dispatch_and_wait_all", lambda *args: pytest.fail("bot merge must not advance the queue"))

    with pytest.raises(RuntimeError, match="exact reviewed candidate"):
        cycle.complete_merged_pr("token", "owner/repository", pending)
    assert cleared == []
    assert not any(method == "PUT" and str(path).endswith("/merge") for method, path, _ in calls)


def test_pending_pr_state_round_trips_atomically_and_rejects_corruption(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, shared_state_tmp_path: Path):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "state"))
    pending = {
        "number": 91,
        "url": "https://github.com/owner/repository/pull/91",
        "head_sha": "c" * 40,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-91-1-task-1",
        "run_id": "91",
        "task": 1,
    }

    cycle.save_pending_pr(pending, "owner/repository")
    assert cycle.load_pending_pr() == pending
    assert not cycle._pending_pr_path().with_name(cycle._pending_pr_path().name + f".{__import__('os').getpid()}.tmp").exists()

    cycle._pending_pr_path().write_text("{broken", encoding="utf-8")
    with pytest.raises(RuntimeError, match="unreadable"):
        cycle.load_pending_pr()


def test_codex_arguments_refuse_to_invent_context_without_ollama_preflight(monkeypatch):
    import pytest
    from scripts import autonomous_engineering_progress as progress

    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", raising=False)
    with pytest.raises(ValueError, match="verified Ollama context preflight"):
        progress.codex_arguments("qwen3:14b-codex-ctx32768", "codex-report.md")


def test_clear_pending_state_removes_task_and_pr_only_with_current_fence(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    import json
    from scripts.autonomous_engineering_pending_pr_state import save_pending_pr_unlocked
    from scripts.autonomous_engineering_pending_task_state import claim_pending_task_owner_unlocked, owner_fence
    from scripts.autonomous_engineering_state_lock import durable_state_lock

    state_dir = shared_state_tmp_path / "durable-state"
    state_dir.mkdir()
    task = "task"
    (state_dir / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state_dir))
    with durable_state_lock(state_dir):
        owner = claim_pending_task_owner_unlocked(
            state_dir, task, "7300", 1, source="manual_dispatch",
        )
        pending = {
            "number": 42,
            "url": "https://github.com/owner/repository/pull/42",
            "head_sha": "a" * 40,
            "base_sha": "b" * 40,
            "branch": "codex/local-engineering-7300-1-task-1",
            "run_id": "7300",
            "task": 1,
            "task_owner_fence": owner_fence(owner),
        }
        save_pending_pr_unlocked(pending, "owner/repository", state_dir)

    cycle.clear_pending_state(expected_pr=pending)

    assert not (state_dir / "pending-manual-task.txt").exists()
    assert not (state_dir / "pending-autonomous-pr.json").exists()
    assert not (state_dir / "pending-manual-task-owner.json").exists()

def test_recovered_open_pr_is_persisted_before_exact_sha_ci(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    head_sha = "a" * 40
    base_sha = "b" * 40
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path / "state"))
    current = {
        "number": 79,
        "state": "open",
        "merged": False,
        "draft": False,
        "html_url": "https://github.com/owner/repository/pull/79",
        "user": {"login": "github-actions[bot]"},
        "head": {
            "ref": "codex/local-engineering-79-1-task-1",
            "sha": head_sha,
            "repo": {"full_name": "owner/repository"},
        },
        "base": {"ref": "main", "sha": base_sha},
    }

    def fake_api(token, repo, method, path, payload=None):
        if method == "GET" and path == "pulls/79":
            return current
        if method == "GET" and path == "branches/main":
            return {"commit": {"sha": base_sha}}
        raise AssertionError((method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)

    def dispatch_after_owner_record(*args):
        pending = cycle.load_pending_pr()
        assert pending["number"] == 79
        assert pending["head_sha"] == head_sha

    monkeypatch.setattr(cycle, "dispatch_and_wait_all", dispatch_after_owner_record)

    result = cycle.complete_pending_pr(
        "token",
        "owner/repository",
        {
            "number": 79,
            "head_sha": head_sha,
            "base_sha": base_sha,
            "branch": "codex/local-engineering-79-1-task-1",
        },
        "79",
        1,
    )

    assert result["validated"] is True
    assert result["awaiting_review"] is True



def test_autonomous_windows_workflows_do_not_pin_tools_to_a_specific_user_or_python_install():
    root = Path(__file__).resolve().parents[1]
    workflow_paths = (
        root / ".github" / "workflows" / "autonomous-codex-engineering.yml",
        root / ".github" / "workflows" / "codex-windows-sandbox-diagnostic.yml",
    )
    for workflow_path in workflow_paths:
        content = workflow_path.read_text(encoding="utf-8")
        lowered = content.casefold()
        assert r"c:\users\admin" not in lowered
        assert r"c:\program files\python311" not in lowered
        assert "get-command ollama" not in lowered
        assert "autonomousollamaruntime.psm1" in lowered

        if workflow_path.name == "autonomous-codex-engineering.yml":
            assert "bootstrap.ps1" in lowered
            assert "paa_venv_dir" in lowered
            assert "actions/setup-python@" not in lowered
        else:
            assert "get-command python" in lowered

def test_persist_run_diagnostic_appends_redacted_report_details(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(cycle, "_autonomous_state_dir", lambda: tmp_path)
    correlation_id = "c" * 32
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_CORRELATION_ID", correlation_id)
    monkeypatch.setenv("GITHUB_JOB", "codex")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_JOB_ID", "987654321")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_STEP_ID", "autonomous-engineering-cycle")

    assert cycle.persist_run_diagnostic(
        "12345", "1", task=1, attempt=2,
        stage="codex_decision", category="task_blocked",
        summary="Codex marked task 1 as blocked.",
        detail="The sandbox policy rejected the requested operation. Bearer bearer-secret-value Authorization: Basic dXNlcjpwYXNzd29yZA== ghp_0123456789abcdefghijklmnopqrstuvwxyz sk-proj-0123456789abcdefghijklmnopqrstuv eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.signaturelongtoken password=hunter2 OPENAI_API_KEY=sk-test-value CLIENT_SECRET=client-secret-value",
    )
    assert cycle.persist_run_diagnostic(
        "12345", "1", task=1, attempt=2,
        stage="controller", category="RuntimeError",
        summary="Codex reported task 1 as blocked.",
    )

    saved = json.loads((tmp_path / "run-diagnostics" / "12345.json").read_text(encoding="utf-8"))
    assert saved["schema_version"] == 1
    assert saved["run_id"] == "12345"
    assert saved["correlation_id"] == correlation_id
    assert saved["diagnostics"][0]["correlation_id"] == correlation_id
    assert saved["diagnostics"][0]["job"] == "codex"
    assert saved["diagnostics"][0]["job_id"] == 987654321
    assert saved["diagnostics"][0]["step_id"] == "autonomous-engineering-cycle"
    assert len(saved["diagnostics"]) == 1
    detail = saved["diagnostics"][0]["detail"]
    assert "sandbox policy rejected" in detail
    assert "bearer-secret-value" not in detail
    assert "dXNlcjpwYXNzd29yZA==" not in detail
    assert "sk-proj-0123456789abcdefghijklmnopqrstuv" not in detail
    assert "eyJhbGciOiJIUzI1NiJ9" not in detail
    assert "signaturelongtoken" not in detail
    assert "ghp_0123456789abcdefghijklmnopqrstuvwxyz" not in detail
    assert "hunter2" not in detail
    assert "sk-test-value" not in detail
    assert "client-secret-value" not in detail
    assert saved["diagnostics"][0]["stage"] == "codex_decision"


def test_persist_run_diagnostic_rejects_non_numeric_run_identifiers(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(cycle, "_autonomous_state_dir", lambda: tmp_path)

    assert not cycle.persist_run_diagnostic(
        "../123", "1", task=1, attempt=1,
        stage="controller", category="RuntimeError", summary="invalid identity",
    )
    assert not (tmp_path / "run-diagnostics").exists()

def test_unsupported_task_blocked_retries_same_task_and_persists_real_explanation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, shared_state_tmp_path: Path,
):
    prompt = tmp_path / "prompt.md"
    prompt.write_text("Complete the selected task.", encoding="utf-8")
    state_root = shared_state_tmp_path / "autonomous-state"
    monkeypatch.setattr(cycle, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("RUNNER_TEMP", str(tmp_path))
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state_root))
    monkeypatch.setattr(cycle, "start_checkpoint_watcher", lambda *args: None)
    stopped = []
    monkeypatch.setattr(cycle, "stop_checkpoint_watcher", lambda *args: stopped.append(args))
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: None)
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)
    monkeypatch.setattr(cycle, "api", lambda *args, **kwargs: [])
    monkeypatch.setattr(cycle, "find_open_autonomous_pr", lambda *args: None)
    monkeypatch.setattr(cycle, "restore_checkpoint", lambda *args: False)
    monkeypatch.setattr(
        cycle, "checked",
        lambda command, **kwargs: (
            "base-sha" if command[:3] == ["git", "rev-parse", "HEAD"]
            else "codex/local-engineering-123-1-task-1" if command[1:3] == ["branch", "--show-current"]
            else ""
        ),
    )
    monkeypatch.setattr(
        cycle, "clear_checkpoint",
        lambda *args: (_ for _ in ()).throw(AssertionError("blocked task checkpoint must not be cleared")),
    )
    calls = []

    def fake_run(command, *, env=None, capture=False, timeout_seconds=None):
        report = Path(command[command.index("--report") + 1])
        calls.append(command)
        if len(calls) == 1:
            report.write_text(
                "Attempted action: tried to inspect the repository with a directory-listing command.\n"
                'Evidence: cmd.exe returned Invalid switch - \\ENGINEERING_LOG.md.\n'
                "Concrete blocker: the attempted command used an invalid path/switch form.\n"
                'Safe alternative: use git ls-files -- docs/ENGINEERING_LOG.md and type "docs\\ENGINEERING_LOG.md".\n'
                "Required to unblock: retry the same read-only discovery with valid cmd.exe syntax.\n"
                "TASK_BLOCKED\n",
                encoding="utf-8",
            )
        else:
            report.write_text(
                "Attempted action: inspected the checkpoint reader and ran the focused broker regression test.\n"
                "Evidence: the reader returned a checkpoint summary whose patch byte count did not match the persisted metadata.\n"
                "Concrete blocker: the selected checkpoint cannot be safely restored until the metadata and patch are reconciled.\n"
                "Safe alternative: preserve the patch and metadata, then rebuild the summary pointer from a verified snapshot.\n"
                "Required to unblock: run the checkpoint integrity repair and repeat the restore validation.\n"
                "TASK_BLOCKED\n",
                encoding="utf-8",
            )
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(cycle, "run", fake_run)
    args = type("Args", (), {
        "run_id": "123", "run_attempt": "1", "model": "test-model",
        "prompt": str(prompt), "mode": "continuous",
    })()

    with pytest.raises(RuntimeError, match="Codex reported task 1 as blocked"):
        cycle.run_cycle(args)

    assert len(calls) == 2
    assert len(stopped) == 2
    retry_prompt = tmp_path / "codex-retry-prompt-1-2.md"
    retry_text = retry_prompt.read_text(encoding="utf-8")
    assert "TASK_BLOCKED is not accepted without a substantive explanation" in retry_text
    assert "SAME task" in retry_text
    assert "Do not select or start another task" in retry_text
    assert "include the exact command and error" in retry_text
    assert "git ls-files -- docs/ENGINEERING_LOG.md" in retry_text
    assert 'type "docs\\ENGINEERING_LOG.md"' in retry_text
    assert "Invalid switch" in retry_text
    diagnostic_path = state_root / "run-diagnostics" / "123.json"
    saved = json.loads(diagnostic_path.read_text(encoding="utf-8"))
    entries = saved["diagnostics"]
    assert [entry["category"] for entry in entries] == ["invalid_blocked_report", "task_blocked"]
    assert "recoverable command syntax/usage error" in entries[0]["summary"]
    assert "Invalid switch" in entries[0]["detail"]
    assert "Concrete blocker" in entries[-1]["detail"]
    assert "Concrete blocker" in entries[-1]["summary"]
    assert prompt.read_text(encoding="utf-8") == "Complete the selected task."


def test_cycle_controller_rechecks_live_pause_after_repository_lock(monkeypatch):
    from contextlib import contextmanager

    events = []

    @contextmanager
    def fake_lock(run_id, run_attempt):
        events.append("lock_enter")
        try:
            yield
        finally:
            events.append("lock_exit")

    monkeypatch.setattr(cycle, "repository_execution_lock", fake_lock)
    def fake_api(token, repo, method, path, payload=None):
        assert token == "settings-token"
        if path == "":
            events.append("repo_check")
            return {"full_name": repo}
        events.append("live_pause_read")
        return {"value": "true"}

    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "run_cycle", lambda args, **kwargs: pytest.fail("A paused task must not start"))
    monkeypatch.setattr(cycle.sys, "argv", [
        "autonomous_engineering_cycle.py", "run",
        "--run-id", "123", "--run-attempt", "1",
        "--correlation-id", "a" * 32,
        "--model", "test-model", "--prompt", "prompt.md", "--mode", "continuous",
    ])
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")

    assert cycle.main() == 0
    assert events == ["lock_enter", "repo_check", "live_pause_read", "lock_exit"]



def test_cycle_repository_404_cannot_be_mistaken_for_missing_pause_variable(monkeypatch):
    calls = []

    def inaccessible(token, repo, method, path, payload=None):
        calls.append(path)
        if path == "":
            raise RuntimeError("GitHub API GET repository failed (404): not found")
        raise AssertionError("Variable lookup must not run without verified repository access")

    monkeypatch.setattr(cycle, "api", inaccessible)
    with pytest.raises(RuntimeError, match="Could not verify repository access"):
        cycle._live_pause_enabled("test-token", "owner/repository")
    assert calls == [""]

def test_github_repository_metadata_uses_the_canonical_url(monkeypatch):
    import io
    from scripts import autonomous_engineering_github as github

    def urlopen(request, *, timeout):
        assert request.full_url == "https://api.github.com/repos/owner/repository"
        return io.BytesIO(b'{"full_name":"owner/repository"}')

    monkeypatch.setattr(github.urllib.request, "urlopen", urlopen)
    assert github.api("token", "owner/repository", "GET", "") == {"full_name": "owner/repository"}


def test_cycle_live_pause_missing_variable_defaults_false(monkeypatch):
    def missing_variable(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        if path == "actions/variables?per_page=1":
            return {"total_count": 0, "variables": []}
        raise RuntimeError("GitHub API GET actions/variables/AUTONOMOUS_ENGINEERING_PAUSED failed (404): not found")

    monkeypatch.setattr(cycle, "api", missing_variable)

    assert cycle._live_pause_enabled("test-token", "owner/repository") is False


def test_cycle_variable_404_fails_closed_when_variables_read_permission_is_missing(monkeypatch):
    calls = []

    def inaccessible_inventory(token, repo, method, path, payload=None):
        calls.append(path)
        if path == "":
            return {"full_name": repo}
        if path == "actions/variables/AUTONOMOUS_ENGINEERING_PAUSED":
            raise RuntimeError("GitHub API GET actions/variables/AUTONOMOUS_ENGINEERING_PAUSED failed (404): not found")
        if path == "actions/variables?per_page=1":
            raise RuntimeError("GitHub API GET actions/variables failed (404): not found")
        raise AssertionError(path)

    monkeypatch.setattr(cycle, "api", inaccessible_inventory)
    with pytest.raises(RuntimeError, match="Could not verify repository Variables read permission"):
        cycle._live_pause_enabled("test-token", "owner/repository")
    assert calls == [
        "",
        "actions/variables/AUTONOMOUS_ENGINEERING_PAUSED",
        "actions/variables?per_page=1",
    ]


def test_cycle_live_pause_api_failure_fails_closed(monkeypatch):
    def denied(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        raise RuntimeError("GitHub API GET actions/variables/AUTONOMOUS_ENGINEERING_PAUSED failed (403): forbidden")

    monkeypatch.setattr(cycle, "api", denied)

    with pytest.raises(RuntimeError, match="Could not verify the live durable Pause setting"):
        cycle._live_pause_enabled("test-token", "owner/repository")


def test_cycle_controller_rechecks_live_mode_after_repository_lock(monkeypatch):
    from contextlib import contextmanager

    events = []

    @contextmanager
    def fake_lock(run_id, run_attempt):
        events.append("lock_enter")
        try:
            yield
        finally:
            events.append("lock_exit")

    def fake_api(token, repo, method, path):
        events.append(path)
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "scheduled"}
        raise AssertionError(path)

    monkeypatch.setattr(cycle, "repository_execution_lock", fake_lock)
    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "run_cycle", lambda args, **kwargs: pytest.fail("A scheduled-mode automatic task must not start"))
    monkeypatch.setattr(cycle.sys, "argv", [
        "autonomous_engineering_cycle.py", "run",
        "--run-id", "123", "--run-attempt", "1",
        "--correlation-id", "b" * 32,
        "--model", "test-model", "--prompt", "prompt.md", "--mode", "continuous",
    ])
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "schedule")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RECOVERY_ATTEMPT", "0")

    assert cycle.main() == 0
    assert events == [
        "lock_enter",
        "",
        "actions/variables/AUTONOMOUS_ENGINEERING_PAUSED",
        "",
        "actions/variables/AUTONOMOUS_ENGINEERING_MODE",
        "lock_exit",
    ]


def test_cycle_live_mode_missing_variable_defaults_continuous(monkeypatch):
    def missing_variable(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        if path == "actions/variables?per_page=1":
            return {"total_count": 0, "variables": []}
        raise RuntimeError("GitHub API GET actions/variables/AUTONOMOUS_ENGINEERING_MODE failed (404): not found")

    monkeypatch.setattr(cycle, "api", missing_variable)

    assert cycle._live_execution_mode("test-token", "owner/repository") == "continuous"


def test_cycle_live_mode_api_failure_fails_closed(monkeypatch):
    def denied(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        raise RuntimeError("GitHub API GET actions/variables/AUTONOMOUS_ENGINEERING_MODE failed (403): forbidden")

    monkeypatch.setattr(cycle, "api", denied)

    with pytest.raises(RuntimeError, match="Could not verify the live execution mode"):
        cycle._live_execution_mode("test-token", "owner/repository")


def test_cycle_controller_allows_explicit_one_shot_resume_in_scheduled_mode(monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def fake_lock(run_id, run_attempt):
        yield

    def fake_api(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "scheduled"}
        raise AssertionError(path)

    monkeypatch.setattr(cycle, "repository_execution_lock", fake_lock)
    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "run_cycle", lambda args, **kwargs: 23)
    monkeypatch.setattr(cycle.sys, "argv", [
        "autonomous_engineering_cycle.py", "run",
        "--run-id", "123", "--run-attempt", "1",
        "--correlation-id", "c" * 32,
        "--model", "test-model", "--prompt", "prompt.md", "--mode", "continuous",
    ])
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RECOVERY_ATTEMPT", "0")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RESUME_ONCE", "true")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_MANUAL_TASK", "")

    assert cycle.main() == 23


def test_cycle_controller_blocks_unmarked_empty_dispatch_in_scheduled_mode(monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def fake_lock(run_id, run_attempt):
        yield

    def fake_api(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "scheduled"}
        raise AssertionError(path)

    monkeypatch.setattr(cycle, "repository_execution_lock", fake_lock)
    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "run_cycle", lambda args, **kwargs: pytest.fail("An unmarked empty dispatch must not start"))
    monkeypatch.setattr(cycle.sys, "argv", [
        "autonomous_engineering_cycle.py", "run",
        "--run-id", "123", "--run-attempt", "1",
        "--correlation-id", "d" * 32,
        "--model", "test-model", "--prompt", "prompt.md", "--mode", "continuous",
    ])
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RECOVERY_ATTEMPT", "0")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RESUME_ONCE", "false")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_MANUAL_TASK", "")

    assert cycle.main() == 0


def test_cycle_controller_allows_manual_task_in_scheduled_mode(monkeypatch):
    from contextlib import contextmanager

    @contextmanager
    def fake_lock(run_id, run_attempt):
        yield

    def fake_api(token, repo, method, path):
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "scheduled"}
        raise AssertionError(path)

    monkeypatch.setattr(cycle, "repository_execution_lock", fake_lock)
    monkeypatch.setattr(cycle, "api", fake_api)
    monkeypatch.setattr(cycle, "run_cycle", lambda args, **kwargs: 29)
    monkeypatch.setattr(cycle.sys, "argv", [
        "autonomous_engineering_cycle.py", "run",
        "--run-id", "123", "--run-attempt", "1",
        "--correlation-id", "e" * 32,
        "--model", "test-model", "--prompt", "prompt.md", "--mode", "continuous",
    ])
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RECOVERY_ATTEMPT", "0")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_RESUME_ONCE", "false")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_MANUAL_TASK", "Fix a specific bug")

    assert cycle.main() == 29



def test_run_cycle_fails_closed_without_read_only_variables_credential(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "workflow-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", raising=False)

    with pytest.raises(RuntimeError, match="read-only AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN"):
        cycle.run_cycle(None)
    assert "AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN" not in os.environ

def test_next_cycle_dispatch_is_suppressed_by_live_scheduled_mode(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    calls = []
    def fake_api(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "scheduled"}
        return {}

    monkeypatch.setattr(cycle, "api", fake_api)
    args = type("Args", (), {"mode": "continuous", "correlation_id": "a" * 32})()

    assert cycle._dispatch_next_cycle_if_enabled("token", "owner/repository", args) is False
    assert calls == [
        ("GET", "", None),
        ("GET", "actions/variables/AUTONOMOUS_ENGINEERING_MODE", None),
    ]


def test_next_cycle_dispatch_is_suppressed_by_live_pause(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    calls = []

    def fake_api(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "continuous"}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "true"}
        return {}

    monkeypatch.setattr(cycle, "api", fake_api)
    args = type("Args", (), {"mode": "continuous", "correlation_id": "b" * 32})()

    assert cycle._dispatch_next_cycle_if_enabled("token", "owner/repository", args) is False
    assert calls == [
        ("GET", "", None),
        ("GET", "actions/variables/AUTONOMOUS_ENGINEERING_MODE", None),
        ("GET", "", None),
        ("GET", "actions/variables/AUTONOMOUS_ENGINEERING_PAUSED", None),
    ]


def test_next_cycle_dispatch_occurs_only_when_live_mode_is_continuous_and_unpaused(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    calls = []

    def fake_api(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "continuous"}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if method == "POST" and path.endswith("/dispatches"):
            return {"accepted": True}
        raise AssertionError((method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)
    args = type("Args", (), {"mode": "continuous", "correlation_id": "c" * 32})()

    assert cycle._dispatch_next_cycle_if_enabled("token", "owner/repository", args) is True
    assert calls[-1][0] == "POST"
    assert calls[-1][2]["inputs"]["manual_task"] == ""
    assert "resume_once" not in calls[-1][2]["inputs"]



def test_next_cycle_dispatch_uses_live_mode_instead_of_stale_workflow_snapshot(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    calls = []

    def fake_api(token, repo, method, path, payload=None):
        calls.append((token, method, path, payload))
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": "continuous"}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "false"}
        if method == "POST" and path.endswith("/dispatches"):
            return {"accepted": True}
        raise AssertionError((token, method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)
    args = type("Args", (), {"mode": "scheduled", "correlation_id": "e" * 32})()

    assert cycle._dispatch_next_cycle_if_enabled(
        "workflow-token", "owner/repository", args, settings_token="settings-token"
    ) is True
    assert all(call[0] == "settings-token" for call in calls if call[2] == "" or "actions/variables/" in call[2])
    assert all(call[1] == "GET" for call in calls if call[0] == "settings-token")
    assert calls[-1][0] == "workflow-token"
    assert calls[-1][1] == "POST"

def test_next_cycle_dispatch_fails_closed_when_live_settings_cannot_be_read(monkeypatch):
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    calls = []

    def denied(token, repo, method, path, payload=None):
        calls.append((method, path, payload))
        raise RuntimeError("HTTP 403")

    monkeypatch.setattr(cycle, "api", denied)
    args = type("Args", (), {"mode": "continuous", "correlation_id": "d" * 32})()

    assert cycle._dispatch_next_cycle_if_enabled("token", "owner/repository", args) is False
    assert len(calls) == 1


@pytest.mark.parametrize(
    ("live_mode", "paused", "expected_dispatch"),
    [
        ("scheduled", False, False),
        ("continuous", True, False),
        ("continuous", False, True),
    ],
)
def test_recovered_owner_merged_pr_chains_only_when_live_mode_allows(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    shared_state_tmp_path: Path,
    live_mode: str,
    paused: bool,
    expected_dispatch: bool,
):
    records = []
    dispatches = []
    pending = {
        "number": 77,
        "task": 1,
        "head_sha": "a" * 40,
        "base_sha": "b" * 40,
    }
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN", "settings-token")
    monkeypatch.setenv("GH_REPO", "owner/repository")
    monkeypatch.setenv(
        "AUTONOMOUS_ENGINEERING_PROGRESS_DIR",
        str(shared_state_tmp_path / "recovered-merged-pr-live-gate"),
    )
    monkeypatch.setattr(cycle, "recover_pending_state_cleanup_unlocked", lambda _state_dir: None)
    monkeypatch.setattr(
        cycle,
        "reconcile_pending_pr_state_unlocked",
        lambda _state_dir, _repo, _open, _fetch, **_kwargs: pending,
    )
    monkeypatch.setattr(
        cycle,
        "complete_merged_pr",
        lambda _token, _repo, saved: {
            "number": saved["number"],
            "merge_sha": "c" * 40,
        },
    )
    monkeypatch.setattr(cycle, "record", lambda *args, **kwargs: records.append((args, kwargs)))
    monkeypatch.setattr(cycle, "snapshot", lambda *args: None)

    def fake_api(token, repo, method, path, payload=None):
        if path == "pulls?state=open&per_page=100":
            return []
        if path == "pulls/77":
            return {"number": 77, "state": "closed", "merged": True}
        if path == "":
            return {"full_name": repo}
        if path.endswith("AUTONOMOUS_ENGINEERING_MODE"):
            return {"value": live_mode}
        if path.endswith("AUTONOMOUS_ENGINEERING_PAUSED"):
            return {"value": "true" if paused else "false"}
        if method == "POST" and path.endswith("/dispatches"):
            dispatches.append(payload)
            return {"accepted": True}
        raise AssertionError((method, path, payload))

    monkeypatch.setattr(cycle, "api", fake_api)
    args = type("Args", (), {
        "run_id": "301",
        "run_attempt": "1",
        "mode": "continuous",
        "correlation_id": "d" * 32,
    })()

    assert cycle.run_cycle(args) == 0
    assert len(records) == 1
    assert len(dispatches) == int(expected_dispatch)
    if expected_dispatch:
        assert dispatches[0]["ref"] == "main"
        assert dispatches[0]["inputs"] == {
            "manual_task": "",
            "correlation_id": "d" * 32,
        }



def test_publish_rejects_same_run_reclaim_before_remote_mutation(monkeypatch, tmp_path):
    from scripts.autonomous_engineering_pending_task_state import claim_pending_task_owner_unlocked

    run_id = "123"
    task = "Preserve ownership during publication"
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    with cycle.durable_state_lock(tmp_path):
        claim_pending_task_owner_unlocked(tmp_path, task, run_id, 1, source="manual_dispatch")
        admission = cycle.pending_task_claim_fingerprint_unlocked(tmp_path, run_id, 1)
        claim_pending_task_owner_unlocked(tmp_path, task, "456", 1, source="recovery")
        claim_pending_task_owner_unlocked(tmp_path, task, run_id, 1, source="recovery")

    monkeypatch.setattr(cycle, "_autonomous_state_dir", lambda: tmp_path)
    monkeypatch.setattr(cycle, "checked", lambda *_a, **_k: pytest.fail("must not push"))
    monkeypatch.setattr(cycle, "api", lambda *_a, **_k: pytest.fail("must not call GitHub"))

    with pytest.raises(RuntimeError, match="ownership changed before publication"):
        cycle.publish_pull_request(
            "token", "owner/repository", "codex/local-engineering-123-1-task-1",
            1, run_id, "c" * 40, "b" * 40, run_attempt=1, claim_fingerprint=admission,
        )
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == task
    assert not (tmp_path / "pending-autonomous-pr.json").exists()

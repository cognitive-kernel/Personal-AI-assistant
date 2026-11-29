from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from scripts import autonomous_engineering_checkpoint as checkpoint
from scripts import autonomous_engineering_cycle_checkpoints
from scripts.autonomous_engineering_checkpoint_contract import metadata_confirms_watcher_ready
from scripts.autonomous_engineering_checkpoint_process import process_start_time


def _seed_clear_queue_owner(tmp_path: Path, *, claimed_at: float, lease_expires_at: float) -> str:
    import time
    from app.autonomous_engineering_task_owner import task_digest

    task = "previous task"
    now = time.time()
    owner = {
        "schema_version": 2,
        "task_sha256": task_digest(task),
        "submitted_run_id": "old-run",
        "submitted_attempt": 1,
        "owner_run_id": "old-run",
        "owner_attempt": 1,
        "created_at": claimed_at,
        "claimed_at": claimed_at,
        "claim_count": 1,
        "lease_epoch": 1,
        "lease_expires_at": lease_expires_at,
        "source": "manual_dispatch",
    }
    raw = json.dumps(owner, ensure_ascii=False, sort_keys=True)
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    (tmp_path / "pending-manual-task-owner.json").write_text(raw + "\n", encoding="utf-8")
    return task


def test_clear_queue_retires_prior_checkpoints_and_preserves_history(monkeypatch, tmp_path):
    import time
    from scripts.autonomous_engineering_clear_queue import clear_queue

    now = time.time()
    _seed_clear_queue_owner(tmp_path, claimed_at=now - 30000, lease_expires_at=now - 8400)
    saved = {
        "pending-manual-task.txt": "previous task",
        "pending-manual-task-owner.json": (tmp_path / "pending-manual-task-owner.json").read_text(encoding="utf-8"),
        "worktree-checkpoint-old-1.patch": "",
        "worktree-plan-old-1.json": "{}",
        "worktree-checkpoint.json": "{}",
        "worktree-checkpoint.patch": "",
        "pending-autonomous-pr.json": "{}",
        "pending-state-cleanup.json": "{}",
    }
    for name, contents in saved.items():
        if name not in {"pending-manual-task.txt", "pending-manual-task-owner.json"}:
            (tmp_path / name).write_text(contents, encoding="utf-8")
    (tmp_path / "history.jsonl").write_text("history\n", encoding="utf-8")
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)

    assert clear_queue(tmp_path) == len(saved)
    archive, = tmp_path.glob("retired-engineering-queue-*")
    assert {file.name: file.read_text(encoding="utf-8") for file in archive.iterdir()} == saved
    assert all(not (tmp_path / name).exists() for name in saved)
    assert (tmp_path / "history.jsonl").read_text(encoding="utf-8") == "history\n"
    assert checkpoint._latest_checkpoint() is None


def test_clear_queue_refuses_live_task_lease_without_mutating_any_state(tmp_path):
    import time
    from scripts.autonomous_engineering_clear_queue import clear_queue

    now = time.time()
    _seed_clear_queue_owner(tmp_path, claimed_at=now - 10, lease_expires_at=now + 300)
    marker = tmp_path / "pending-autonomous-pr.json"
    marker.write_text('{"number":42}', encoding="utf-8")
    before = {
        name: (tmp_path / name).read_bytes()
        for name in ("pending-manual-task.txt", "pending-manual-task-owner.json", "pending-autonomous-pr.json")
    }

    with pytest.raises(RuntimeError, match="live fencing lease"):
        clear_queue(tmp_path)

    assert {
        name: (tmp_path / name).read_bytes()
        for name in before
    } == before
    assert not list(tmp_path.glob("retired-engineering-queue-*"))


def test_authorized_clear_queue_advances_epoch_before_retiring_live_task_lease(tmp_path):
    import json
    import time
    from scripts.autonomous_engineering_clear_queue import _clear_queue_under_operator_lock

    now = time.time()
    _seed_clear_queue_owner(tmp_path, claimed_at=now - 10, lease_expires_at=now + 300)

    assert _clear_queue_under_operator_lock(tmp_path, allow_active_lease_revocation=True) == 2
    archive, = tmp_path.glob("retired-engineering-queue-*")
    revoked = json.loads((archive / "pending-manual-task-owner.json").read_text(encoding="utf-8"))
    assert revoked["schema_version"] == 2
    assert revoked["lease_epoch"] == revoked["claim_count"] == 2
    assert revoked["lease_expires_at"] <= time.time()
    assert (archive / "pending-manual-task.txt").read_text(encoding="utf-8") == "previous task"
    assert not (tmp_path / "pending-manual-task.txt").exists()
    assert not (tmp_path / "pending-manual-task-owner.json").exists()


@pytest.mark.skipif(os.name == "nt", reason="Creating symlinks may require elevated Windows privileges.")
def test_clear_queue_rejects_symlinked_task_owner_before_read(tmp_path):
    from scripts.autonomous_engineering_clear_queue import clear_queue

    outside = tmp_path.parent / (tmp_path.name + "-outside-task.txt")
    outside.write_text("do not follow a symlink", encoding="utf-8")
    (tmp_path / "pending-manual-task.txt").symlink_to(outside)

    with pytest.raises(RuntimeError, match="unsafe file entry"):
        clear_queue(tmp_path)

    assert outside.read_text(encoding="utf-8") == "do not follow a symlink"
    assert (tmp_path / "pending-manual-task.txt").is_symlink()
    assert not list(tmp_path.glob("retired-engineering-queue-*"))

def test_checkpoint_git_uses_bounded_process_tree_runner(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    calls: list[tuple[list[str], dict[str, object]]] = []

    def fake_run(command, **kwargs):
        calls.append((list(command), kwargs))
        return checkpoint.subprocess.CompletedProcess(command, 0, "ok", "")

    monkeypatch.setattr(checkpoint, "ROOT", tmp_path)
    monkeypatch.setattr(checkpoint, "run_command", fake_run)

    result = checkpoint.git("status", "--short", check=False, env={"GIT_OPTIONAL_LOCKS": "0"})

    assert result.returncode == 0
    assert calls == [(
        ["git", "status", "--short"],
        {
            "cwd": tmp_path,
            "env": {"GIT_OPTIONAL_LOCKS": "0"},
            "capture": True,
            "timeout_seconds": checkpoint.GIT_COMMAND_TIMEOUT_SECONDS,
        },
    )]


def _state(tmp_path: Path) -> tuple[dict[str, object], dict[str, Path]]:
    paths = {
        "directory": tmp_path,
        "patch": tmp_path / "checkpoint.patch",
        "metadata": tmp_path / "checkpoint.json",
        "plan": tmp_path / "plan.json",
        "stop": tmp_path / "checkpoint.stop",
    }
    paths["patch"].write_bytes(b"preserve this patch")
    metadata = {
        "schema_version": 4,
        "run_id": "run-9",
        "task": 2,
        "base_sha": "a" * 40,
        "watcher_pid": 4321,
        "watcher_started_at": 1234.5,
        "watcher_ready": True,
        "updated_at": 1.0,
        "patch_bytes": len(b"preserve this patch"),
    }
    paths["metadata"].write_text(json.dumps(metadata), encoding="utf-8")
    return metadata, paths


def test_restore_preserves_checkpoint_when_watcher_ownership_cannot_be_verified(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    metadata, paths = _state(tmp_path)
    monkeypatch.setattr(checkpoint, "_latest_checkpoint", lambda: (metadata, paths))

    def refuse_stop(_metadata):
        raise RuntimeError("access denied; watcher may still be writing")

    monkeypatch.setattr(checkpoint, "stop_existing_watcher", refuse_stop)

    with pytest.raises(RuntimeError, match="access denied"):
        checkpoint.restore("a" * 40)

    assert paths["patch"].read_bytes() == b"preserve this patch"
    assert paths["metadata"].is_file()
    assert not paths["stop"].exists()


def test_restore_plan_only_checkpoint_preserves_unfinished_queue(monkeypatch, tmp_path):
    metadata, paths = _state(tmp_path)
    metadata["patch_bytes"] = 0
    paths["patch"].write_bytes(b"")
    payload = b'{"schema_version":1,"plan":[{"id":"audit","status":"completed"}]}'
    paths["plan"].write_bytes(payload)
    monkeypatch.setattr(checkpoint, "ROOT", tmp_path)
    monkeypatch.setattr(checkpoint, "_latest_checkpoint", lambda: (metadata, paths))
    monkeypatch.setattr(checkpoint, "read_metadata", lambda *args, **kwargs: metadata)
    monkeypatch.setattr(checkpoint, "stop_existing_watcher", lambda value: None)
    monkeypatch.setattr(checkpoint, "git", lambda *args: type("GitResult", (), {"stdout": "a" * 40})())
    assert checkpoint.restore("a" * 40) is True
    assert (tmp_path / ".agent-progress.json").read_bytes() == payload


def test_clear_preserves_all_checkpoint_files_when_watcher_stop_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    metadata, paths = _state(tmp_path)
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)
    monkeypatch.setattr(checkpoint, "read_metadata", lambda run_id, task, **kwargs: metadata)

    def refuse_stop(_metadata):
        raise RuntimeError("watcher ownership is ambiguous")

    monkeypatch.setattr(checkpoint, "stop_existing_watcher", refuse_stop)

    with pytest.raises(RuntimeError, match="ownership is ambiguous"):
        checkpoint.clear("run-9", 2)

    assert paths["patch"].read_bytes() == b"preserve this patch"
    assert paths["metadata"].is_file()
    assert not paths["stop"].exists()


def test_watcher_start_does_not_replace_state_when_previous_owner_is_ambiguous(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    metadata, paths = _state(tmp_path)
    ready = tmp_path / "checkpoint.ready"
    error = tmp_path / "checkpoint.error"
    ready.write_text("old readiness", encoding="utf-8")
    error.write_text("old error", encoding="utf-8")
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)
    monkeypatch.setattr(checkpoint, "watcher_marker_paths", lambda run_id, task, **kwargs: (ready, error))
    monkeypatch.setattr(checkpoint, "read_metadata", lambda run_id, task, **kwargs: metadata)

    def refuse_stop(_metadata):
        raise RuntimeError("previous watcher is not verifiably stopped")

    monkeypatch.setattr(checkpoint, "stop_existing_watcher", refuse_stop)

    with pytest.raises(RuntimeError, match="not verifiably stopped"):
        checkpoint.watch("a" * 40, "run-9", 2, 5)

    assert paths["patch"].read_bytes() == b"preserve this patch"
    assert ready.read_text(encoding="utf-8") == "old readiness"
    assert error.read_text(encoding="utf-8") == "old error"


def test_checkpoint_watcher_real_process_stops_before_restore(
    monkeypatch: pytest.MonkeyPatch, checkpoint_workspace,
):
    import json
    import os
    import subprocess
    import sys
    import sysconfig
    import time

    root = Path(__file__).resolve().parents[1]
    repository, state, launcher, base_sha = checkpoint_workspace
    tracked = repository / "app" / "tracked.py"
    run_id = f"real-stop-{os.getpid()}"
    # Reproduce the clean Runner environment: the base interpreter must not
    # depend on an ambient PYTHONPATH entry to import the checked-out app package.
    monkeypatch.delenv("PYTHONPATH", raising=False)

    watcher = autonomous_engineering_cycle_checkpoints.start_checkpoint_watcher(
        base_sha,
        run_id,
        1,
        os_module=os,
        subprocess_module=subprocess,
        sys_module=sys,
        sysconfig_module=sysconfig,
        time_module=time,
        root=root,
        checkpoint_script=launcher,
        execution_state_directory_fn=lambda: state,
        process_start_time_fn=process_start_time,
        metadata_confirms_watcher_ready_fn=metadata_confirms_watcher_ready,
        programdata=None,
    )
    assert watcher is not None
    metadata_path = state / f"worktree-checkpoint-{run_id}-1.json"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        assert metadata["watcher_ready"] is True
        checkpoint.stop_owned_watcher(metadata, script_path=launcher)
        watcher.wait(timeout=10)
        assert watcher.poll() is not None
        assert metadata_path.is_file()
        assert checkpoint.paths(run_id, 1)["patch"].is_file()
        tracked.write_bytes(b"value = 1\n")
        assert checkpoint.restore(base_sha) is True
        assert tracked.read_bytes().splitlines() == [b"value = 2"]
    finally:
        if watcher.poll() is None:
            try:
                metadata = checkpoint.read_metadata(run_id, 1)
                checkpoint.stop_owned_watcher(metadata, script_path=launcher)
            except Exception:
                watcher.kill()
                watcher.wait(timeout=5)



def test_checkpoint_watcher_recovers_after_abrupt_process_kill_and_restores_same_patch(
    monkeypatch: pytest.MonkeyPatch, checkpoint_workspace,
):
    import os
    import subprocess
    import sys
    import sysconfig
    import time

    root = Path(__file__).resolve().parents[1]
    repository, state, launcher, base_sha = checkpoint_workspace
    tracked = repository / "app" / "tracked.py"
    extra = repository / "app" / "second.py"
    # Extend the disposable base with a second tracked file, then create the
    # initial uncommitted work that the first watcher must persist.
    tracked.write_bytes(b"value = 1\n")
    extra.write_bytes(b"second = 0\n")
    subprocess.run(["git", "add", "."], cwd=repository, check=True, capture_output=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
         "-c", "commit.gpgSign=false", "commit", "--quiet", "-m", "second baseline"],
        cwd=repository, check=True, capture_output=True,
    )
    base_sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repository, text=True,
    ).strip()
    tracked.write_bytes(b"value = 2\n")

    monkeypatch.delenv("PYTHONPATH", raising=False)
    run_id = f"watcher-crash-restart-{os.getpid()}"
    first = autonomous_engineering_cycle_checkpoints.start_checkpoint_watcher(
        base_sha, run_id, 1,
        os_module=os, subprocess_module=subprocess, sys_module=sys,
        sysconfig_module=sysconfig, time_module=time, root=root,
        checkpoint_script=launcher,
        execution_state_directory_fn=lambda: state,
        process_start_time_fn=process_start_time,
        metadata_confirms_watcher_ready_fn=metadata_confirms_watcher_ready,
        programdata=None,
    )
    assert first is not None
    metadata_path = state / f"worktree-checkpoint-{run_id}-1.json"
    patch_path = state / f"worktree-checkpoint-{run_id}-1.patch"
    try:
        first_metadata = checkpoint.read_metadata(run_id, 1)
        assert first_metadata["watcher_ready"] is True
        assert first_metadata["watcher_pid"] == first.pid
        assert b"value = 2" in patch_path.read_bytes()

        # Kill the watcher without its stop protocol. The OS must release its
        # checkpoint-store lock while leaving patch and metadata intact.
        first.kill()
        first.wait(timeout=10)
        assert first.poll() is not None
        saved_patch = patch_path.read_bytes()
        saved_metadata = metadata_path.read_bytes()
        assert b"value = 2" in saved_patch

        second = autonomous_engineering_cycle_checkpoints.start_checkpoint_watcher(
            base_sha, run_id, 1,
            os_module=os, subprocess_module=subprocess, sys_module=sys,
            sysconfig_module=sysconfig, time_module=time, root=root,
            checkpoint_script=launcher,
            execution_state_directory_fn=lambda: state,
            process_start_time_fn=process_start_time,
            metadata_confirms_watcher_ready_fn=metadata_confirms_watcher_ready,
            programdata=None,
        )
        assert second is not None
        second_metadata = checkpoint.read_metadata(run_id, 1)
        assert second_metadata["watcher_ready"] is True
        assert second_metadata["watcher_pid"] == second.pid
        assert second.pid != first.pid

        extra.write_bytes(b"second = 1\n")
        deadline = time.monotonic() + 35
        while time.monotonic() < deadline:
            current_metadata = checkpoint.read_metadata(run_id, 1)
            patch = patch_path.read_bytes()
            if (
                current_metadata["watcher_pid"] == second.pid
                and b"second = 1" in patch
            ):
                break
            time.sleep(0.25)
        else:
            pytest.fail("Restarted watcher did not persist the same task's post-restart work.")

        final_metadata = checkpoint.read_metadata(run_id, 1)
        final_patch = patch_path.read_bytes()
        assert final_metadata["run_id"] == run_id
        assert final_metadata["task"] == 1
        assert final_metadata["watcher_pid"] == second.pid
        assert b"value = 2" in final_patch
        assert b"second = 1" in final_patch

        checkpoint.stop_owned_watcher(final_metadata, script_path=launcher)
        second.wait(timeout=10)
        assert second.poll() is not None

        # Simulate a lost worktree after process restart, then prove the
        # durable checkpoint restores both pre- and post-restart task changes.
        subprocess.run(
            ["git", "reset", "--hard", base_sha],
            cwd=repository, check=True, capture_output=True,
        )
        assert tracked.read_text(encoding="utf-8").splitlines() == ["value = 1"]
        assert extra.read_text(encoding="utf-8").splitlines() == ["second = 0"]
        assert checkpoint.restore(base_sha) is True
        assert tracked.read_text(encoding="utf-8").splitlines() == ["value = 2"]
        assert extra.read_text(encoding="utf-8").splitlines() == ["second = 1"]
    finally:
        if first.poll() is None:
            first.kill()
            first.wait(timeout=10)
        if "second" in locals() and second is not None and second.poll() is None:
            try:
                metadata = checkpoint.read_metadata(run_id, 1)
                checkpoint.stop_owned_watcher(metadata, script_path=launcher)
            except Exception:
                second.kill()
                second.wait(timeout=10)


def test_malformed_metadata_blocks_watcher_start_without_overwriting_files(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    _, paths = _state(tmp_path)
    paths["metadata"].write_text("{not-json", encoding="utf-8")
    ready = tmp_path / "checkpoint.ready"
    error = tmp_path / "checkpoint.error"
    ready.write_text("existing-ready", encoding="utf-8")
    error.write_text("existing-error", encoding="utf-8")
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)
    monkeypatch.setattr(checkpoint, "watcher_marker_paths", lambda run_id, task, **kwargs: (ready, error))

    with pytest.raises(RuntimeError, match="metadata is malformed"):
        checkpoint.watch("a" * 40, "run-9", 2, 5)

    assert paths["patch"].read_bytes() == b"preserve this patch"
    assert ready.read_text(encoding="utf-8") == "existing-ready"
    assert error.read_text(encoding="utf-8") == "existing-error"


def test_read_metadata_distinguishes_absent_from_corrupt_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    _, paths = _state(tmp_path)
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)

    assert checkpoint.read_metadata("run-9", 2)["run_id"] == "run-9"
    paths["metadata"].write_text("[]", encoding="utf-8")
    with pytest.raises(RuntimeError, match="invalid shape"):
        checkpoint.read_metadata("run-9", 2)


def test_unreadable_metadata_blocks_mutation(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    _, paths = _state(tmp_path)
    original_read_text = Path.read_text

    def denied(path: Path, *args, **kwargs):
        if path == paths["metadata"]:
            raise PermissionError("simulated access denied")
        return original_read_text(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", denied)
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)

    with pytest.raises(RuntimeError, match="metadata cannot be read"):
        checkpoint.read_metadata("run-9", 2)


def test_checkpoint_store_lock_is_exclusive_across_processes_and_recovers_after_crash(
    tmp_path: Path,
):
    import os
    import subprocess
    import sys
    import time

    root = Path(__file__).resolve().parents[1]
    code = (
        "import os, time; from pathlib import Path; "
        "from scripts.autonomous_engineering_checkpoint_lock import checkpoint_store_lock; "
        f"with_lock=checkpoint_store_lock(Path({str(tmp_path)!r})); "
        "with_lock.__enter__(); time.sleep(1.0); with_lock.__exit__(None,None,None)"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", code],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                with checkpoint.checkpoint_store_lock(tmp_path, timeout_seconds=0):
                    pass
            except TimeoutError:
                break
            time.sleep(0.02)
        else:
            pytest.fail("A second process acquired checkpoint ownership while the watcher held it.")
    finally:
        child.wait(timeout=10)

    with checkpoint.checkpoint_store_lock(tmp_path, timeout_seconds=1):
        pass


def test_checkpoint_watcher_rejects_duplicate_owner_before_mutating_state(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    import subprocess
    import sys
    import time

    root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    state = checkpoint.paths("duplicate-run", 1)
    state["patch"].write_bytes(b"existing checkpoint")
    state["metadata"].write_text(
        '{"run_id":"duplicate-run","task":1,"base_sha":"' + "a" * 40 + '"}',
        encoding="utf-8",
    )
    code = (
        "import time; from pathlib import Path; "
        "from scripts.autonomous_engineering_checkpoint_lock import checkpoint_store_lock; "
        f"lock=checkpoint_store_lock(Path({str(tmp_path)!r})); "
        "lock.__enter__(); time.sleep(2.0); lock.__exit__(None,None,None)"
    )
    child = subprocess.Popen(
        [sys.executable, "-c", code],
        cwd=root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                with checkpoint.checkpoint_store_lock(tmp_path, timeout_seconds=0):
                    pass
            except TimeoutError:
                break
            time.sleep(0.02)
        else:
            pytest.fail("Test owner did not acquire checkpoint lock.")

        with pytest.raises(TimeoutError):
            checkpoint.watch("a" * 40, "duplicate-run", 1, 5)
        assert state["patch"].read_bytes() == b"existing checkpoint"
    finally:
        child.wait(timeout=10)


@pytest.mark.parametrize(("schema", "include_patch_bytes"), [(2, False), (3, True), (4, True)])
def test_latest_checkpoint_reads_supported_v2_v3_v4_records(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    schema: int,
    include_patch_bytes: bool,
):
    import json

    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    state = checkpoint.paths(f"schema-{schema}", 1)
    state["patch"].write_bytes(b"legacy-compatible patch")
    metadata = {
        "schema_version": schema,
        "run_id": f"schema-{schema}",
        "task": 1,
        "base_sha": "a" * 40,
        "updated_at": float(schema),
        "watcher_pid": None,
        "watcher_ready": False,
    }
    if include_patch_bytes:
        metadata["patch_bytes"] = len(b"legacy-compatible patch")
    state["metadata"].write_text(json.dumps(metadata), encoding="utf-8")

    latest = checkpoint._latest_checkpoint()

    assert latest is not None
    assert latest[0]["schema_version"] == schema
    assert latest[1]["patch"].read_bytes() == b"legacy-compatible patch"


def test_corrupt_newer_checkpoint_blocks_fallback_to_older_valid_snapshot(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    import json

    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    older = checkpoint.paths("older", 1)
    older["patch"].write_bytes(b"older patch")
    older_metadata = {
        "schema_version": 3,
        "run_id": "older",
        "task": 1,
        "base_sha": "a" * 40,
        "updated_at": 1.0,
        "patch_bytes": len(b"older patch"),
    }
    older["metadata"].write_text(json.dumps(older_metadata), encoding="utf-8")

    newer = checkpoint.paths("newer", 1)
    newer["patch"].write_bytes(b"newer patch")
    newer["metadata"].write_text("{broken", encoding="utf-8")

    with pytest.raises(RuntimeError, match="unreadable; refusing stale-checkpoint fallback"):
        checkpoint._latest_checkpoint()


def test_checkpoint_store_lock_is_released_after_abrupt_owner_exit(tmp_path: Path):
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    code = (
        "import os; from pathlib import Path; "
        "from scripts.autonomous_engineering_checkpoint_lock import checkpoint_store_lock; "
        f"lock=checkpoint_store_lock(Path({str(tmp_path)!r})); "
        "lock.__enter__(); os._exit(31)"
    )
    child = subprocess.run(
        [sys.executable, "-c", code],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=10,
    )
    assert child.returncode == 31

    with checkpoint.checkpoint_store_lock(tmp_path, timeout_seconds=2):
        pass


def test_read_metadata_rejects_unsupported_schema_before_mutation(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    _, paths = _state(tmp_path)
    monkeypatch.setattr(checkpoint, "paths", lambda run_id, task: paths)
    value = json.loads(paths["metadata"].read_text(encoding="utf-8"))
    value["schema_version"] = 99
    paths["metadata"].write_text(json.dumps(value), encoding="utf-8")

    with pytest.raises(RuntimeError, match="supported v2-v4 ownership contract"):
        checkpoint.read_metadata("run-9", 2)

    assert paths["patch"].read_bytes() == b"preserve this patch"


def test_snapshot_uses_temporary_git_objects_when_checkout_is_read_only(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    import subprocess

    repository = tmp_path / "repository"
    repository.mkdir()
    state_directory = tmp_path / "checkpoint-state"
    state_directory.mkdir()
    subprocess.run(["git", "init", str(repository)], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repository), "config", "user.name", "Checkpoint Test"],
        check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "config", "user.email", "checkpoint@example.invalid"],
        check=True, capture_output=True,
    )
    for folder in ("app", "tests", "docs", "scripts"):
        (repository / folder).mkdir()
    (repository / "app" / "tracked.py").write_text("BASE = True\\n", encoding="utf-8")
    subprocess.run(
        ["git", "-C", str(repository), "add", "."], check=True, capture_output=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "commit", "-m", "base"],
        check=True, capture_output=True,
    )
    base_sha = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "HEAD"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    (repository / "app" / "new.py").write_text("NEW = True\\n", encoding="utf-8")
    source_objects = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "--git-path", "objects"],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    source_objects_path = Path(source_objects)
    if not source_objects_path.is_absolute():
        source_objects_path = repository / source_objects_path
    source_objects_path = source_objects_path.resolve()
    before_objects = subprocess.run(
        ["git", "-C", str(repository), "count-objects", "-v"],
        check=True, capture_output=True, text=True,
    ).stdout

    monkeypatch.setattr(checkpoint, "ROOT", repository)
    observed_environments = []
    original_git = checkpoint.git

    def recording_git(*args, env=None, **kwargs):
        if args and args[0] in {"read-tree", "add", "diff"}:
            observed_environments.append(dict(env or {}))
        return original_git(*args, env=env, **kwargs)

    monkeypatch.setattr(checkpoint, "git", recording_git)
    state = {
        "directory": state_directory,
        "patch": state_directory / "checkpoint.patch",
        "metadata": state_directory / "checkpoint.json",
        "plan": state_directory / "plan.json",
        "stop": state_directory / "checkpoint.stop",
    }

    checkpoint._write_snapshot_unlocked(base_sha, "readonly-test", 1, state=state)

    assert len(observed_environments) == 3
    for environment in observed_environments:
        object_directory = Path(environment["GIT_OBJECT_DIRECTORY"])
        assert object_directory.parent.parent == state_directory
        assert environment["GIT_ALTERNATE_OBJECT_DIRECTORIES"] == str(source_objects_path)
        assert Path(environment["GIT_INDEX_FILE"]).parent == object_directory.parent
    assert state["patch"].is_file()
    assert b"app/new.py" in state["patch"].read_bytes()
    after_objects = subprocess.run(
        ["git", "-C", str(repository), "count-objects", "-v"],
        check=True, capture_output=True, text=True,
    ).stdout
    assert after_objects == before_objects
    assert not list(state_directory.glob("checkpoint-git-*"))




def _write_indexed_checkpoint(tmp_path: Path, run_id: str, updated_at: float) -> dict[str, Path]:
    state = checkpoint.paths(run_id, 1)
    patch = f"checkpoint patch for {run_id}".encode("utf-8")
    state["patch"].write_bytes(patch)
    metadata = {
        "schema_version": 4,
        "run_id": run_id,
        "task": 1,
        "base_sha": "d" * 40,
        "watcher_pid": None,
        "watcher_started_at": None,
        "watcher_ready": False,
        "updated_at": updated_at,
        "patch_bytes": len(patch),
    }
    state["metadata"].write_text(json.dumps(metadata), encoding="utf-8")
    return state


def test_checkpoint_index_is_authoritative_and_inactive_pointer_preserves_history(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    old_state = _write_indexed_checkpoint(tmp_path, "run-old", 500.0)
    active_state = _write_indexed_checkpoint(tmp_path, "run-active", 100.0)

    active_metadata = json.loads(active_state["metadata"].read_text(encoding="utf-8"))
    checkpoint._write_checkpoint_index_unlocked(active_metadata, active_state)

    latest = checkpoint._latest_checkpoint()
    assert latest is not None
    assert latest[0]["run_id"] == "run-active"
    assert latest[1]["patch"].read_bytes() == active_state["patch"].read_bytes()

    index_path = tmp_path / checkpoint.CHECKPOINT_INDEX_NAME
    active_index = json.loads(index_path.read_text(encoding="utf-8"))
    assert active_index["active"] is True
    assert "path" not in active_index
    assert "patch" not in active_index

    checkpoint._deactivate_checkpoint_index_unlocked(tmp_path, "run-active", 1)
    inactive_index = json.loads(index_path.read_text(encoding="utf-8"))
    assert inactive_index["active"] is False
    assert checkpoint._latest_checkpoint() is None

    # Neither the completed snapshot nor older history is deleted/reactivated.
    assert active_state["patch"].is_file()
    assert active_state["metadata"].is_file()
    assert old_state["patch"].is_file()
    assert old_state["metadata"].is_file()


def test_checkpoint_index_corruption_fails_closed_without_legacy_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    _write_indexed_checkpoint(tmp_path, "run-safe", 100.0)
    (tmp_path / checkpoint.CHECKPOINT_INDEX_NAME).write_text("{broken", encoding="utf-8")

    with pytest.raises(RuntimeError, match="Checkpoint index is unreadable"):
        checkpoint._latest_checkpoint()


def test_checkpoint_index_patch_mismatch_preserves_snapshot_and_blocks_restore(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    state = _write_indexed_checkpoint(tmp_path, "run-mismatch", 100.0)
    metadata = json.loads(state["metadata"].read_text(encoding="utf-8"))
    checkpoint._write_checkpoint_index_unlocked(metadata, state)
    state["patch"].write_bytes(b"tampered patch with a different length")

    with pytest.raises(RuntimeError, match="patch size"):
        checkpoint._latest_checkpoint()

    assert state["metadata"].is_file()
    assert state["patch"].read_bytes() == b"tampered patch with a different length"



def test_clear_legacy_checkpoint_writes_inactive_pointer_before_removing_only_target(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    monkeypatch.setattr(checkpoint, "stop_existing_watcher", lambda _metadata: None)
    older = _write_indexed_checkpoint(tmp_path, "run-history", 50.0)
    active = _write_indexed_checkpoint(tmp_path, "run-to-clear", 100.0)

    assert not (tmp_path / checkpoint.CHECKPOINT_INDEX_NAME).exists()
    checkpoint.clear("run-to-clear", 1)

    index = json.loads((tmp_path / checkpoint.CHECKPOINT_INDEX_NAME).read_text(encoding="utf-8"))
    assert index["active"] is False
    assert not active["patch"].exists()
    assert not active["metadata"].exists()
    assert older["patch"].read_bytes() == b"checkpoint patch for run-history"
    assert older["metadata"].is_file()
    assert checkpoint._latest_checkpoint() is None


def test_checkpoint_index_publication_rejects_unsupported_identity_without_deleting_source(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    state = checkpoint.paths("run-valid", 1)
    state["patch"].write_bytes(b"preserve source bytes")
    invalid = {
        "schema_version": 4,
        "run_id": "run-valid",
        "task": 1,
        "base_sha": "not-a-valid-base",
        "updated_at": 100.0,
        "patch_bytes": state["patch"].stat().st_size,
    }
    state["metadata"].write_text(json.dumps(invalid), encoding="utf-8")

    with pytest.raises(RuntimeError, match="cannot be represented"):
        checkpoint._write_checkpoint_index_unlocked(invalid, state)

    assert state["patch"].read_bytes() == b"preserve source bytes"
    assert state["metadata"].is_file()
    assert not (tmp_path / checkpoint.CHECKPOINT_INDEX_NAME).exists()


def test_retiring_exact_checkpoint_preserves_another_indexed_owner(monkeypatch, tmp_path):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    monkeypatch.setattr(checkpoint, "stop_existing_watcher", lambda _metadata: None)
    accepted = _write_indexed_checkpoint(tmp_path, "accepted-run", 100.0)
    unrelated = _write_indexed_checkpoint(tmp_path, "different-run", 150.0)
    checkpoint._write_checkpoint_index_unlocked(
        json.loads(unrelated["metadata"].read_text(encoding="utf-8")), unrelated,
    )

    checkpoint.clear("accepted-run", 1)

    assert not accepted["patch"].exists()
    assert not accepted["metadata"].exists()
    assert unrelated["patch"].read_bytes() == b"checkpoint patch for different-run"
    assert checkpoint._latest_checkpoint()[0]["run_id"] == "different-run"


@pytest.mark.parametrize("retired", ["accepted-run", "absent"])
def test_retiring_older_unindexed_checkpoint_preserves_latest_owner(monkeypatch, tmp_path, retired):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    _write_indexed_checkpoint(tmp_path, "accepted-run", 100.0)
    newest = _write_indexed_checkpoint(tmp_path, "newer-run", 200.0)
    expected = newest["patch"].read_bytes()

    checkpoint.clear(retired, 1)

    assert checkpoint._latest_checkpoint()[0]["run_id"] == "newer-run"
    assert newest["patch"].read_bytes() == expected


def test_ambiguous_unindexed_checkpoint_cleanup_preserves_both_owners(monkeypatch, tmp_path):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    first = _write_indexed_checkpoint(tmp_path, "first", 100.0)
    second = _write_indexed_checkpoint(tmp_path, "second", 100.0)

    with pytest.raises(RuntimeError, match="ambiguous timestamps"):
        checkpoint.clear("first", 1)

    assert first["patch"].is_file() and second["patch"].is_file()
    assert not (tmp_path / checkpoint.CHECKPOINT_INDEX_NAME).exists()


def test_scoped_cleanup_rejects_foreign_metadata_before_stopping_watcher(monkeypatch, tmp_path):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    first = _write_indexed_checkpoint(tmp_path, "first", 100.0)
    other = _write_indexed_checkpoint(tmp_path, "other", 200.0)
    first["metadata"].write_bytes(other["metadata"].read_bytes())
    monkeypatch.setattr(checkpoint, "stop_existing_watcher", lambda _: pytest.fail("foreign watcher"))

    with pytest.raises(RuntimeError, match="belongs to a different run"):
        checkpoint.clear("first", 1)

    assert first["patch"].is_file() and other["patch"].is_file()


def test_restore_preserves_new_owner_selected_before_lock(monkeypatch, tmp_path):
    monkeypatch.setattr(checkpoint, "store_dir", lambda: tmp_path)
    previous = _write_indexed_checkpoint(tmp_path, "first", 100.0)
    following = _write_indexed_checkpoint(tmp_path, "second", 200.0)

    def select(state):
        metadata = json.loads(state["metadata"].read_bytes())
        checkpoint._write_checkpoint_index_unlocked(metadata, state)

    select(previous)
    monkeypatch.setattr(checkpoint, "stop_existing_watcher", lambda _: select(following))
    with pytest.raises(RuntimeError, match="ownership changed"):
        checkpoint.restore("a" * 40)
    assert checkpoint._latest_checkpoint()[0]["run_id"] == "second"
    assert not previous["stop"].exists()
    assert previous["patch"].exists() and following["patch"].exists()

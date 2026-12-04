from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from app.modules.autonomous_engineering.scripts.autonomous_engineering_pending_pr_state import (
    clear_pending_state,
    load_pending_pr,
    recover_pending_state_cleanup_unlocked,
    save_pending_pr_unlocked,
)
from app.modules.autonomous_engineering.scripts.autonomous_engineering_pending_task_state import claim_pending_task_owner_unlocked, owner_fence
from app.modules.autonomous_engineering.scripts.autonomous_engineering_state_lock import durable_state_lock


def _seed_pending_state(state_dir: Path) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / "pending-autonomous-pr.json").write_text("{}", encoding="utf-8")
    (state_dir / "pending-manual-task.txt").write_text("accepted task", encoding="utf-8")
    (state_dir / "pending-manual-task-owner.json").write_text("{}", encoding="utf-8")



def _seed_fenced_pending_state(state_dir: Path) -> dict:
    state_dir.mkdir(parents=True, exist_ok=True)
    task = "accepted task with an owner fence"
    (state_dir / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    with durable_state_lock(state_dir):
        owner = claim_pending_task_owner_unlocked(
            state_dir, task, "5001", 1, source="manual_dispatch",
        )
        pending = {
            "number": 42,
            "url": "https://github.com/owner/repository/pull/42",
            "head_sha": "a" * 40,
            "base_sha": "b" * 40,
            "branch": "codex/local-engineering-5001-1-task-1",
            "run_id": "5001",
            "task": 1,
            "task_owner_fence": owner_fence(owner),
        }
        save_pending_pr_unlocked(pending, "owner/repository", state_dir)
    return pending

def test_interrupted_post_merge_cleanup_resumes_legacy_pr_only_cleanup(tmp_path: Path):
    pending = {
        "number": 42,
        "url": "https://github.com/owner/repository/pull/42",
        "head_sha": "a" * 40,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-5001-1-task-1",
        "run_id": "5001",
        "task": 1,
    }
    (tmp_path / "pending-autonomous-pr.json").write_text(json.dumps(pending), encoding="utf-8")
    marker = {
        "schema_version": 1,
        "operation": "clear_after_verified_post_merge",
        "run_id": "5001",
        "created_at": time.time(),
    }
    (tmp_path / "pending-state-cleanup.json").write_text(json.dumps(marker), encoding="utf-8")

    with durable_state_lock(tmp_path):
        assert recover_pending_state_cleanup_unlocked(tmp_path) is True
        assert recover_pending_state_cleanup_unlocked(tmp_path) is False

    assert not (tmp_path / "pending-autonomous-pr.json").exists()
    assert not (tmp_path / "pending-state-cleanup.json").exists()


def test_legacy_cleanup_marker_cannot_delete_an_unfenced_task(tmp_path: Path):
    _seed_pending_state(tmp_path)
    marker = {
        "schema_version": 1,
        "operation": "clear_after_verified_post_merge",
        "run_id": "5001",
        "created_at": time.time(),
    }
    marker_path = tmp_path / "pending-state-cleanup.json"
    marker_path.write_text(json.dumps(marker), encoding="utf-8")

    with durable_state_lock(tmp_path):
        with pytest.raises(RuntimeError, match="no task fencing proof"):
            recover_pending_state_cleanup_unlocked(tmp_path)

    assert (tmp_path / "pending-autonomous-pr.json").exists()
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == "accepted task"
    assert (tmp_path / "pending-manual-task-owner.json").exists()
    assert marker_path.exists()


def test_malformed_cleanup_marker_preserves_all_pending_state(tmp_path: Path):
    _seed_pending_state(tmp_path)
    (tmp_path / "pending-state-cleanup.json").write_text("{broken", encoding="utf-8")

    with durable_state_lock(tmp_path):
        with pytest.raises(RuntimeError, match="malformed"):
            recover_pending_state_cleanup_unlocked(tmp_path)

    assert (tmp_path / "pending-autonomous-pr.json").exists()
    assert (tmp_path / "pending-manual-task.txt").read_text(encoding="utf-8") == "accepted task"
    assert (tmp_path / "pending-manual-task-owner.json").exists()


def test_clear_pending_state_commits_and_completes_cleanup_intent(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
):
    shared_state_tmp_path = tmp_path / "shared-state"
    shared_state_tmp_path.mkdir(parents=True, exist_ok=True)
    expected_pr = _seed_fenced_pending_state(shared_state_tmp_path)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path))

    clear_pending_state(expected_pr=expected_pr)

    assert load_pending_pr() is None
    assert not (shared_state_tmp_path / "pending-manual-task.txt").exists()
    assert not (shared_state_tmp_path / "pending-manual-task-owner.json").exists()
    assert not (shared_state_tmp_path / "pending-state-cleanup.json").exists()


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/owner/repository/pull/42",
        "https://github.com/owner/repository/pull/43",
        "https://github.com/owner/repository/pull/42?redirect=evil",
        "https://github.com/owner/repository/pull/42#fragment",
    ],
)
def test_pending_pr_loader_rejects_noncanonical_or_mismatched_urls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, url: str,
):
    shared_state_tmp_path = tmp_path / "shared-state"
    shared_state_tmp_path.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(shared_state_tmp_path))
    record = {
        "number": 42,
        "url": url,
        "head_sha": "a" * 40,
        "base_sha": "b" * 40,
        "branch": "codex/local-engineering-123-1-task-1",
        "run_id": "123",
        "task": 1,
    }
    shared_state_tmp_path.mkdir(parents=True, exist_ok=True)
    path = shared_state_tmp_path / "pending-autonomous-pr.json"
    path.write_text(json.dumps(record), encoding="utf-8")

    with pytest.raises(RuntimeError, match="durable contract"):
        load_pending_pr()



def test_pending_pr_writer_rejects_expired_task_owner_lease(tmp_path: Path):
    task = "PR metadata must not outlive its task owner lease"
    (tmp_path / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    with durable_state_lock(tmp_path):
        owner = claim_pending_task_owner_unlocked(
            tmp_path, task, "5300", 1, source="manual_dispatch",
        )
        expired_now = time.time()
        expired = {
            **owner,
            "claimed_at": expired_now - 10,
            "lease_expires_at": expired_now - 1,
        }
        (tmp_path / "pending-manual-task-owner.json").write_text(
            json.dumps(expired, sort_keys=True), encoding="utf-8",
        )
        pending = {
            "number": 43,
            "url": "https://github.com/owner/repository/pull/43",
            "head_sha": "c" * 40,
            "base_sha": "d" * 40,
            "branch": "codex/local-engineering-5300-1-task-1",
            "run_id": "5300",
            "task": 1,
            "task_owner_fence": owner_fence(expired),
        }
        with pytest.raises(RuntimeError, match="expired task ownership lease"):
            save_pending_pr_unlocked(pending, "owner/repository", tmp_path)

    assert not (tmp_path / "pending-autonomous-pr.json").exists()


def test_post_merge_cleanup_refuses_changed_pending_owner(monkeypatch, tmp_path):
    state = tmp_path / "shared-state"
    state.mkdir(parents=True, exist_ok=True)
    current = _seed_fenced_pending_state(state)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state))
    pending_path = state / "pending-autonomous-pr.json"
    with pytest.raises(RuntimeError, match="Pending PR ownership changed"):
        clear_pending_state(
            expected_pr={**current, "run_id": "121"},
            retire_checkpoint=lambda: pytest.fail("must preserve checkpoint"),
        )
    assert json.loads(pending_path.read_text(encoding="utf-8")) == current
    assert (state / "pending-manual-task.txt").read_text(encoding="utf-8") == "accepted task with an owner fence"
    assert not (state / "pending-state-cleanup.json").exists()

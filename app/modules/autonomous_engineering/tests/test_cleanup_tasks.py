from __future__ import annotations

import subprocess

from fastapi import HTTPException

from engineering_module.application.cleanup_tasks import (
    BATCH_SIZE,
    BATCH_TASK_TYPE,
    TASK_TYPE,
    handle_cleanup_batch,
    handle_cleanup_task,
)


def _snapshot(run_ids, *, total=None, phase="delete"):
    total = len(run_ids) if total is None else total
    seen_ids = list(run_ids)
    seen_ids.extend(1_000_000 + index for index in range(total - len(seen_ids)))
    return {
        "version": 1,
        "phase": phase,
        "page": (total + 99) // 100 + 1,
        "total_count": total,
        "run_ids": list(run_ids),
        "seen_ids": seen_ids,
    }


def test_parent_task_snapshots_and_enqueues_first_fenced_batch():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [
                {"id": 11, "status": "completed"},
                {"id": 12, "status": "queued"},
            ],
        },
    }
    checkpoints = []
    created = []
    idle_checks = []

    def create(task_type, payload, **kwargs):
        created.append((task_type, payload, kwargs))
        return {"id": 101, "task_type": task_type, "status": "queued"}

    result = handle_cleanup_task(
        {"confirm": True},
        None,
        task_id=1,
        worker_id="parent-worker",
        lease_epoch=4,
        authenticated_gh=lambda: "gh",
        github_api_json=lambda _gh, path, **_kwargs: pages[path],
        workflow="autonomous-codex-engineering.yml",
        require_all_remote_runs_idle=lambda *_args, **_kwargs: idle_checks.append(True),
        create_managed_task=create,
        save_checkpoint=lambda value: checkpoints.append(dict(value)) or {},
    )

    assert result["status"] == "scheduled"
    assert result["first_child_task_id"] == 101
    assert result["candidate_count"] == 1
    assert result["preserved_count"] == 1
    assert created[0][0] == BATCH_TASK_TYPE
    assert created[0][1] == {
        "parent_task_id": 1, "batch_index": 0, "start_index": 0, "end_index": 1
    }
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:batch:0"
    assert created[0][2]["parent_context"] == {
        "task_id": 1, "worker_id": "parent-worker", "lease_epoch": 4
    }
    assert created[0][2]["expected_task_type"] == TASK_TYPE
    assert checkpoints[-1]["phase"] == "delete"
    assert checkpoints[-1]["run_ids"] == [11]
    assert idle_checks == [True, True]


def test_batch_task_deletes_only_its_snapshot_slice():
    parent_checkpoint = {
        "version": 1,
        "phase": "delete",
        "page": 2,
        "total_count": 1,
        "run_ids": [77],
        "seen_ids": [77],
    }
    saved = []
    deleted = []

    result = handle_cleanup_batch(
        {"parent_task_id": 1, "batch_index": 0, "start_index": 0, "end_index": 1},
        None,
        task_id=2,
        worker_id="batch-worker",
        lease_epoch=9,
        get_task=lambda task_id: {
            "id": task_id, "task_type": TASK_TYPE, "payload": {"confirm": True},
            "checkpoint": parent_checkpoint,
        },
        authenticated_gh=lambda: "gh",
        github_api_json=lambda *_args, **_kwargs: {},
        workflow="autonomous-codex-engineering.yml",
        require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
        verified_workflow_run=lambda _gh, run_id: {"id": run_id, "status": "completed"},
        run_command=lambda command, **_kwargs: deleted.append(command[-1]) or subprocess.CompletedProcess(command, 0, "", ""),
        repository=lambda: "owner/repo",
        create_managed_task=lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("No next batch expected")),
        save_checkpoint=lambda value: saved.append(dict(value)) or {},
    )

    assert deleted == ["repos/owner/repo/actions/runs/77"]
    assert result["deleted_count"] == 1
    assert result["next_task_id"] is None
    assert saved[-1]["next_index"] == 1


def test_batch_task_chains_next_batch_with_deterministic_dedupe_key():
    run_ids = list(range(1, BATCH_SIZE + 2))
    parent_checkpoint = _snapshot(run_ids, total=len(run_ids))
    created = []
    calls = []

    def create(task_type, payload, **kwargs):
        created.append((task_type, payload, kwargs))
        return {"id": 303}

    result = handle_cleanup_batch(
        {"parent_task_id": 1, "batch_index": 0, "start_index": 0, "end_index": BATCH_SIZE},
        None,
        task_id=2,
        worker_id="batch-worker",
        lease_epoch=9,
        get_task=lambda task_id: {
            "id": task_id, "task_type": TASK_TYPE, "payload": {"confirm": True},
            "checkpoint": parent_checkpoint,
        },
        authenticated_gh=lambda: "gh",
        github_api_json=lambda *_args, **_kwargs: {},
        workflow="autonomous-codex-engineering.yml",
        require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
        verified_workflow_run=lambda _gh, run_id: {"id": run_id, "status": "completed"},
        run_command=lambda command, **_kwargs: calls.append(command[-1]) or subprocess.CompletedProcess(command, 0, "", ""),
        repository=lambda: "owner/repo",
        create_managed_task=create,
        save_checkpoint=lambda _value: {},
    )

    assert len(calls) == BATCH_SIZE
    assert result["next_task_id"] == 303
    assert created[0][0] == BATCH_TASK_TYPE
    assert created[0][1] == {
        "parent_task_id": 1, "batch_index": 1,
        "start_index": BATCH_SIZE, "end_index": BATCH_SIZE + 1,
    }
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:batch:1"
    assert created[0][2]["parent_context"] == {
        "task_id": 2, "worker_id": "batch-worker", "lease_epoch": 9
    }
    assert created[0][2]["expected_task_type"] == BATCH_TASK_TYPE


def test_batch_retry_after_delete_before_checkpoint_is_idempotent():
    parent_checkpoint = _snapshot([77], total=1)

    def verify(_gh, _run_id):
        raise HTTPException(status_code=404, detail="already deleted")

    result = handle_cleanup_batch(
        {"parent_task_id": 1, "batch_index": 0, "start_index": 0, "end_index": 1},
        None,
        task_id=2,
        worker_id="batch-worker",
        lease_epoch=9,
        get_task=lambda task_id: {
            "id": task_id, "task_type": TASK_TYPE, "payload": {"confirm": True},
            "checkpoint": parent_checkpoint,
        },
        authenticated_gh=lambda: "gh",
        github_api_json=lambda *_args, **_kwargs: {},
        workflow="autonomous-codex-engineering.yml",
        require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
        verified_workflow_run=verify,
        run_command=lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("Already deleted")),
        repository=lambda: "owner/repo",
        create_managed_task=lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("No next batch expected")),
        save_checkpoint=lambda _value: {},
    )

    assert result["deleted_count"] == 1
    assert result["preserved_count"] == 0


def test_parent_task_rejects_incomplete_history_page_before_enqueue():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [{"id": 1, "status": "completed"}],
        },
    }
    created = []
    try:
        handle_cleanup_task(
            {"confirm": True},
            None,
            task_id=1,
            worker_id="parent-worker",
            lease_epoch=1,
            authenticated_gh=lambda: "gh",
            github_api_json=lambda _gh, path, **_kwargs: pages[path],
            workflow="autonomous-codex-engineering.yml",
            require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
            create_managed_task=lambda *args, **kwargs: created.append((args, kwargs)),
            save_checkpoint=lambda _value: {},
        )
    except HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("Incomplete history page must be rejected.")
    assert created == []


def test_parent_task_requires_explicit_confirmation_before_authentication():
    try:
        handle_cleanup_task(
            {"confirm": False},
            None,
            task_id=1,
            worker_id="parent-worker",
            lease_epoch=1,
            authenticated_gh=lambda: (_ for _ in ()).throw(AssertionError("Must not authenticate")),
            github_api_json=lambda *_args, **_kwargs: None,
            workflow="autonomous-codex-engineering.yml",
            require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
            create_managed_task=lambda *_args, **_kwargs: None,
            save_checkpoint=lambda *_args, **_kwargs: None,
        )
    except ValueError as exc:
        assert "confirmation" in str(exc)
    else:
        raise AssertionError("Missing confirmation must be rejected.")

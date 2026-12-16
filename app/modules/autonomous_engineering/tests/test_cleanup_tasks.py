from __future__ import annotations

import subprocess

from fastapi import HTTPException

from engineering_module.application.cleanup_tasks import (
    BATCH_SIZE,
    BATCH_TASK_TYPE,
    SNAPSHOT_PAGES_PER_TASK,
    SNAPSHOT_TASK_TYPE,
    TASK_TYPE,
    handle_cleanup_batch,
    handle_cleanup_snapshot_task,
    handle_cleanup_task,
)


def _snapshot(run_ids, *, total=None, phase="delete", page=None, seen_ids=None):
    total = len(run_ids) if total is None else total
    if seen_ids is None:
        seen_ids = list(run_ids)
        seen_ids.extend(1_000_000 + index for index in range(total - len(seen_ids)))
    return {
        "version": 1,
        "phase": phase,
        "page": page if page is not None else (total + 99) // 100 + 1,
        "total_count": total,
        "run_ids": list(run_ids),
        "seen_ids": list(seen_ids),
    }


def _snapshot_dependencies(*, task_id=2, checkpoint=None, result=None, create=None):
    saved = []
    created = []
    idle = []

    def create_task(task_type, payload, **kwargs):
        created.append((task_type, payload, kwargs))
        return create or {"id": 101, "task_type": task_type, "status": "queued"}

    return {
        "task_id": task_id,
        "worker_id": "snapshot-worker",
        "lease_epoch": 4,
        "get_task": lambda lookup_id: (
            {
                "id": lookup_id,
                "task_type": TASK_TYPE,
                "status": "succeeded",
                "payload": {"confirm": True},
                "result": {"next_task_id": task_id},
            }
            if lookup_id == 1
            else {
                "id": lookup_id,
                "task_type": SNAPSHOT_TASK_TYPE,
                "status": "succeeded",
                "payload": {
                    "root_task_id": 1,
                    "snapshot_index": 0,
                    "previous_snapshot_task_id": None,
                    "page_start": 1,
                },
                "checkpoint": checkpoint,
                "result": result,
            }
        ),
        "authenticated_gh": lambda: "gh",
        "github_api_json": lambda *_args, **_kwargs: {},
        "workflow": "autonomous-codex-engineering.yml",
        "require_all_remote_runs_idle": lambda *_args, **_kwargs: idle.append(True),
        "create_managed_task": create_task,
        "save_checkpoint": lambda value: saved.append(dict(value)) or {},
    }, saved, created, idle


def test_parent_task_enqueues_first_snapshot_task_with_fenced_dedupe():
    created = []

    result = handle_cleanup_task(
        {"confirm": True},
        None,
        task_id=1,
        worker_id="parent-worker",
        lease_epoch=4,
        create_managed_task=lambda task_type, payload, **kwargs: (
            created.append((task_type, payload, kwargs)) or {"id": 101}
        ),
    )

    assert result == {"status": "scheduled", "stage": "snapshot", "next_task_id": 101}
    assert created[0][0] == SNAPSHOT_TASK_TYPE
    assert created[0][1] == {
        "root_task_id": 1,
        "snapshot_index": 0,
        "previous_snapshot_task_id": None,
        "page_start": 1,
    }
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:snapshot:0"
    assert created[0][2]["expected_task_type"] == TASK_TYPE
    assert created[0][2]["parent_context"] == {
        "task_id": 1, "worker_id": "parent-worker", "lease_epoch": 4
    }


def test_snapshot_task_saves_full_inventory_then_enqueues_delete_batch():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [
                {"id": 11, "status": "completed"},
                {"id": 12, "status": "queued"},
            ],
        },
    }
    deps, saved, created, idle = _snapshot_dependencies()
    deps["github_api_json"] = lambda _gh, path, **_kwargs: pages[path]

    result = handle_cleanup_snapshot_task(
        {
            "root_task_id": 1, "snapshot_index": 0,
            "previous_snapshot_task_id": None, "page_start": 1,
        },
        None,
        **deps,
    )

    assert result["stage"] == "delete"
    assert result["next_task_id"] == 101
    assert result["candidate_count"] == 1
    assert result["preserved_count"] == 1
    assert saved[-1]["phase"] == "delete"
    assert saved[-1]["run_ids"] == [11]
    assert created[0][0] == BATCH_TASK_TYPE
    assert created[0][1] == {
        "snapshot_task_id": 2, "previous_task_id": 2, "batch_index": 0, "start_index": 0, "end_index": 1
    }
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:delete:0"
    assert idle == [True]


def test_snapshot_task_processes_bounded_pages_and_chains_next_snapshot():
    pages = {}
    for page in range(1, SNAPSHOT_PAGES_PER_TASK + 1):
        first = (page - 1) * 100 + 1
        pages[f"actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page={page}"] = {
            "total_count": 501,
            "workflow_runs": [
                {"id": run_id, "status": "completed"}
                for run_id in range(first, first + 100)
            ],
        }
    deps, saved, created, _idle = _snapshot_dependencies()
    deps["github_api_json"] = lambda _gh, path, **_kwargs: pages[path]

    result = handle_cleanup_snapshot_task(
        {
            "root_task_id": 1, "snapshot_index": 0,
            "previous_snapshot_task_id": None, "page_start": 1,
        },
        None,
        **deps,
    )

    assert result["stage"] == "snapshot"
    assert result["next_task_id"] == 101
    assert result["page"] == 5
    assert len(pages) == SNAPSHOT_PAGES_PER_TASK
    assert saved[-1]["page"] == 6
    assert len(saved[-1]["seen_ids"]) == 500
    assert created[0][0] == SNAPSHOT_TASK_TYPE
    assert created[0][1] == {
        "root_task_id": 1,
        "snapshot_index": 1,
        "previous_snapshot_task_id": 2,
        "page_start": 6,
    }


def test_final_snapshot_batch_resumes_from_previous_checkpoint_and_enqueues_delete():
    previous_checkpoint = _snapshot(
        list(range(1, 501)),
        total=501,
        phase="snapshot",
        page=6,
        seen_ids=list(range(1, 501)),
    )
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=6": {
            "total_count": 501,
            "workflow_runs": [{"id": 501, "status": "completed"}],
        },
    }
    deps, saved, created, _idle = _snapshot_dependencies(
        task_id=3,
        checkpoint=previous_checkpoint,
        result={"next_task_id": 3},
    )
    deps["github_api_json"] = lambda _gh, path, **_kwargs: pages[path]

    result = handle_cleanup_snapshot_task(
        {
            "root_task_id": 1, "snapshot_index": 1,
            "previous_snapshot_task_id": 2, "page_start": 6,
        },
        None,
        **deps,
    )

    assert result["stage"] == "delete"
    assert result["candidate_count"] == 501
    assert saved[-1]["phase"] == "delete"
    assert len(saved[-1]["run_ids"]) == 501
    assert created[0][0] == BATCH_TASK_TYPE
    assert created[0][1]["snapshot_task_id"] == 3


def _batch_dependencies(snapshot_checkpoint, *, verify, create=None):
    saved = []
    created = []
    deleted = []

    def create_task(task_type, payload, **kwargs):
        created.append((task_type, payload, kwargs))
        return create or {"id": 303}

    return {
        "task_id": 2,
        "worker_id": "batch-worker",
        "lease_epoch": 9,
        "get_task": lambda snapshot_id: {
            "id": snapshot_id,
            "task_type": SNAPSHOT_TASK_TYPE,
            "status": "succeeded",
            "payload": {
                "root_task_id": 1,
                "snapshot_index": 0,
                "previous_snapshot_task_id": None,
                "page_start": 1,
            },
            "checkpoint": snapshot_checkpoint,
            "result": {"next_task_id": 2},
        },
        "authenticated_gh": lambda: "gh",
        "github_api_json": lambda *_args, **_kwargs: {},
        "workflow": "autonomous-codex-engineering.yml",
        "require_all_remote_runs_idle": lambda *_args, **_kwargs: None,
        "verified_workflow_run": verify,
        "run_command": lambda command, **_kwargs: (
            deleted.append(command[-1]) or subprocess.CompletedProcess(command, 0, "", "")
        ),
        "repository": lambda: "owner/repo",
        "create_managed_task": create_task,
        "save_checkpoint": lambda value: saved.append(dict(value)) or {},
    }, saved, created, deleted


def test_batch_task_deletes_only_completed_ids_from_immutable_snapshot():
    snapshot = _snapshot([77], total=1)
    deps, saved, created, deleted = _batch_dependencies(
        snapshot,
        verify=lambda _gh, run_id: {"id": run_id, "status": "completed"},
    )

    result = handle_cleanup_batch(
        {"snapshot_task_id": 3, "previous_task_id": 3, "batch_index": 0, "start_index": 0, "end_index": 1},
        None,
        **deps,
    )

    assert deleted == ["repos/owner/repo/actions/runs/77"]
    assert result["deleted_count"] == 1
    assert result["next_task_id"] is None
    assert saved[-1]["next_index"] == 1
    assert created == []


def test_batch_task_chains_next_batch_with_stable_dedupe_key():
    run_ids = list(range(1, BATCH_SIZE + 2))
    snapshot = _snapshot(run_ids, total=len(run_ids))
    deps, _saved, created, deleted = _batch_dependencies(
        snapshot,
        verify=lambda _gh, run_id: {"id": run_id, "status": "completed"},
    )

    result = handle_cleanup_batch(
        {"snapshot_task_id": 3, "previous_task_id": 3, "batch_index": 0, "start_index": 0, "end_index": BATCH_SIZE},
        None,
        **deps,
    )

    assert len(deleted) == BATCH_SIZE
    assert result["next_task_id"] == 303
    assert created[0][0] == BATCH_TASK_TYPE
    assert created[0][1] == {
        "snapshot_task_id": 3, "previous_task_id": 2, "batch_index": 1,
        "start_index": BATCH_SIZE, "end_index": BATCH_SIZE + 1,
    }
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:delete:1"
    assert created[0][2]["parent_context"] == {
        "task_id": 2, "worker_id": "batch-worker", "lease_epoch": 9
    }


def test_batch_retry_after_delete_before_checkpoint_is_idempotent():
    snapshot = _snapshot([77], total=1)

    def verify(_gh, _run_id):
        raise HTTPException(status_code=404, detail="already deleted")

    deps, _saved, _created, deleted = _batch_dependencies(snapshot, verify=verify)
    result = handle_cleanup_batch(
        {"snapshot_task_id": 3, "previous_task_id": 3, "batch_index": 0, "start_index": 0, "end_index": 1},
        None,
        **deps,
    )

    assert result["deleted_count"] == 1
    assert result["preserved_count"] == 0
    assert deleted == []


def test_snapshot_task_rejects_incomplete_history_page_before_enqueue():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [{"id": 1, "status": "completed"}],
        },
    }
    deps, _saved, created, _idle = _snapshot_dependencies()
    deps["github_api_json"] = lambda _gh, path, **_kwargs: pages[path]

    try:
        handle_cleanup_snapshot_task(
            {
                "root_task_id": 1, "snapshot_index": 0,
                "previous_snapshot_task_id": None, "page_start": 1,
            },
            None,
            **deps,
        )
    except HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("Incomplete history page must be rejected.")
    assert created == []


def test_parent_task_requires_explicit_confirmation_before_enqueue():
    try:
        handle_cleanup_task(
            {"confirm": False},
            None,
            task_id=1,
            worker_id="parent-worker",
            lease_epoch=1,
            create_managed_task=lambda *_args, **_kwargs: (_ for _ in ()).throw(
                AssertionError("Must not enqueue without confirmation")
            ),
        )
    except ValueError as exc:
        assert "confirmation" in str(exc)
    else:
        raise AssertionError("Missing confirmation must be rejected.")


def test_snapshot_retries_after_final_page_checkpoint_without_fetching_extra_page():
    checkpoint = _snapshot(
        [77],
        total=1,
        phase="snapshot",
        page=2,
        seen_ids=[77],
    )
    deps, saved, created, _idle = _snapshot_dependencies(checkpoint=checkpoint)
    deps["github_api_json"] = lambda *_args, **_kwargs: (_ for _ in ()).throw(
        AssertionError("The final page was already checkpointed.")
    )

    result = handle_cleanup_snapshot_task(
        {
            "root_task_id": 1, "snapshot_index": 0,
            "previous_snapshot_task_id": None, "page_start": 1,
        },
        checkpoint,
        **deps,
    )

    assert result["stage"] == "delete"
    assert result["next_task_id"] == 101
    assert created[0][0] == BATCH_TASK_TYPE
    assert saved[-1]["phase"] == "delete"


def test_batch_retry_after_checkpoint_reuses_stable_next_task_key():
    run_ids = list(range(1, BATCH_SIZE + 2))
    snapshot = _snapshot(run_ids, total=len(run_ids))
    complete_checkpoint = {
        "version": 1,
        "next_index": BATCH_SIZE,
        "deleted_count": BATCH_SIZE,
        "preserved_count": 0,
    }
    deps, saved, created, deleted = _batch_dependencies(
        snapshot,
        verify=lambda *_args: (_ for _ in ()).throw(AssertionError("Batch already checkpointed.")),
    )

    result = handle_cleanup_batch(
        {
            "snapshot_task_id": 3, "previous_task_id": 3,
            "batch_index": 0, "start_index": 0, "end_index": BATCH_SIZE,
        },
        complete_checkpoint,
        **deps,
    )

    assert result["next_task_id"] == 303
    assert deleted == []
    assert created[0][2]["dedupe_key"] == "autonomous-engineering:cleanup:1:delete:1"
    assert saved[-1] == complete_checkpoint


def test_active_workflow_blocks_batch_before_any_delete():
    snapshot = _snapshot([77], total=1)
    deps, _saved, _created, deleted = _batch_dependencies(
        snapshot,
        verify=lambda _gh, run_id: {"id": run_id, "status": "completed"},
    )
    deps["require_all_remote_runs_idle"] = lambda *_args, **_kwargs: (
        (_ for _ in ()).throw(HTTPException(status_code=409, detail="active workflow"))
    )

    try:
        handle_cleanup_batch(
            {
                "snapshot_task_id": 3, "previous_task_id": 3,
                "batch_index": 0, "start_index": 0, "end_index": 1,
            },
            None,
            **deps,
        )
    except HTTPException as exc:
        assert exc.status_code == 409
    else:
        raise AssertionError("An active workflow must stop deletion.")
    assert deleted == []


def test_second_delete_batch_requires_completed_predecessor_checkpoint():
    run_ids = list(range(1, BATCH_SIZE + 2))
    snapshot = _snapshot(run_ids, total=len(run_ids))
    deps, _saved, _created, deleted = _batch_dependencies(
        snapshot,
        verify=lambda _gh, run_id: {"id": run_id, "status": "completed"},
    )
    snapshot_lookup = deps["get_task"]

    def get_task(task_id):
        if task_id == 3:
            return snapshot_lookup(task_id)
        return {
            "id": task_id,
            "task_type": BATCH_TASK_TYPE,
            "status": "succeeded",
            "payload": {
                "snapshot_task_id": 3,
                "previous_task_id": 3,
                "batch_index": 0,
                "start_index": 0,
                "end_index": BATCH_SIZE,
            },
            "checkpoint": {
                "version": 1,
                "next_index": BATCH_SIZE,
                "deleted_count": BATCH_SIZE,
                "preserved_count": 0,
            },
        }

    deps["get_task"] = get_task
    result = handle_cleanup_batch(
        {
            "snapshot_task_id": 3, "previous_task_id": 2,
            "batch_index": 1, "start_index": BATCH_SIZE, "end_index": BATCH_SIZE + 1,
        },
        None,
        **deps,
    )

    assert result["deleted_count"] == 1
    assert deleted == ["repos/owner/repo/actions/runs/6"]

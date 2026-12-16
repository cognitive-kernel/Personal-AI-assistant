from __future__ import annotations

import subprocess

from fastapi import HTTPException

from engineering_module.application.cleanup_tasks import handle_cleanup_task


def _deps(*, pages, verify, command=None):
    checkpoints = []
    calls = []

    def api(_gh, path, **_kwargs):
        calls.append(("api", path))
        return pages[path]

    def save(value):
        checkpoints.append(dict(value))
        return {"status": "running"}

    def run(command_args, **_kwargs):
        calls.append(("delete", command_args[-1]))
        return command or subprocess.CompletedProcess(command_args, 0, "", "")

    def idle(_gh, *, github_api_json):
        calls.append(("idle", None))

    return {
        "authenticated_gh": lambda: "gh",
        "github_api_json": api,
        "verified_workflow_run": verify,
        "run_command": run,
        "repository": lambda: "owner/repo",
        "workflow": "autonomous-codex-engineering.yml",
        "require_all_remote_runs_idle": idle,
        "save_checkpoint": save,
    }, checkpoints, calls


def test_cleanup_task_snapshots_then_deletes_and_persists_cursor():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [
                {"id": 11, "status": "completed"},
                {"id": 12, "status": "queued"},
            ],
        },
    }
    verified = []

    def verify(_gh, run_id):
        verified.append(run_id)
        return {"id": run_id, "status": "completed"}

    deps, checkpoints, calls = _deps(pages=pages, verify=verify)
    result = handle_cleanup_task({"confirm": True}, None, **deps)

    assert result == {
        "deleted_count": 1,
        "preserved_count": 1,
        "total_count": 2,
        "status": "completed",
    }
    assert verified == [11]
    assert [item[0] for item in calls].count("delete") == 1
    assert checkpoints[-1]["phase"] == "complete"
    assert checkpoints[-1]["next_index"] == 1


def test_cleanup_task_restart_after_delete_before_checkpoint_is_idempotent():
    state = {
        "version": 1,
        "phase": "delete",
        "page": 2,
        "total_count": 1,
        "run_ids": [77],
        "seen_ids": [77],
        "next_index": 0,
        "deleted_count": 0,
        "preserved_count": 0,
    }

    def verify(_gh, _run_id):
        raise HTTPException(status_code=404, detail="already deleted")

    deps, checkpoints, calls = _deps(pages={}, verify=verify)
    result = handle_cleanup_task({"confirm": True}, state, **deps)

    assert result["deleted_count"] == 1
    assert result["preserved_count"] == 0
    assert not any(item[0] == "delete" for item in calls)
    assert checkpoints[-1]["phase"] == "complete"


def test_cleanup_task_rejects_incomplete_history_page_before_deletion():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 2,
            "workflow_runs": [{"id": 1, "status": "completed"}],
        },
    }
    deps, _checkpoints, calls = _deps(
        pages=pages,
        verify=lambda *_args: {"id": 1, "status": "completed"},
    )
    try:
        handle_cleanup_task({"confirm": True}, None, **deps)
    except HTTPException as exc:
        assert exc.status_code == 502
    else:
        raise AssertionError("Incomplete history page must be rejected.")
    assert not any(item[0] == "delete" for item in calls)


def test_cleanup_task_requires_explicit_confirmation():
    deps, _checkpoints, calls = _deps(pages={}, verify=lambda *_args: None)
    try:
        handle_cleanup_task({"confirm": False}, None, **deps)
    except ValueError as exc:
        assert "confirmation" in str(exc)
    else:
        raise AssertionError("Missing confirmation must be rejected.")
    assert calls == []

from __future__ import annotations

import json
import subprocess

import pytest
from fastapi import HTTPException

from engineering_module.adapters.github import github_api_json
from engineering_module.application.run_operations import delete_completed_runs


def _dependencies(*, pages, verified=None, idle=None, command_results=None):
    calls = []
    api_calls = []
    verified_ids = []
    deleted_ids = []
    command_results = command_results or {}

    def api(_gh, path, **_kwargs):
        api_calls.append(path)
        if path in pages:
            return pages[path]
        raise AssertionError(f"Unexpected GitHub API path: {path}")

    def verify(_gh, run_id):
        verified_ids.append(run_id)
        return (verified or {}).get(run_id, {"id": run_id, "status": "completed"})

    def run(command, **_kwargs):
        calls.append(command)
        if "--method" in command:
            run_id = int(command[-1].rsplit("/", 1)[-1])
            deleted_ids.append(run_id)
            return subprocess.CompletedProcess(command, command_results.get(run_id, 0), "", "")
        raise AssertionError(f"Unexpected command: {command}")

    def require_idle(_gh, *, github_api_json):
        calls.append(["idle-check"])
        if idle:
            raise idle

    return {
        "confirm": True,
        "_authenticated_gh": lambda: "gh",
        "_github_api_json": api,
        "_verified_workflow_run": verify,
        "_run": run,
        "_repository": lambda: "owner/repo",
        "_workflow": "autonomous-codex-engineering.yml",
        "_require_all_remote_runs_idle": require_idle,
    }, calls, api_calls, verified_ids, deleted_ids


def test_bulk_delete_requires_explicit_confirmation_before_authentication():
    with pytest.raises(HTTPException) as error:
        delete_completed_runs(
            confirm=False,
            _authenticated_gh=lambda: pytest.fail("Must not authenticate without confirmation"),
            _github_api_json=lambda *_args, **_kwargs: pytest.fail("Must not query GitHub"),
            _verified_workflow_run=lambda *_args: None,
            _run=lambda *_args, **_kwargs: None,
            _repository=lambda: "owner/repo",
            _workflow="autonomous-codex-engineering.yml",
            _require_all_remote_runs_idle=lambda *_args, **_kwargs: None,
        )
    assert error.value.status_code == 422


def test_bulk_delete_paginates_verifies_and_deletes_only_completed_runs():
    first = [
        {"id": run_id, "status": "completed" if run_id == 1 else "queued"}
        for run_id in range(1, 101)
    ]
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 101, "workflow_runs": first,
        },
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=2": {
            "total_count": 101, "workflow_runs": [{"id": 101, "status": "completed"}],
        },
    }
    deps, calls, api_calls, verified_ids, deleted_ids = _dependencies(pages=pages)

    result = delete_completed_runs(**deps)

    assert api_calls == list(pages)
    assert verified_ids == [1, 101, 1, 101]
    assert deleted_ids == [1, 101]
    assert calls[0] == ["idle-check"]
    assert result["deleted_count"] == 2
    assert result["preserved_count"] == 99


def test_bulk_delete_stops_when_an_active_workflow_exists():
    deps, calls, api_calls, _verified_ids, deleted_ids = _dependencies(
        pages={},
        idle=HTTPException(status_code=409, detail="active run"),
    )
    with pytest.raises(HTTPException) as error:
        delete_completed_runs(**deps)
    assert error.value.status_code == 409
    assert api_calls == []
    assert deleted_ids == []


def test_bulk_delete_validates_all_pages_before_any_delete():
    pages = {
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1": {
            "total_count": 101, "workflow_runs": [{"id": 1, "status": "completed"}],
        },
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=2": {
            "total_count": 100, "workflow_runs": [],
        },
    }
    deps, _calls, _api_calls, _verified_ids, deleted_ids = _dependencies(pages=pages)
    with pytest.raises(HTTPException) as error:
        delete_completed_runs(**deps)
    assert error.value.status_code == 409
    assert deleted_ids == []


def test_github_adapter_accepts_only_bounded_canonical_history_pages():
    commands = []

    def run(command, **_kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, json.dumps({"total_count": 0, "workflow_runs": []}), "")

    github_api_json(
        "gh",
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=2",
        run_command=run,
        repository="owner/repo",
    )
    assert commands == [[
        "gh", "api",
        "repos/owner/repo/actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=2",
    ]]

    with pytest.raises(HTTPException) as error:
        github_api_json(
            "gh",
            "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=101",
            run_command=run,
            repository="owner/repo",
        )
    assert error.value.status_code == 422

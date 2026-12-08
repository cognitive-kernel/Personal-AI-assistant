from __future__ import annotations

import subprocess

import pytest
from fastapi import HTTPException

from app import autonomous_engineering_bulk_cleanup as bulk
from app import autonomous_engineering_github as github


class Background:
    def __init__(self):
        self.tasks = []

    def add_task(self, fn, *args, **kwargs):
        self.tasks.append((fn, args, kwargs))


def test_cleanup_pages_through_all_runs_and_deletes_only_completed_agent_runs(monkeypatch):
    monkeypatch.setattr(bulk, "_CLEANUP_STATE", {})
    background = Background()
    first_page = [
        {"id": 10, "status": "completed", "path": bulk._WORKFLOW_PATH + "@refs/heads/main"},
        {"id": 11, "status": "in_progress", "path": bulk._WORKFLOW_PATH + "@refs/heads/main"},
        {"id": 12, "status": "completed", "path": ".github/workflows/other.yml@refs/heads/main"},
    ] + [
        {"id": 1000 + index, "status": "in_progress", "path": bulk._WORKFLOW_PATH + "@refs/heads/main"}
        for index in range(97)
    ]
    calls = []
    def api(_gh, path, timeout=20):
        calls.append(path)
        page = int(path.rsplit("page=", 1)[1])
        if len(calls) == 1:
            return {"workflow_runs": first_page}
        if len(calls) == 2:
            return {"workflow_runs": [
                {"id": 13, "status": "completed", "path": bulk._WORKFLOW_PATH + "@refs/heads/main"},
            ]}
        return {"workflow_runs": []}
    deleted = []
    def run(command, timeout=20):
        deleted.append(command[-1])
        return subprocess.CompletedProcess(command, 0, "", "")
    verified = lambda _gh, run_id: {"id": run_id, "status": "completed"}
    started = bulk.start_cleanup(
        background, gh="gh", github_api_json=api, run_command=run,
        repository="owner/repo", verified_workflow_run=verified,
    )
    fn, args, kwargs = background.tasks[0]
    fn(*args, **kwargs)
    state = bulk.get_cleanup_status(started["job_id"])
    assert calls == [
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1",
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=2",
        "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1",
    ]
    assert [path.rsplit("/", 1)[1] for path in deleted] == ["10", "13"]
    assert state["status"] == "completed"
    assert state["verified"] == 2
    assert state["scanned"] == 101


def test_cleanup_rechecks_each_run_and_never_deletes_run_that_became_active(monkeypatch):
    monkeypatch.setattr(bulk, "_CLEANUP_STATE", {})
    background = Background()
    deleted = []
    api = lambda *_args, **_kwargs: {"workflow_runs": [
        {"id": 20, "status": "completed", "path": bulk._WORKFLOW_PATH},
    ]}
    def verify(_gh, run_id):
        return {"id": run_id, "status": "in_progress"}
    def run(command, **kwargs):
        deleted.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")
    started = bulk.start_cleanup(
        background, gh="gh", github_api_json=api, run_command=run,
        repository="owner/repo", verified_workflow_run=verify,
    )
    fn, args, kwargs = background.tasks[0]
    fn(*args, **kwargs)
    state = bulk.get_cleanup_status(started["job_id"])
    assert deleted == []
    assert state["skipped"] == 1
    assert state["verified"] == 0
    assert state["status"] == "completed"


def test_cleanup_job_is_singleton_and_rejects_second_request(monkeypatch):
    monkeypatch.setattr(bulk, "_CLEANUP_STATE", {})
    background = Background()
    args = dict(
        gh="gh", github_api_json=lambda *_a, **_k: {"workflow_runs": []},
        run_command=lambda *_a, **_k: None, repository="owner/repo",
        verified_workflow_run=lambda *_a: {},
    )
    bulk.start_cleanup(background, **args)
    with pytest.raises(HTTPException) as error:
        bulk.start_cleanup(background, **args)
    assert error.value.status_code == 409


def test_github_api_adapter_allows_only_bounded_run_history_pages(monkeypatch):
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, '{"workflow_runs":[]}', "")
    for page in (1, 12, 1000):
        github.github_api_json(
            "gh", f"actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page={page}",
            timeout=20, run_command=run, repository="owner/repo",
        )
    assert [call[-1].rsplit("page=", 1)[1] for call in calls] == ["1", "12", "1000"]
    with pytest.raises(HTTPException) as invalid:
        github.github_api_json(
            "gh", "actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page=1001",
            timeout=20, run_command=run, repository="owner/repo",
        )
    assert invalid.value.status_code == 422
    assert len(calls) == 3

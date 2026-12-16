from __future__ import annotations

import json
import subprocess

import pytest
from fastapi import HTTPException

from engineering_module.adapters.github import github_api_json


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

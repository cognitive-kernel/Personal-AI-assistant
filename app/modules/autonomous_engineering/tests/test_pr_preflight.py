import json
from types import SimpleNamespace

import pytest

from engineering_module.pr_preflight import PreflightError, has_open_autonomous_pr


def _runner(payload, returncode=0):
    return lambda *_args, **_kwargs: SimpleNamespace(
        returncode=returncode, stdout=json.dumps(payload), stderr=""
    )


def test_detects_only_controller_owned_open_pull_requests():
    repo = "owner/repo"
    result = has_open_autonomous_pr(
        "gh",
        repository=repo,
        run_command=_runner([{
            "state": "open",
            "user": {"login": "github-actions[bot]"},
            "head": {"ref": "codex/local-engineering-1", "repo": {"full_name": repo}},
            "base": {"ref": "main"},
        }]),
    )
    assert result is True


@pytest.mark.parametrize(("payload", "returncode", "status"), [
    ([], 1, 503),
    ("not-json", 0, 502),
    ([{"user": []}], 0, 502),
])
def test_unverifiable_state_fails_closed(payload, returncode, status):
    runner = (
        lambda *_args, **_kwargs: SimpleNamespace(returncode=0, stdout=payload)
        if payload == "not-json"
        else _runner(payload, returncode)
    )
    with pytest.raises(PreflightError) as error:
        has_open_autonomous_pr("gh", repository="owner/repo", run_command=runner)
    assert error.value.status_code == status

import pytest

from engineering_module.run_history import (
    RunHistoryError, cached_run_diagnostics, verified_workflow_run, workflow_runs,
)


def test_workflow_history_uses_injected_transport_and_diagnostic_cache():
    data = {"workflow_runs": [{
        "id": 10, "status": "completed", "conclusion": "failure",
        "path": ".github/workflows/engineering.yml",
    }]}
    result = workflow_runs(
        "gh", workflow="engineering.yml",
        github_api_json=lambda *_args, **_kwargs: data,
        cached_diagnostics=lambda _run_id: {"diagnostics": [{"summary": "failed"}]},
    )
    assert result[0]["id"] == 10
    assert result[0]["failure_summary"] == "failed"


def test_invalid_workflow_history_fails_closed():
    with pytest.raises(RunHistoryError) as error:
        workflow_runs(
            "gh", workflow="engineering.yml",
            github_api_json=lambda *_args, **_kwargs: {},
            cached_diagnostics=lambda _run_id: None,
        )
    assert error.value.status_code == 502


def test_verified_workflow_run_checks_identity_and_path():
    with pytest.raises(RunHistoryError) as error:
        verified_workflow_run(
            "gh", 10, workflow="engineering.yml",
            github_api_json=lambda *_args, **_kwargs: {
                "id": 11, "path": ".github/workflows/other.yml",
            },
        )
    assert error.value.status_code == 404


def test_diagnostics_cache_is_bounded_by_injected_store():
    cache = {}
    calls = []
    reader = lambda run_id: calls.append(run_id) or {"id": run_id}
    assert cached_run_diagnostics(1, read_diagnostics=reader, cache=cache) == {"id": 1}
    assert cached_run_diagnostics(1, read_diagnostics=reader, cache=cache) == {"id": 1}
    assert calls == [1]

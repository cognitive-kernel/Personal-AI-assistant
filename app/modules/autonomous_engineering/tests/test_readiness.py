from engineering_module.readiness import build_status_payload


def test_readiness_projection_is_standalone_and_injected():
    payload = build_status_payload(
        github={"authenticated": True, "runs_available": True, "recent_runs": []},
        github_settings={"interval_hours": 4, "paused": False},
        codex={"installed": True},
        runner={"running": True},
        ollama={
            "online": True, "model_installed": True, "model_selectable": True,
            "model_metadata_available": True, "model_context_supported": True,
            "model_tools_metadata_available": True, "model_supports_tools": True,
        },
        pending_work={"available": True},
        progress_storage=True,
        model="local-model",
        repository="owner/repo",
        workflow="workflow.yml",
        platform_name="linux",
        timed_out=[],
        errors=[],
        unavailable=[],
        default_interval_hours=6,
        is_codex_context_variant=lambda _model: False,
    )
    assert payload["ready"] is True
    assert payload["can_dispatch"] is True
    assert payload["repository"] == "owner/repo"


def test_readiness_projection_fails_closed_when_required_probe_is_missing():
    payload = build_status_payload(
        github={"authenticated": False, "runs_available": False},
        github_settings={},
        codex={"installed": False},
        runner={"running": False},
        ollama={"online": False, "model_installed": False},
        pending_work={"available": False},
        progress_storage=False,
        model="",
        repository="",
        workflow="",
        platform_name="unknown",
        timed_out=[],
        errors=[],
        unavailable=[],
        default_interval_hours=6,
        is_codex_context_variant=lambda _model: False,
    )
    assert payload["ready"] is False
    assert payload["can_dispatch"] is False

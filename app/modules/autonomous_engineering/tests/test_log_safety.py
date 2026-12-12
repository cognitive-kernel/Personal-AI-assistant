from engineering_module.run_log_safety import sanitize_workflow_log, workflow_failure_summary


def test_log_sanitizer_redacts_common_credentials_and_bounds_output():
    value = "Authorization: Bearer secret-token\napi_key=super-secret\ngh[p]_" + "A" * 25
    cleaned = sanitize_workflow_log(value, max_chars=30)
    assert "secret-token" not in cleaned
    assert "super-secret" not in cleaned
    assert len(cleaned) <= 100


def test_failure_summary_prefers_controller_root_cause():
    summary = workflow_failure_summary(
        "Autonomous engineering cycle failed: lease expired\nProcess completed with exit code 1",
        [{"name": "job"}],
    )
    assert summary == "lease expired"


def test_failure_summary_falls_back_to_failed_job():
    assert workflow_failure_summary("", [{"name": "Tests", "failed_steps": [{"name": "unit"}]}]) == "Tests failed at unit"

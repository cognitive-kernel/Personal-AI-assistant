from engineering_module.progress_projection import enrich_progress_payload


def test_active_workflow_step_projects_running_activity():
    current = {"status": "queued", "activity": "waiting"}
    jobs = [{"name": "codex", "status": "in_progress", "steps": [
        {"name": "Build", "status": "in_progress"}
    ]}]
    result = enrich_progress_payload(current, jobs)
    assert result["status"] == "running"
    assert result["activity"] == "Build"
    assert current["status"] == "queued"


def test_failed_job_projects_failure_without_mutating_input():
    current = {"status": "running"}
    result = enrich_progress_payload(current, [
        {"name": "tests", "status": "completed", "conclusion": "failure"}
    ])
    assert result["status"] == "failed"
    assert current == {"status": "running"}

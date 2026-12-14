from engineering_module.run_diagnostics import select_run_failure


def test_selects_latest_diagnostic_by_default():
    latest = {"category": "provider_error", "summary": "provider unavailable"}
    assert select_run_failure({"diagnostics": [{"category": "older"}, latest]}) is latest


def test_prefers_local_verification_failure_over_legacy_blocked_report():
    verification = {
        "category": "verification_failed",
        "stage": "local_tests",
        "task": "task-1",
        "run_attempt": 2,
        "summary": "unit tests failed",
    }
    blocked = {
        "category": "invalid_blocked_report",
        "task": "task-1",
        "run_attempt": 2,
        "summary": "blocked report rejected",
    }
    assert select_run_failure({"diagnostics": [verification, blocked]}) is verification


def test_preserves_blocked_report_when_concrete_evidence_is_present():
    blocked = {
        "category": "task_blocked",
        "detail": "Evidence: runner output confirms failure",
        "task": "task-1",
        "run_attempt": 2,
    }
    assert select_run_failure({"diagnostics": [blocked]}) is blocked

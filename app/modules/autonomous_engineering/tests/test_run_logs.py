from engineering_module.run_logs import build_run_logs_payload


def test_run_log_payload_uses_injected_log_safety_ports():
    result = build_run_logs_payload(
        run={"id": 12, "status": "completed", "conclusion": "failure"},
        jobs=[{"name": "tests", "status": "completed", "conclusion": "failure",
               "steps": [{"name": "unit", "conclusion": "failure"}]}],
        raw_log="secret log",
        diagnostic=None,
        max_log_chars=100,
        sanitize_log=lambda value: value.replace("secret", "[redacted]"),
        failure_summary=lambda _raw, _failures: "tests failed",
    )
    assert result["logs"] == "[redacted] log"
    assert result["error_summary"] == "tests failed"
    assert result["failures"][0]["failed_steps"][0]["name"] == "unit"

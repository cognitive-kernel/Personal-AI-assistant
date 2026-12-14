"""Choose the display diagnosis for an Engineering run from its retained evidence."""

from __future__ import annotations

from typing import Any


def select_run_failure(diagnostic: dict[str, Any] | None) -> dict[str, Any] | None:
    entries = diagnostic.get("diagnostics", []) if diagnostic else []
    if not entries:
        return None

    latest = entries[-1]
    category = latest.get("category")
    if category not in {"invalid_blocked_report", "task_blocked"}:
        return latest
    if category == "task_blocked" and any(
        line.strip().casefold().startswith("evidence:") and line.partition(":")[2].strip()
        for line in str(latest.get("detail") or "").splitlines()
    ):
        return latest

    # Legacy model prose and report-validation failures can mask the concrete
    # verification error that caused the same task to be retried.
    task = latest.get("task")
    run_attempt = latest.get("run_attempt")
    if task is None or not run_attempt:
        return latest
    return next(
        (
            entry
            for entry in reversed(entries[:-1])
            if entry.get("category") == "verification_failed"
            and entry.get("stage") == "local_tests"
            and entry.get("task") == task
            and entry.get("run_attempt") == run_attempt
            and entry.get("summary")
        ),
        latest,
    )

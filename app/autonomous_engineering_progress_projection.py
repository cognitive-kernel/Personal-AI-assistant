"""Pure GitHub workflow-job to dashboard progress projection."""

from __future__ import annotations

from typing import Any


def enrich_progress_payload(
    current: dict[str, Any],
    jobs: list[Any],
) -> dict[str, Any]:
    """Project verified GitHub jobs onto a copy of the current progress payload."""
    updated = dict(current)
    active_job = next(
        (job for job in jobs if isinstance(job, dict) and job.get("status") == "in_progress"),
        None,
    )
    failed_job = next(
        (
            job for job in jobs
            if isinstance(job, dict)
            and job.get("conclusion") in {"failure", "timed_out", "cancelled", "action_required"}
        ),
        None,
    )
    queued_job = next(
        (
            job for job in jobs
            if isinstance(job, dict) and job.get("status") == "queued" and job.get("name") == "codex"
        ),
        None,
    )
    if active_job:
        name = str(active_job.get("name", ""))
        steps = active_job.get("steps", [])
        steps = steps if isinstance(steps, list) else []
        active_step = next(
            (step for step in steps if isinstance(step, dict) and step.get("status") == "in_progress"),
            None,
        )
        step_name = str(active_step.get("name", "در حال اجرای مرحله")) if active_step else "در انتظار مرحلهٔ بعد"
        updated["activity"] = step_name[:180]
        updated["status"] = "running"
        if name == "codex":
            updated.setdefault("phase", "coding")
            updated.setdefault("phase_label", "اجرای چرخهٔ مهندسی")
    elif failed_job:
        updated.update({
            "status": "failed",
            "phase_label": "چرخه با خطا پایان یافت",
            "activity": str(failed_job.get("name", "مرحلهٔ ناموفق")) + ": " + str(failed_job.get("conclusion", "failed")),
        })
    elif queued_job:
        updated.update({
            "phase": "queued",
            "phase_label": "در انتظار Runner خودمیزبان",
            "activity": "چرخه در صف اجرا قرار دارد",
            "status": "queued",
        })
    elif jobs and all(
        isinstance(job, dict) and job.get("status") == "completed"
        for job in jobs
    ):
        conclusions = {job.get("conclusion") for job in jobs if isinstance(job, dict)}
        if conclusions.issubset({"success", "skipped", "neutral"}):
            codex = next((job for job in jobs if job.get("name") == "codex"), {})
            steps = codex.get("steps")
            outcomes = {
                step.get("name"): step.get("conclusion")
                for step in (steps if isinstance(steps, list) else [])
                if isinstance(step, dict) and isinstance(step.get("name"), str)
            }
            if outcomes.get("Clear saved Engineering tasks from the active queue") == "success":
                updated.update(status="completed", phase="queue_cleared", phase_label="صف کارها پاک شد",
                               activity="پاک‌سازی صف انجام شد. این اجرا وظیفهٔ کدنویسی نداشت.", percent=None, plan_percent=None, plan_total=0, plan_completed=0)
                return updated
            if (codex.get("conclusion") != "success" or
                outcomes.get("Execute one isolated task, validate, and publish for owner review") == "skipped"):
                updated.update(status="skipped", phase="skipped", phase_label="وظیفهٔ مهندسی اجرا نشد",
                               activity="مرحلهٔ کدنویسی و آزمون‌های وظیفه در این اجرا انجام نشدند.", percent=None, plan_percent=None, plan_total=0, plan_completed=0)
                return updated
            updated.update({
                "status": "completed",
                "phase": "complete",
                "phase_label": "چرخهٔ مهندسی کامل شد",
                "activity": "تمام مراحل Workflow با موفقیت پایان یافتند",
                "percent": 100,
            })
    return updated

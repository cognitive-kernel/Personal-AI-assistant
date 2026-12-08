"""Asynchronous, verified bulk cleanup of completed engineering workflow runs."""
from __future__ import annotations

import threading
import uuid
from typing import Any, Callable

from fastapi import HTTPException

_CLEANUP_GUARD = threading.Lock()
_CLEANUP_STATE: dict[str, dict[str, Any]] = {}
_MAX_CLEANUP_STATE = 32
_WORKFLOW_PATH = ".github/workflows/autonomous-codex-engineering.yml"


def _snapshot(job: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in job.items() if not key.startswith("_")}


def start_cleanup(background_tasks, *, gh: str, github_api_json: Callable[..., dict[str, Any]],
                  run_command: Callable[..., Any], repository: str,
                  verified_workflow_run: Callable[[str, int], dict[str, Any]]) -> dict[str, Any]:
    """Queue one cleanup job; the HTTP request never waits for GitHub deletions."""
    job_id = uuid.uuid4().hex
    job = {
        "job_id": job_id, "status": "queued", "phase": "queued",
        "scanned": 0, "eligible": 0, "deleted": 0, "failed": 0,
        "skipped": 0, "verified": 0, "message": "درخواست پاک‌سازی ثبت شد.",
        "errors": [], "_deleted_ids": [], "created_at": __import__("time").time(),
    }
    with _CLEANUP_GUARD:
        active = next((item for item in _CLEANUP_STATE.values() if item["status"] in {"queued", "running"}), None)
        if active:
            raise HTTPException(status_code=409, detail="یک عملیات پاک‌سازی سوابق در حال اجراست.")
        _CLEANUP_STATE[job_id] = job
        for old_id, old in list(_CLEANUP_STATE.items()):
            if len(_CLEANUP_STATE) <= _MAX_CLEANUP_STATE:
                break
            if old["status"] in {"completed", "partial", "failed"}:
                _CLEANUP_STATE.pop(old_id, None)
    background_tasks.add_task(
        execute_cleanup, job_id, gh=gh, github_api_json=github_api_json,
        run_command=run_command, repository=repository,
        verified_workflow_run=verified_workflow_run,
    )
    return {"job_id": job_id, "status": "queued", "message": job["message"]}


def get_cleanup_status(job_id: str) -> dict[str, Any] | None:
    with _CLEANUP_GUARD:
        job = _CLEANUP_STATE.get(job_id)
        return _snapshot(job) if job else None


def _update(job_id: str, **values: Any) -> None:
    with _CLEANUP_GUARD:
        job = _CLEANUP_STATE.get(job_id)
        if job is not None:
            job.update(values)


def _all_workflow_runs(gh: str, github_api_json: Callable[..., dict[str, Any]]) -> list[dict[str, Any]]:
    all_runs: list[dict[str, Any]] = []
    page = 1
    while True:
        data = github_api_json(
            gh,
            f"actions/workflows/autonomous-codex-engineering.yml/runs?per_page=100&page={page}",
            timeout=20,
        )
        runs = data.get("workflow_runs")
        if not isinstance(runs, list):
            raise HTTPException(status_code=502, detail="فهرست صفحه‌بندی‌شدهٔ اجراهای GitHub معتبر نیست.")
        all_runs.extend(item for item in runs if isinstance(item, dict))
        if len(runs) < 100:
            break
        page += 1
        if page > 1000:
            raise HTTPException(status_code=502, detail="تعداد صفحات تاریخچه از حد ایمن بیشتر است.")
    return all_runs


def execute_cleanup(job_id: str, *, gh: str, github_api_json: Callable[..., dict[str, Any]],
                    run_command: Callable[..., Any], repository: str,
                    verified_workflow_run: Callable[[str, int], dict[str, Any]]) -> None:
    """Delete only re-verified completed runs belonging to the one trusted workflow."""
    _update(job_id, status="running", phase="scanning", message="در حال دریافت تمام صفحات تاریخچه از GitHub…")
    try:
        runs = _all_workflow_runs(gh, github_api_json)
        _update(job_id, scanned=len(runs), phase="deleting",
                message="تاریخچه دریافت شد؛ در حال بررسی و حذف اجراهای پایان‌یافته…")
        candidates = [
            item for item in runs
            if item.get("status") == "completed"
            and str(item.get("path") or "").split("@", 1)[0] == _WORKFLOW_PATH
            and type(item.get("id")) is int and item["id"] > 0
        ]
        _update(job_id, eligible=len(candidates))
        for item in candidates:
            run_id = item["id"]
            try:
                verified = verified_workflow_run(gh, run_id)
                if verified.get("status") != "completed":
                    with _CLEANUP_GUARD:
                        _CLEANUP_STATE[job_id]["skipped"] += 1
                    continue
                result = run_command(
                    [gh, "api", "--method", "DELETE",
                     f"repos/{repository}/actions/runs/{run_id}"],
                    timeout=20,
                )
                if not result or result.returncode != 0:
                    raise RuntimeError("GitHub حذف را تأیید نکرد.")
                with _CLEANUP_GUARD:
                    _CLEANUP_STATE[job_id]["deleted"] += 1
                    _CLEANUP_STATE[job_id]["_deleted_ids"].append(run_id)
            except Exception as exc:
                with _CLEANUP_GUARD:
                    _CLEANUP_STATE[job_id]["failed"] += 1
                    if len(_CLEANUP_STATE[job_id]["errors"]) < 20:
                        _CLEANUP_STATE[job_id]["errors"].append({"run_id": run_id, "error": str(exc)[:300]})
        _update(job_id, phase="verifying", message="در حال بازخوانی GitHub برای تأیید نتیجهٔ حذف…")
        remaining = _all_workflow_runs(gh, github_api_json)
        remaining_ids: set[int] = set()
        for item in remaining:
            run_id = item.get("id")
            if (
                item.get("status") != "completed"
                or str(item.get("path") or "").split("@", 1)[0] != _WORKFLOW_PATH
                or type(run_id) is not int
            ):
                continue
            try:
                current = verified_workflow_run(gh, run_id)
                if current.get("status") == "completed":
                    remaining_ids.add(run_id)
            except Exception:
                # An unverified run must be treated as remaining, never as deleted.
                remaining_ids.add(run_id)
        with _CLEANUP_GUARD:
            job = _CLEANUP_STATE[job_id]
            deleted_ids = set(job["_deleted_ids"])
            job["verified"] = len(deleted_ids - remaining_ids)
            job["remaining"] = len(remaining_ids)
            job["status"] = "completed" if not remaining_ids and not job["failed"] else "partial"
            job["phase"] = "completed" if job["status"] == "completed" else "partial"
            job["message"] = (
                f"تأیید شد: {job['verified']} اجرای پایان‌یافته حذف شد."
                if job["status"] == "completed"
                else f"پاک‌سازی کامل نشد؛ {len(remaining_ids)} اجرا باقی مانده یا حذف برخی اجراها ناموفق بوده است."
            )
    except Exception as exc:
        _update(job_id, status="failed", phase="failed",
                message="پاک‌سازی کامل نشد؛ وضعیت حذف‌ها باید دوباره بررسی شود.",
                fatal_error=str(exc)[:500])

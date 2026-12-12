"""Application service for verified GitHub workflow log and deletion operations."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import HTTPException
from . import run_logs as _run_logs_backend

_STATUS_LOGGER = logging.getLogger(__name__)

def run_logs(run_id: int, *, _authenticated_gh, _verified_workflow_run, _github_api_json, _run, _repository, _read_run_diagnostics, _MAX_DASHBOARD_LOG_CHARS, _sanitize_workflow_log, _workflow_failure_summary) -> dict[str, Any]:
    gh = _authenticated_gh()
    run = _verified_workflow_run(gh, run_id)
    trusted_run_id = int(run["id"])
    jobs_data = _github_api_json(gh, f"actions/runs/{trusted_run_id}/jobs?per_page=100", timeout=20)
    jobs = jobs_data.get("jobs")
    if not isinstance(jobs, list):
        jobs = []
    logs_result = _run(
        [gh, "run", "view", str(trusted_run_id), "--log", "--repo", _repository()],
        timeout=45,
    )
    raw_log = ""
    if logs_result and logs_result.returncode == 0:
        raw_log = logs_result.stdout or ""
    elif logs_result:
        raw_log = logs_result.stdout or logs_result.stderr or ""
    diagnostic = _read_run_diagnostics(trusted_run_id)
    return _run_logs_backend.build_run_logs_payload(
        run=run,
        jobs=jobs,
        raw_log=raw_log,
        diagnostic=diagnostic,
        max_log_chars=_MAX_DASHBOARD_LOG_CHARS,
        sanitize_log=_sanitize_workflow_log,
        failure_summary=_workflow_failure_summary,
    )

def delete_run(run_id: int, *, _authenticated_gh, _verified_workflow_run, _run, _repository) -> dict[str, Any]:
    gh = _authenticated_gh()
    run = _verified_workflow_run(gh, run_id)
    trusted_run_id = int(run["id"])
    if run.get("status") != "completed":
        raise HTTPException(status_code=409, detail="فقط اجرای پایان‌یافته قابل حذف است؛ اجرای فعال حفظ شد.")
    result = _run(
        [gh, "api", "--method", "DELETE", f"repos/{_repository()}/actions/runs/{trusted_run_id}"],
        timeout=20,
    )
    if not result or result.returncode != 0:
        _STATUS_LOGGER.warning(
            "GitHub run deletion failed; returncode=%s",
            result.returncode if result else None,
        )
        raise HTTPException(
            status_code=502,
            detail="حذف اجرای GitHub تأیید نشد؛ وضعیت سرویس را بازخوانی کنید.",
        )
    return {"deleted": True, "run_id": trusted_run_id, "message": "اجرای پایان‌یافته از تاریخچهٔ GitHub حذف شد."}


def delete_completed_runs(
    *,
    confirm: bool,
    _authenticated_gh,
    _github_api_json,
    _verified_workflow_run,
    _run,
    _repository,
    _workflow: str,
    _require_all_remote_runs_idle,
) -> dict[str, Any]:
    """Delete every completed run belonging to this workflow, failing closed."""
    if confirm is not True:
        raise HTTPException(status_code=422, detail="برای حذف گروهی سوابق، تأیید صریح لازم است.")

    gh = _authenticated_gh()
    _require_all_remote_runs_idle(gh, github_api_json=_github_api_json)

    first_page = _github_api_json(
        gh,
        f"actions/workflows/{_workflow}/runs?per_page=100&page=1",
        timeout=20,
    )
    total_count = first_page.get("total_count")
    first_runs = first_page.get("workflow_runs")
    if type(total_count) is not int or total_count < 0 or not isinstance(first_runs, list):
        raise HTTPException(status_code=502, detail="تاریخچهٔ کامل اجراهای Workflow قابل تأیید نیست.")
    page_count = max(1, (total_count + 99) // 100)
    if page_count > 100:
        raise HTTPException(status_code=413, detail="تعداد سوابق بیش از سقف امن پاک‌سازی گروهی است؛ تاریخچه را در چند نوبت پاک‌سازی کنید.")

    listed_runs = list(first_runs)
    for page in range(2, page_count + 1):
        data = _github_api_json(
            gh,
            f"actions/workflows/{_workflow}/runs?per_page=100&page={page}",
            timeout=20,
        )
        page_total = data.get("total_count")
        page_runs = data.get("workflow_runs")
        if page_total != total_count or not isinstance(page_runs, list):
            raise HTTPException(status_code=409, detail="تاریخچه هنگام خواندن تغییر کرده است؛ هیچ اجرایی حذف نشد.")
        listed_runs.extend(page_runs)

    if len(listed_runs) != total_count:
        raise HTTPException(status_code=502, detail="فهرست اجراها ناقص است؛ هیچ اجرایی حذف نشد.")

    # Verify every candidate before the first destructive request. This
    # prevents a malformed or foreign run record from causing partial cleanup.
    candidates: list[int] = []
    seen: set[int] = set()
    for item in listed_runs:
        if not isinstance(item, dict):
            raise HTTPException(status_code=502, detail="یکی از رکوردهای تاریخچه معتبر نیست؛ هیچ اجرایی حذف نشد.")
        run_id = item.get("id")
        if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id <= 0 or run_id in seen:
            raise HTTPException(status_code=502, detail="شناسهٔ یکی از اجراهای تاریخچه معتبر نیست؛ هیچ اجرایی حذف نشد.")
        seen.add(run_id)
        if item.get("status") != "completed":
            continue
        verified = _verified_workflow_run(gh, run_id)
        if int(verified["id"]) != run_id:
            raise HTTPException(status_code=409, detail="هویت یکی از اجراها تأیید نشد؛ هیچ اجرایی حذف نشد.")
        if verified.get("status") == "completed":
            candidates.append(run_id)

    # Recheck global activity and each candidate immediately before deletion;
    # a completed workflow may have been manually rerun while the inventory was read.
    _require_all_remote_runs_idle(gh, github_api_json=_github_api_json)
    deleted = 0
    for run_id in candidates:
        latest = _verified_workflow_run(gh, run_id)
        if latest.get("status") != "completed":
            continue
        result = _run(
            [gh, "api", "--method", "DELETE", f"repos/{_repository()}/actions/runs/{run_id}"],
            timeout=20,
        )
        if not result or result.returncode != 0:
            _STATUS_LOGGER.warning(
                "Bulk GitHub run deletion stopped; deleted=%s returncode=%s",
                deleted,
                result.returncode if result else None,
            )
            raise HTTPException(
                status_code=502,
                detail=f"پاک‌سازی پس از حذف {deleted} اجرا متوقف شد؛ سوابق باقی‌مانده را بازخوانی کنید.",
            )
        deleted += 1

    preserved = total_count - deleted
    return {
        "deleted": True,
        "deleted_count": deleted,
        "preserved_count": preserved,
        "message": f"{deleted} اجرای پایان‌یافته حذف شد؛ {preserved} رکورد غیرقابل‌حذف یا خارج از وضعیت پایان‌یافته حفظ شد.",
    }

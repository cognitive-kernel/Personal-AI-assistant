"""Restart-safe bulk cleanup of completed Autonomous Engineering workflow runs."""
from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException

TASK_TYPE = "autonomous_engineering.cleanup_runs"
MAX_HISTORY_RUNS = 10_000
MAX_CHECKPOINT_BYTES = 512 * 1024


def _validate_checkpoint(value: Any) -> dict[str, Any]:
    if value is None:
        return {
            "version": 1,
            "phase": "snapshot",
            "page": 1,
            "total_count": None,
            "run_ids": [],
            "seen_ids": [],
            "next_index": 0,
            "deleted_count": 0,
            "preserved_count": 0,
        }
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        raise ValueError("Cleanup checkpoint has an unsupported shape.")
    phase = value.get("phase")
    if phase not in {"snapshot", "delete", "complete"}:
        raise ValueError("Cleanup checkpoint phase is invalid.")
    run_ids = value.get("run_ids")
    seen_ids = value.get("seen_ids")
    if not isinstance(run_ids, list) or len(run_ids) > MAX_HISTORY_RUNS:
        raise ValueError("Cleanup checkpoint run inventory is invalid.")
    if not isinstance(seen_ids, list) or len(seen_ids) > MAX_HISTORY_RUNS:
        raise ValueError("Cleanup checkpoint seen-ID inventory is invalid.")
    if any(type(run_id) is not int or run_id < 1 for run_id in run_ids + seen_ids):
        raise ValueError("Cleanup checkpoint contains an invalid run ID.")
    if (
        len(set(seen_ids)) != len(seen_ids)
        or len(set(run_ids)) != len(run_ids)
        or not set(run_ids).issubset(seen_ids)
    ):
        raise ValueError("Cleanup checkpoint contains duplicate or inconsistent run IDs.")
    for key, minimum in (("page", 1), ("next_index", 0), ("deleted_count", 0), ("preserved_count", 0)):
        if type(value.get(key)) is not int or value[key] < minimum:
            raise ValueError(f"Cleanup checkpoint field {key} is invalid.")
    total = value.get("total_count")
    if total is not None and (type(total) is not int or not 0 <= total <= MAX_HISTORY_RUNS):
        raise ValueError("Cleanup checkpoint total_count is invalid.")
    if total is None:
        if phase != "snapshot" or value["page"] != 1 or seen_ids or run_ids:
            raise ValueError("Cleanup checkpoint is missing its initial snapshot metadata.")
    elif phase == "snapshot":
        if len(seen_ids) != min(total, (value["page"] - 1) * 100):
            raise ValueError("Cleanup snapshot cursor does not match its saved inventory.")
    elif len(seen_ids) != total:
        raise ValueError("Cleanup deletion checkpoint does not contain the complete snapshot.")
    if value["next_index"] > len(run_ids):
        raise ValueError("Cleanup checkpoint cursor exceeds its inventory.")
    if len(json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup checkpoint exceeds its safe size limit.")
    return dict(value)


def _save(state: dict[str, Any], save_checkpoint) -> dict[str, Any]:
    encoded = json.dumps(state, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup history is too large to checkpoint safely; no further deletions were attempted.")
    return save_checkpoint(state)


def handle_cleanup_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    authenticated_gh,
    github_api_json,
    verified_workflow_run,
    run_command,
    repository,
    workflow: str,
    require_all_remote_runs_idle,
    save_checkpoint,
) -> dict[str, Any]:
    """Snapshot candidates once, then delete with a durable cursor and idempotent retries."""
    if payload != {"confirm": True}:
        raise ValueError("Cleanup task requires explicit confirmation.")
    state = _validate_checkpoint(checkpoint)
    if state["phase"] == "complete":
        return {
            "deleted_count": state["deleted_count"],
            "preserved_count": state["preserved_count"],
            "total_count": state["total_count"],
            "status": "completed",
        }

    gh = authenticated_gh()
    if state["phase"] == "snapshot":
        require_all_remote_runs_idle(gh, github_api_json=github_api_json)
        while True:
            page = state["page"]
            data = github_api_json(
                gh,
                f"actions/workflows/{workflow}/runs?per_page=100&page={page}",
                timeout=20,
            )
            total = data.get("total_count")
            runs = data.get("workflow_runs")
            if type(total) is not int or not 0 <= total <= MAX_HISTORY_RUNS or not isinstance(runs, list):
                raise HTTPException(status_code=502, detail="تاریخچهٔ کامل اجراهای Workflow قابل تأیید نیست.")
            if state["total_count"] is None:
                state["total_count"] = total
            elif state["total_count"] != total:
                raise HTTPException(status_code=409, detail="تاریخچه هنگام تهیه snapshot تغییر کرده است؛ عملیات متوقف شد.")
            expected_pages = max(1, (total + 99) // 100)
            expected_items = min(100, max(0, total - ((page - 1) * 100)))
            if page > expected_pages or len(runs) != expected_items:
                raise HTTPException(status_code=502, detail="صفحه‌بندی تاریخچه ناقص یا نامعتبر است.")
            known = set(state["seen_ids"])
            for item in runs:
                if not isinstance(item, dict):
                    raise HTTPException(status_code=502, detail="رکورد تاریخچه معتبر نیست.")
                run_id = item.get("id")
                if type(run_id) is not int or run_id < 1 or run_id in known:
                    raise HTTPException(status_code=502, detail="شناسهٔ اجرا نامعتبر یا تکراری است.")
                known.add(run_id)
                state["seen_ids"].append(run_id)
                if item.get("status") == "completed":
                    state["run_ids"].append(run_id)
            state["page"] = page + 1
            if page >= expected_pages:
                if len(state["run_ids"]) > MAX_HISTORY_RUNS:
                    raise HTTPException(status_code=413, detail="تعداد اجراها از سقف امن پاک‌سازی بیشتر است.")
                state["phase"] = "delete"
                _save(state, save_checkpoint)
                break
            _save(state, save_checkpoint)

    if state["phase"] == "delete":
        require_all_remote_runs_idle(gh, github_api_json=github_api_json)
        while state["next_index"] < len(state["run_ids"]):
            run_id = state["run_ids"][state["next_index"]]
            try:
                latest = verified_workflow_run(gh, run_id)
            except HTTPException as exc:
                if exc.status_code == 404:
                    latest = None
                else:
                    raise
            if latest is None:
                state["deleted_count"] += 1
            elif latest.get("status") == "completed":
                result = run_command(
                    [gh, "api", "--method", "DELETE", f"repos/{repository()}/actions/runs/{run_id}"],
                    timeout=20,
                )
                if not result or result.returncode != 0:
                    # A lost response after a successful DELETE is an expected
                    # crash window. Re-read the canonical resource before retrying.
                    try:
                        verified_workflow_run(gh, run_id)
                    except HTTPException as exc:
                        if exc.status_code != 404:
                            raise HTTPException(status_code=502, detail="وضعیت حذف اجرا قابل تأیید نیست؛ عملیات با checkpoint قابل ادامه است.") from exc
                    else:
                        raise HTTPException(status_code=502, detail="حذف اجرا تأیید نشد؛ عملیات با checkpoint قابل ادامه است.")
                state["deleted_count"] += 1
            else:
                state["preserved_count"] += 1
            state["next_index"] += 1
            _save(state, save_checkpoint)
        state["phase"] = "complete"
        state["preserved_count"] += max(0, (state["total_count"] or 0) - len(state["run_ids"]))
        _save(state, save_checkpoint)

    return {
        "deleted_count": state["deleted_count"],
        "preserved_count": state["preserved_count"],
        "total_count": state["total_count"],
        "status": "completed",
    }

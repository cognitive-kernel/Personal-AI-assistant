"""Restart-safe bulk cleanup using a durable parent task and bounded child batches."""
from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException

TASK_TYPE = "autonomous_engineering.cleanup_runs"
BATCH_TASK_TYPE = "autonomous_engineering.cleanup_batch"
MAX_HISTORY_RUNS = 10_000
MAX_CHECKPOINT_BYTES = 512 * 1024
BATCH_SIZE = 50


def _validate_snapshot(value: Any) -> dict[str, Any]:
    if value is None:
        return {
            "version": 1,
            "phase": "snapshot",
            "page": 1,
            "total_count": None,
            "run_ids": [],
            "seen_ids": [],
        }
    if not isinstance(value, dict) or type(value.get("version")) is not int or value["version"] != 1:
        raise ValueError("Cleanup snapshot checkpoint has an unsupported shape.")
    phase = value.get("phase")
    if phase not in {"snapshot", "delete", "complete"}:
        raise ValueError("Cleanup snapshot checkpoint phase is invalid.")
    run_ids = value.get("run_ids")
    seen_ids = value.get("seen_ids")
    if not isinstance(run_ids, list) or len(run_ids) > MAX_HISTORY_RUNS:
        raise ValueError("Cleanup run inventory is invalid.")
    if not isinstance(seen_ids, list) or len(seen_ids) > MAX_HISTORY_RUNS:
        raise ValueError("Cleanup seen-ID inventory is invalid.")
    if any(type(run_id) is not int or run_id < 1 for run_id in run_ids + seen_ids):
        raise ValueError("Cleanup checkpoint contains an invalid run ID.")
    if phase == "complete" and run_ids:
        raise ValueError("Completed empty-snapshot checkpoint cannot contain deletion candidates.")
    if (
        len(set(seen_ids)) != len(seen_ids)
        or len(set(run_ids)) != len(run_ids)
        or not set(run_ids).issubset(seen_ids)
    ):
        raise ValueError("Cleanup checkpoint contains duplicate or inconsistent run IDs.")
    page = value.get("page")
    if type(page) is not int or not 1 <= page <= 101:
        raise ValueError("Cleanup checkpoint page is invalid.")
    total = value.get("total_count")
    if total is not None and (type(total) is not int or not 0 <= total <= MAX_HISTORY_RUNS):
        raise ValueError("Cleanup checkpoint total_count is invalid.")
    if total is None:
        if phase != "snapshot" or page != 1 or seen_ids or run_ids:
            raise ValueError("Cleanup checkpoint is missing its initial snapshot metadata.")
    elif phase == "snapshot":
        if len(seen_ids) != min(total, (page - 1) * 100):
            raise ValueError("Cleanup snapshot cursor does not match its saved inventory.")
    elif len(seen_ids) != total:
        raise ValueError("Cleanup dispatch checkpoint does not contain the complete snapshot.")
    if len(json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup snapshot checkpoint exceeds its safe size limit.")
    return dict(value)


def _save(value: dict[str, Any], save_checkpoint) -> dict[str, Any]:
    encoded = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup history is too large to checkpoint safely; no deletion tasks were queued.")
    return save_checkpoint(value)


def _create_child(
    *,
    parent_task_id: int,
    parent_worker_id: str,
    parent_lease_epoch: int,
    batch_index: int,
    run_count: int,
    create_managed_task,
    parent_task_type: str,
    parent_payload: dict[str, Any],
) -> dict[str, Any]:
    start = batch_index * BATCH_SIZE
    payload = {
        "parent_task_id": parent_task_id,
        "batch_index": batch_index,
        "start_index": start,
        "end_index": min(start + BATCH_SIZE, run_count),
    }
    return create_managed_task(
        BATCH_TASK_TYPE,
        payload,
        dedupe_key=f"autonomous-engineering:cleanup:{parent_task_id}:batch:{batch_index}",
        parent_context={
            "task_id": parent_task_id,
            "worker_id": parent_worker_id,
            "lease_epoch": parent_lease_epoch,
        },
        expected_task_type=parent_task_type,
        expected_payload=parent_payload,
        max_attempts=3,
    )


def handle_cleanup_task(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    authenticated_gh,
    github_api_json,
    workflow: str,
    require_all_remote_runs_idle,
    create_managed_task,
    save_checkpoint,
) -> dict[str, Any]:
    """Take a bounded immutable snapshot and enqueue the first idempotent child batch."""
    if payload != {"confirm": True}:
        raise ValueError("Cleanup task requires explicit confirmation.")
    state = _validate_snapshot(checkpoint)
    if state["phase"] == "complete":
        return {
            "status": "completed",
            "total_count": state["total_count"],
            "candidate_count": 0,
            "preserved_count": state["total_count"] or 0,
            "first_child_task_id": None,
            "batch_count": 0,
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
                state["phase"] = "delete"
                _save(state, save_checkpoint)
                break
            _save(state, save_checkpoint)

    run_ids = state["run_ids"]
    if not run_ids:
        state["phase"] = "complete"
        _save(state, save_checkpoint)
        return {
            "status": "completed",
            "total_count": state["total_count"],
            "candidate_count": 0,
            "preserved_count": state["total_count"] or 0,
            "first_child_task_id": None,
            "batch_count": 0,
        }

    first_child = _create_child(
        parent_task_id=task_id,
        parent_worker_id=worker_id,
        parent_lease_epoch=lease_epoch,
        batch_index=0,
        run_count=len(run_ids),
        create_managed_task=create_managed_task,
        parent_task_type=TASK_TYPE,
        parent_payload=payload,
    )
    return {
        "status": "scheduled",
        "total_count": state["total_count"],
        "candidate_count": len(run_ids),
        "preserved_count": (state["total_count"] or 0) - len(run_ids),
        "batch_count": (len(run_ids) + BATCH_SIZE - 1) // BATCH_SIZE,
        "first_child_task_id": first_child["id"],
    }


def _validate_batch_payload(payload: Any) -> tuple[int, int, int, int]:
    if not isinstance(payload, dict) or set(payload) != {
        "parent_task_id", "batch_index", "start_index", "end_index"
    }:
        raise ValueError("Cleanup batch payload has an invalid shape.")
    values = tuple(payload[key] for key in (
        "parent_task_id", "batch_index", "start_index", "end_index"
    ))
    if any(type(value) is not int for value in values):
        raise ValueError("Cleanup batch indices must be integers.")
    parent_id, batch_index, start, end = values
    if parent_id < 1 or batch_index < 0 or start != batch_index * BATCH_SIZE or end <= start or end > start + BATCH_SIZE:
        raise ValueError("Cleanup batch bounds are invalid.")
    return parent_id, batch_index, start, end


def _validate_batch_checkpoint(value: Any, batch_length: int) -> dict[str, int]:
    if value is None:
        return {"version": 1, "next_index": 0, "deleted_count": 0, "preserved_count": 0}
    if not isinstance(value, dict) or set(value) != {
        "version", "next_index", "deleted_count", "preserved_count"
    }:
        raise ValueError("Cleanup batch checkpoint has an invalid shape.")
    if any(type(value[key]) is not int for key in value):
        raise ValueError("Cleanup batch checkpoint values must be integers.")
    if (
        value["version"] != 1
        or not 0 <= value["next_index"] <= batch_length
        or value["deleted_count"] < 0
        or value["preserved_count"] < 0
        or value["deleted_count"] + value["preserved_count"] != value["next_index"]
    ):
        raise ValueError("Cleanup batch checkpoint is inconsistent.")
    return dict(value)


def handle_cleanup_batch(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    get_task,
    authenticated_gh,
    github_api_json,
    workflow: str,
    require_all_remote_runs_idle,
    verified_workflow_run,
    run_command,
    repository,
    create_managed_task,
    save_checkpoint,
) -> dict[str, Any]:
    """Delete one bounded slice and chain the next child with a stable dedupe key."""
    parent_id, batch_index, start, end = _validate_batch_payload(payload)
    parent = get_task(parent_id)
    if (
        not isinstance(parent, dict)
        or parent.get("task_type") != TASK_TYPE
        or parent.get("payload") != {"confirm": True}
        or not isinstance(parent.get("checkpoint"), dict)
    ):
        raise HTTPException(status_code=409, detail="Snapshot والد پاک‌سازی معتبر یا در دسترس نیست.")
    snapshot = _validate_snapshot(parent["checkpoint"])
    if snapshot["phase"] not in {"delete", "complete"}:
        raise HTTPException(status_code=409, detail="Snapshot والد هنوز آمادهٔ حذف نیست.")
    run_ids = snapshot["run_ids"]
    expected_start = batch_index * BATCH_SIZE
    expected_end = min(expected_start + BATCH_SIZE, len(run_ids))
    if start != expected_start or end != expected_end or start >= len(run_ids):
        raise HTTPException(status_code=422, detail="بازهٔ batch با snapshot والد تطبیق ندارد.")

    state = _validate_batch_checkpoint(checkpoint, end - start)
    gh = authenticated_gh() if state["next_index"] < end - start else None
    if gh is not None:
        require_all_remote_runs_idle(gh, github_api_json=github_api_json)
    while state["next_index"] < end - start:
        run_id = run_ids[start + state["next_index"]]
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
                try:
                    verified_workflow_run(gh, run_id)
                except HTTPException as exc:
                    if exc.status_code != 404:
                        raise HTTPException(status_code=503, detail="وضعیت حذف اجرا قابل تأیید نیست؛ batch قابل بازیابی است.") from exc
                else:
                    raise HTTPException(status_code=503, detail="حذف اجرا تأیید نشد؛ batch قابل بازیابی است.")
            state["deleted_count"] += 1
        else:
            state["preserved_count"] += 1
        state["next_index"] += 1
        save_checkpoint(state)

    next_task_id = None
    if end < len(run_ids):
        next_payload = {
            "parent_task_id": parent_id,
            "batch_index": batch_index + 1,
            "start_index": end,
            "end_index": min(end + BATCH_SIZE, len(run_ids)),
        }
        next_task = create_managed_task(
            BATCH_TASK_TYPE,
            next_payload,
            dedupe_key=f"autonomous-engineering:cleanup:{parent_id}:batch:{batch_index + 1}",
            parent_context={
                "task_id": task_id,
                "worker_id": worker_id,
                "lease_epoch": lease_epoch,
            },
            expected_task_type=BATCH_TASK_TYPE,
            expected_payload=payload,
            max_attempts=3,
        )
        next_task_id = next_task["id"]
    return {
        "status": "completed",
        "batch_index": batch_index,
        "deleted_count": state["deleted_count"],
        "preserved_count": state["preserved_count"],
        "processed_count": end - start,
        "next_task_id": next_task_id,
        "total_count": snapshot["total_count"],
        "candidate_count": len(run_ids),
    }

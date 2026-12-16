"""Restart-safe workflow cleanup orchestrated as bounded, durable Task Runtime chains."""
from __future__ import annotations

import json
from typing import Any

from fastapi import HTTPException

TASK_TYPE = "autonomous_engineering.cleanup_runs"
SNAPSHOT_TASK_TYPE = "autonomous_engineering.cleanup_snapshot"
BATCH_TASK_TYPE = "autonomous_engineering.cleanup_batch"
MAX_HISTORY_RUNS = 10_000
MAX_CHECKPOINT_BYTES = 512 * 1024
SNAPSHOT_PAGES_PER_TASK = 5
BATCH_SIZE = 5


def _validate_snapshot(value: Any) -> dict[str, Any]:
    if value is None or value == {}:
        return {
            "version": 1,
            "phase": "snapshot",
            "page": 1,
            "total_count": None,
            "run_ids": [],
            "seen_ids": [],
        }
    if not isinstance(value, dict) or set(value) != {
        "version", "phase", "page", "total_count", "run_ids", "seen_ids"
    } or type(value.get("version")) is not int or value["version"] != 1:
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
    elif (
        len(seen_ids) != total
        or page != max(1, (total + 99) // 100) + 1
    ):
        raise ValueError("Cleanup checkpoint does not contain the complete snapshot.")
    if len(json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup snapshot checkpoint exceeds its safe size limit.")
    return dict(value)


def _save(value: dict[str, Any], save_checkpoint) -> dict[str, Any]:
    encoded = json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_CHECKPOINT_BYTES:
        raise ValueError("Cleanup history is too large to checkpoint safely; no deletion tasks were queued.")
    return save_checkpoint(value)


def _create_child(
    task_type: str,
    payload: dict[str, Any],
    *,
    dedupe_key: str,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    parent_task_type: str,
    parent_payload: dict[str, Any],
    create_managed_task,
) -> dict[str, Any]:
    return create_managed_task(
        task_type,
        payload,
        dedupe_key=dedupe_key,
        parent_context={"task_id": task_id, "worker_id": worker_id, "lease_epoch": lease_epoch},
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
    create_managed_task,
) -> dict[str, Any]:
    """Create the first snapshot task; a stable dedupe key closes the enqueue crash window."""
    if payload != {"confirm": True} or checkpoint not in (None, {}):
        raise ValueError("Cleanup parent task requires explicit confirmation and an empty checkpoint.")
    child_payload = {
        "root_task_id": task_id,
        "snapshot_index": 0,
        "previous_snapshot_task_id": None,
        "page_start": 1,
    }
    child = _create_child(
        SNAPSHOT_TASK_TYPE,
        child_payload,
        dedupe_key=f"autonomous-engineering:cleanup:{task_id}:snapshot:0",
        task_id=task_id,
        worker_id=worker_id,
        lease_epoch=lease_epoch,
        parent_task_type=TASK_TYPE,
        parent_payload=payload,
        create_managed_task=create_managed_task,
    )
    return {"status": "scheduled", "stage": "snapshot", "next_task_id": child["id"]}


def _validate_snapshot_payload(payload: Any) -> tuple[int, int, int | None, int]:
    if not isinstance(payload, dict) or set(payload) != {
        "root_task_id", "snapshot_index", "previous_snapshot_task_id", "page_start"
    }:
        raise ValueError("Cleanup snapshot task payload has an invalid shape.")
    root_id = payload["root_task_id"]
    index = payload["snapshot_index"]
    previous_id = payload["previous_snapshot_task_id"]
    page_start = payload["page_start"]
    if (
        type(root_id) is not int or root_id < 1
        or type(index) is not int or index < 0
        or (previous_id is not None and (type(previous_id) is not int or previous_id < 1))
        or type(page_start) is not int or page_start != index * SNAPSHOT_PAGES_PER_TASK + 1
        or page_start > 101
        or (index == 0) != (previous_id is None)
    ):
        raise ValueError("Cleanup snapshot task indices are invalid.")
    return root_id, index, previous_id, page_start


def handle_cleanup_snapshot_task(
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
    create_managed_task,
    save_checkpoint,
) -> dict[str, Any]:
    """Read at most five history pages and chain the next durable snapshot/deletion task."""
    root_id, snapshot_index, previous_id, page_start = _validate_snapshot_payload(payload)
    if checkpoint is None and previous_id is None:
        root_task = get_task(root_id)
        if (
            not isinstance(root_task, dict)
            or root_task.get("task_type") != TASK_TYPE
            or root_task.get("payload") != {"confirm": True}
            or root_task.get("status") not in {"running", "succeeded"}
        ):
            raise HTTPException(status_code=409, detail="Task والد پاک‌سازی معتبر نیست.")
        state = _validate_snapshot(None)
    elif checkpoint is None:
        previous = get_task(previous_id)
        if (
            not isinstance(previous, dict)
            or previous.get("task_type") != SNAPSHOT_TASK_TYPE
            or not isinstance(previous.get("payload"), dict)
            or previous["payload"].get("root_task_id") != root_id
            or previous["payload"].get("snapshot_index") != snapshot_index - 1
            or not isinstance(previous.get("checkpoint"), dict)
            or previous.get("status") not in {"running", "succeeded"}
        ):
            raise HTTPException(status_code=409, detail="Snapshot قبلی معتبر یا کامل نیست.")
        _validate_snapshot_payload(previous["payload"])
        state = _validate_snapshot(previous["checkpoint"])
        if state["page"] != page_start:
            raise HTTPException(status_code=409, detail="Cursor snapshot قبلی با Task فعلی تطبیق ندارد.")
    else:
        state = _validate_snapshot(checkpoint)
    if state["phase"] not in {"snapshot", "delete", "complete"}:
        raise HTTPException(status_code=409, detail="مرحلهٔ snapshot با Task فعلی تطبیق ندارد.")
    _save(state, save_checkpoint)
    if state["phase"] == "complete":
        return {
            "status": "completed",
            "stage": "complete",
            "next_task_id": None,
            "total_count": state["total_count"],
            "candidate_count": 0,
            "preserved_count": state["total_count"] or 0,
        }
    if state["phase"] == "snapshot" and not page_start <= state["page"] <= page_start + SNAPSHOT_PAGES_PER_TASK:
        raise HTTPException(status_code=409, detail="Cursor snapshot با محدودهٔ Task فعلی تطبیق ندارد.")

    if state["phase"] == "snapshot":
        gh = authenticated_gh()
        require_all_remote_runs_idle(gh, github_api_json=github_api_json)
        pages_processed = state["page"] - page_start
        while pages_processed < SNAPSHOT_PAGES_PER_TASK:
            page = state["page"]
            if state["total_count"] is not None:
                saved_expected_pages = max(1, (state["total_count"] + 99) // 100)
                if page > saved_expected_pages:
                    break
            data = github_api_json(
                gh,
                f"actions/workflows/{workflow}/runs?per_page=100&page={page}",
                timeout=15,
            )
            total = data.get("total_count")
            runs = data.get("workflow_runs")
            if type(total) is int and total > MAX_HISTORY_RUNS:
                raise HTTPException(status_code=413, detail="تعداد اجراها از سقف امن ۱۰٬۰۰۰ مورد بیشتر است؛ هیچ حذفی انجام نشد.")
            if type(total) is not int or total < 0 or not isinstance(runs, list):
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
            pages_processed += 1
            _save(state, save_checkpoint)
            if page >= expected_pages:
                break

    expected_pages = max(1, ((state["total_count"] or 0) + 99) // 100)
    if state["phase"] == "snapshot" and state["page"] <= expected_pages:
        next_payload = {
            "root_task_id": root_id,
            "snapshot_index": snapshot_index + 1,
            "previous_snapshot_task_id": task_id,
            "page_start": state["page"],
        }
        next_task = _create_child(
            SNAPSHOT_TASK_TYPE,
            next_payload,
            dedupe_key=f"autonomous-engineering:cleanup:{root_id}:snapshot:{snapshot_index + 1}",
            task_id=task_id,
            worker_id=worker_id,
            lease_epoch=lease_epoch,
            parent_task_type=SNAPSHOT_TASK_TYPE,
            parent_payload=payload,
            create_managed_task=create_managed_task,
        )
        return {
            "status": "snapshot_continues",
            "stage": "snapshot",
            "next_task_id": next_task["id"],
            "page": state["page"] - 1,
            "total_count": state["total_count"],
        }

    state["phase"] = "delete"
    _save(state, save_checkpoint)
    run_ids = state["run_ids"]
    if not run_ids:
        state["phase"] = "complete"
        _save(state, save_checkpoint)
        return {
            "status": "completed",
            "stage": "complete",
            "next_task_id": None,
            "total_count": state["total_count"],
            "candidate_count": 0,
            "preserved_count": state["total_count"] or 0,
        }

    batch_payload = {
        "snapshot_task_id": task_id,
        "previous_task_id": task_id,
        "batch_index": 0,
        "start_index": 0,
        "end_index": min(BATCH_SIZE, len(run_ids)),
    }
    first_batch = _create_child(
        BATCH_TASK_TYPE,
        batch_payload,
        dedupe_key=f"autonomous-engineering:cleanup:{root_id}:delete:0",
        task_id=task_id,
        worker_id=worker_id,
        lease_epoch=lease_epoch,
        parent_task_type=SNAPSHOT_TASK_TYPE,
        parent_payload=payload,
        create_managed_task=create_managed_task,
    )
    return {
        "status": "deletion_scheduled",
        "stage": "delete",
        "next_task_id": first_batch["id"],
        "total_count": state["total_count"],
        "candidate_count": len(run_ids),
        "preserved_count": (state["total_count"] or 0) - len(run_ids),
    }


def _validate_batch_payload(payload: Any) -> tuple[int, int, int, int]:
    if not isinstance(payload, dict) or set(payload) != {
        "snapshot_task_id", "previous_task_id", "batch_index", "start_index", "end_index"
    }:
        raise ValueError("Cleanup batch payload has an invalid shape.")
    values = tuple(payload[key] for key in (
        "snapshot_task_id", "previous_task_id", "batch_index", "start_index", "end_index"
    ))
    if any(type(value) is not int for value in values):
        raise ValueError("Cleanup batch indices must be integers.")
    snapshot_id, previous_id, batch_index, start, end = values
    if (
        snapshot_id < 1 or previous_id < 1 or batch_index < 0
        or start != batch_index * BATCH_SIZE or end <= start or end > start + BATCH_SIZE
    ):
        raise ValueError("Cleanup batch bounds are invalid.")
    return snapshot_id, previous_id, batch_index, start, end


def _validate_batch_checkpoint(value: Any, batch_length: int) -> dict[str, int]:
    if value is None or value == {}:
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
    """Delete at most five snapshot IDs and chain the next idempotent batch."""
    snapshot_id, previous_id, batch_index, start, end = _validate_batch_payload(payload)
    snapshot_task = get_task(snapshot_id)
    if (
        not isinstance(snapshot_task, dict)
        or snapshot_task.get("task_type") != SNAPSHOT_TASK_TYPE
        or snapshot_task.get("status") not in {"running", "succeeded"}
        or not isinstance(snapshot_task.get("payload"), dict)
        or not isinstance(snapshot_task.get("checkpoint"), dict)
        or snapshot_task["checkpoint"].get("phase") != "delete"
    ):
        raise HTTPException(status_code=409, detail="Snapshot والد پاک‌سازی معتبر یا آمادهٔ حذف نیست.")
    _validate_snapshot_payload(snapshot_task["payload"])
    snapshot = _validate_snapshot(snapshot_task["checkpoint"])
    run_ids = snapshot["run_ids"]
    if batch_index == 0:
        predecessor_valid = previous_id == snapshot_id
    else:
        predecessor = get_task(previous_id)
        previous_payload = predecessor.get("payload") if isinstance(predecessor, dict) else None
        previous_checkpoint = predecessor.get("checkpoint") if isinstance(predecessor, dict) else None
        previous_length = min(BATCH_SIZE, len(run_ids) - ((batch_index - 1) * BATCH_SIZE))
        try:
            previous_state = _validate_batch_checkpoint(previous_checkpoint, previous_length)
        except ValueError:
            previous_state = None
        predecessor_valid = (
            isinstance(predecessor, dict)
            and predecessor.get("task_type") == BATCH_TASK_TYPE
            and predecessor.get("status") in {"running", "succeeded"}
            and isinstance(previous_payload, dict)
            and previous_payload.get("snapshot_task_id") == snapshot_id
            and previous_payload.get("batch_index") == batch_index - 1
            and previous_state is not None
            and previous_state["next_index"] == previous_length
        )
    if not predecessor_valid:
        raise HTTPException(status_code=409, detail="پیوند Task قبلی با زنجیرهٔ snapshot تطبیق ندارد.")
    expected_start = batch_index * BATCH_SIZE
    expected_end = min(expected_start + BATCH_SIZE, len(run_ids))
    if start != expected_start or end != expected_end or start >= len(run_ids):
        raise HTTPException(status_code=422, detail="بازهٔ batch با snapshot والد تطبیق ندارد.")

    state = _validate_batch_checkpoint(checkpoint, end - start)
    save_checkpoint(state)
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
                timeout=15,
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
            "snapshot_task_id": snapshot_id,
            "previous_task_id": task_id,
            "batch_index": batch_index + 1,
            "start_index": end,
            "end_index": min(end + BATCH_SIZE, len(run_ids)),
        }
        root_id = snapshot_task["payload"]["root_task_id"]
        next_task = _create_child(
            BATCH_TASK_TYPE,
            next_payload,
            dedupe_key=f"autonomous-engineering:cleanup:{root_id}:delete:{batch_index + 1}",
            task_id=task_id,
            worker_id=worker_id,
            lease_epoch=lease_epoch,
            parent_task_type=BATCH_TASK_TYPE,
            parent_payload=payload,
            create_managed_task=create_managed_task,
        )
        next_task_id = next_task["id"]
    return {
        "status": "completed",
        "stage": "delete",
        "batch_index": batch_index,
        "deleted_count": state["deleted_count"],
        "preserved_count": state["preserved_count"],
        "processed_count": end - start,
        "next_task_id": next_task_id,
        "total_count": snapshot["total_count"],
        "candidate_count": len(run_ids),
    }

"""Research-owned redacted plan-run history repository."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from . import database
from .schema import initialize_store


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    initialize_store()
    with database.connection() as conn:
        yield conn


def record_run(result: dict[str, Any]) -> int:
    if not isinstance(result, dict):
        raise ValueError("Research result must be an object.")
    goal_hash = result.get("goal_sha256")
    plan = result.get("plan")
    completed = result.get("completed_steps")
    total = result.get("total_steps")
    status = result.get("status")
    if not isinstance(goal_hash, str) or len(goal_hash) != 64:
        raise ValueError("goal_sha256 must be a SHA-256 digest.")
    try:
        if len(bytes.fromhex(goal_hash)) != 32:
            raise ValueError("goal_sha256 must contain exactly 32 bytes.")
    except ValueError as exc:
        raise ValueError("goal_sha256 must be hexadecimal SHA-256.") from exc
    if not isinstance(plan, list) or not 2 <= len(plan) <= 5:
        raise ValueError("plan must contain 2–5 validated steps.")
    if isinstance(completed, bool) or not isinstance(completed, int) or completed < 0:
        raise ValueError("completed_steps must be a non-negative integer.")
    if isinstance(total, bool) or not isinstance(total, int) or not 2 <= total <= 5:
        raise ValueError("total_steps must be between 2 and 5.")
    if completed > total or completed != len(plan):
        raise ValueError("completed step count does not match the plan.")
    if status not in {"completed", "incomplete"}:
        raise ValueError("status is invalid.")
    plan_json = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO research_plan_runs(
                   goal_sha256,plan_json,completed_steps,total_steps,run_status
               ) VALUES (?,?,?,?,?)""",
            (goal_hash, plan_json, completed, total, status),
        )
        return int(cursor.lastrowid)


def get_run(run_id: int) -> dict[str, Any] | None:
    if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id < 1:
        raise ValueError("run_id must be a positive integer.")
    with connection() as conn:
        row = conn.execute(
            """SELECT id,goal_sha256,plan_json,completed_steps,total_steps,run_status,created_at
               FROM research_plan_runs WHERE id=?""",
            (run_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": int(row["id"]),
        "goal_sha256": str(row["goal_sha256"]),
        "plan": json.loads(row["plan_json"]),
        "completed_steps": int(row["completed_steps"]),
        "total_steps": int(row["total_steps"]),
        "status": str(row["run_status"]),
        "created_at": str(row["created_at"]),
    }


def list_runs(*, limit: int = 50) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with connection() as conn:
        rows = conn.execute(
            """SELECT id,goal_sha256,completed_steps,total_steps,run_status,created_at
               FROM research_plan_runs ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]

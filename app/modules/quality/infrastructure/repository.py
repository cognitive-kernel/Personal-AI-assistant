"""Private, redacted Quality run-history repository."""
from __future__ import annotations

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


def _redacted_report(report: dict[str, Any]) -> dict[str, Any]:
    value = json.loads(json.dumps(report, ensure_ascii=False))
    results = value.get("results")
    if isinstance(results, list):
        for result in results:
            if isinstance(result, dict):
                result.pop("answer", None)
                result.pop("prompt", None)
    return value


def save_report(report: dict[str, Any]) -> int:
    if not isinstance(report, dict):
        raise ValueError("report must be an object.")
    dataset_version = report.get("dataset_version")
    dataset_hash = report.get("dataset_sha256")
    model = report.get("model")
    model_name = model.get("configured_name") if isinstance(model, dict) else None
    status = report.get("run_status")
    if not isinstance(dataset_version, str) or not dataset_version.strip():
        raise ValueError("report.dataset_version is required.")
    if not isinstance(dataset_hash, str) or len(dataset_hash) != 64:
        raise ValueError("report.dataset_sha256 must be a SHA-256 digest.")
    try:
        decoded_hash = bytes.fromhex(dataset_hash)
    except ValueError as exc:
        raise ValueError("report.dataset_sha256 must be hexadecimal.") from exc
    if len(decoded_hash) != 32:
        raise ValueError("report.dataset_sha256 must contain exactly 32 decoded bytes.")
    if not isinstance(model_name, str) or not model_name.strip():
        raise ValueError("report.model.configured_name is required.")
    if status not in {"completed", "incomplete"}:
        raise ValueError("report.run_status is invalid.")
    payload = json.dumps(_redacted_report(report), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO quality_runs(
                   dataset_version,dataset_sha256,model_name,run_status,report_json
               ) VALUES (?,?,?,?,?)""",
            (dataset_version, dataset_hash, model_name, status, payload),
        )
        return int(cursor.lastrowid)


def get_report(report_id: int) -> dict[str, Any] | None:
    if isinstance(report_id, bool) or not isinstance(report_id, int) or report_id < 1:
        raise ValueError("report_id must be a positive integer.")
    with connection() as conn:
        row = conn.execute(
            """SELECT id,dataset_version,dataset_sha256,model_name,run_status,
                      report_json,created_at
               FROM quality_runs WHERE id=?""",
            (report_id,),
        ).fetchone()
    if row is None:
        return None
    return {
        "id": int(row["id"]),
        "dataset_version": str(row["dataset_version"]),
        "dataset_sha256": str(row["dataset_sha256"]),
        "model_name": str(row["model_name"]),
        "run_status": str(row["run_status"]),
        "report": json.loads(row["report_json"]),
        "created_at": str(row["created_at"]),
    }


def list_reports(*, limit: int = 50) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    with connection() as conn:
        rows = conn.execute(
            """SELECT id,dataset_version,dataset_sha256,model_name,run_status,created_at
               FROM quality_runs ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]

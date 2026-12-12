"""Module-owned proposal repository and state-transition persistence."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from typing import Any, Iterable

from .database import configure_database_path, connection, database_path, initialize_store
from ..domain.governance import GovernanceError, validate_patch_format


class ProposalRepositoryError(RuntimeError):
    """Raised when proposal persistence cannot complete safely."""


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _proposal(row: Any, *, include_patch: bool = False) -> dict[str, Any]:
    result = {
        "id": int(row["id"]),
        "title": row["title"],
        "rationale": row["rationale"],
        "patch_sha256": row["patch_sha256"],
        "status": row["status"],
        "base_commit_sha": row["base_commit_sha"],
        "validation_report": json.loads(row["validation_report_json"]) if row["validation_report_json"] else None,
        "static_check": json.loads(row["static_check_json"]) if row["static_check_json"] else None,
        "static_checked_at": row["static_checked_at"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "validated_at": row["validated_at"],
        "approved_at": row["approved_at"],
        "rejected_at": row["rejected_at"],
    }
    if include_patch:
        result["patch"] = row["patch_text"]
    return result


def _append_event(conn: Any, proposal_id: int, event_type: str, details: dict[str, Any]) -> None:
    conn.execute(
        """INSERT INTO self_improvement_events(
               proposal_id,event_type,actor,details_json,created_at
           ) VALUES(?,?, 'local_user', ?, ?)""",
        (proposal_id, event_type, _json(details), _now()),
    )



def import_legacy_proposals_export(export_path: str) -> dict[str, int]:
    """Import the versioned proposal ledger from a Host-created JSON export."""
    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Self-improvement legacy export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Self-improvement legacy export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Self-improvement legacy export is not valid UTF-8 JSON.") from exc

    proposal_columns = (
        "id", "title", "rationale", "patch_text", "patch_sha256", "status",
        "base_commit_sha", "validation_report_json", "static_check_json",
        "static_checked_at", "created_at", "updated_at", "validated_at",
        "approved_at", "rejected_at",
    )
    event_columns = (
        "id", "proposal_id", "event_type", "actor", "details_json", "created_at",
    )
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "proposals", "events", "sequences"}
        or payload.get("format") != "self-improvement-proposals-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("proposals"), list)
        or not isinstance(payload.get("events"), list)
        or not isinstance(payload.get("sequences"), dict)
    ):
        raise ValueError("Self-improvement legacy export contract is invalid.")

    def normalize(rows: list[Any], columns: tuple[str, ...]) -> list[tuple[Any, ...]]:
        normalized = []
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(columns):
                raise ValueError("Self-improvement legacy export contains an invalid row.")
            identifier = row.get("id")
            if isinstance(identifier, bool) or not isinstance(identifier, int) or identifier < 1:
                raise ValueError("Self-improvement legacy export contains an invalid identifier.")
            normalized.append(tuple(row[column] for column in columns))
        if len({row[0] for row in normalized}) != len(normalized):
            raise ValueError("Self-improvement legacy export contains duplicate identifiers.")
        return normalized

    proposals = normalize(payload["proposals"], proposal_columns)
    events = normalize(payload["events"], event_columns)
    sequences = payload["sequences"]
    normalized_sequences = {}
    for table in ("self_improvement_proposals", "self_improvement_events"):
        value = sequences.get(table, 0)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError("Self-improvement legacy export contains an invalid sequence.")
        normalized_sequences[table] = value

    initialize_store()
    with connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        for table, columns, rows in (
            ("self_improvement_proposals", proposal_columns, proposals),
            ("self_improvement_events", event_columns, events),
        ):
            placeholders = ",".join("?" for _ in columns)
            names = ",".join(columns)
            for values in rows:
                conn.execute(
                    f"INSERT OR IGNORE INTO {table}({names}) VALUES ({placeholders})",
                    values,
                )
                stored = conn.execute(
                    f"SELECT {names} FROM {table} WHERE id=?", (values[0],)
                ).fetchone()
                if stored is None or tuple(stored) != values:
                    raise ProposalRepositoryError(
                        f"Legacy proposal record {values[0]} conflicts with module-owned data."
                    )
        for table, sequence in normalized_sequences.items():
            current = conn.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
            ).fetchone()
            maximum = max(
                sequence,
                int(current[0]) if current is not None else 0,
                max(
                    (int(row[0]) for row in (
                        proposals if table == "self_improvement_proposals" else events
                    )),
                    default=0,
                ),
            )
            if current is None and maximum:
                conn.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)", (table, maximum)
                )
            elif current is not None and int(current[0]) < maximum:
                conn.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name=?", (maximum, table)
                )
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ProposalRepositoryError("Self-improvement import failed integrity validation.")
    return {"proposals": len(proposals), "events": len(events)}



def apply_legacy_learning_schema_cutover(connection: sqlite3.Connection) -> None:
    """Remove only the verified Self-improvement tables from the former shared Learning schema."""
    connection.execute("DROP TABLE IF EXISTS self_improvement_events")
    connection.execute("DROP TABLE IF EXISTS self_improvement_proposals")


def migrate_legacy_learning_store(source_path: str | Path) -> dict[str, int]:
    """Move the module-owned proposal ledger out of the former shared Learning database."""
    source = Path(source_path).expanduser().resolve(strict=True)
    if not source.is_file():
        raise ValueError("Legacy Learning database must be a regular file.")
    if not os.getenv("SELF_IMPROVEMENT_DB_PATH", "").strip():
        configure_database_path(lambda: source.with_name("self_improvement.sqlite3"))
    if database_path() == source:
        raise ProposalRepositoryError("Self-improvement storage must be separate from Learning storage.")

    proposal_columns = (
        "id", "title", "rationale", "patch_text", "patch_sha256", "status",
        "base_commit_sha", "validation_report_json", "static_check_json",
        "static_checked_at", "created_at", "updated_at", "validated_at",
        "approved_at", "rejected_at",
    )
    event_columns = (
        "id", "proposal_id", "event_type", "actor", "details_json", "created_at",
    )
    with closing(sqlite3.connect(source, timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        tables = {
            str(row[0]) for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        present = {"self_improvement_proposals", "self_improvement_events"} & tables
        if not present:
            initialize_store()
            return {"proposals": 0, "events": 0}
        if present != {"self_improvement_proposals", "self_improvement_events"}:
            raise ProposalRepositoryError("Legacy Self-improvement ledger is incomplete.")
        proposals = [
            dict(row) for row in conn.execute(
                "SELECT " + ",".join(proposal_columns) +
                " FROM self_improvement_proposals ORDER BY id"
            )
        ]
        events = [
            dict(row) for row in conn.execute(
                "SELECT " + ",".join(event_columns) +
                " FROM self_improvement_events ORDER BY id"
            )
        ]
        sequence_rows = {
            str(row["name"]): int(row["seq"])
            for row in conn.execute(
                "SELECT name, seq FROM sqlite_sequence WHERE name IN (?,?)",
                ("self_improvement_proposals", "self_improvement_events"),
            )
        }

    export = {
        "format": "self-improvement-proposals-export",
        "version": 1,
        "proposals": proposals,
        "events": events,
        "sequences": {
            "self_improvement_proposals": sequence_rows.get("self_improvement_proposals", 0),
            "self_improvement_events": sequence_rows.get("self_improvement_events", 0),
        },
    }
    with tempfile.TemporaryDirectory(prefix="self-improvement-migration-", dir=source.parent) as folder:
        export_path = Path(folder) / "proposals.json"
        export_path.write_text(
            json.dumps(export, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        imported = import_legacy_proposals_export(str(export_path))
    expected = {"proposals": len(proposals), "events": len(events)}
    if imported != expected:
        raise ProposalRepositoryError("Legacy Self-improvement transfer failed count validation.")

    with closing(sqlite3.connect(source, timeout=10)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        current_proposals = [
            dict(row) for row in conn.execute(
                "SELECT " + ",".join(proposal_columns) +
                " FROM self_improvement_proposals ORDER BY id"
            )
        ]
        current_events = [
            dict(row) for row in conn.execute(
                "SELECT " + ",".join(event_columns) +
                " FROM self_improvement_events ORDER BY id"
            )
        ]
        if current_proposals != proposals or current_events != events:
            raise ProposalRepositoryError("Legacy Self-improvement ledger changed during transfer.")
        # Keep the verified source rows until the Host applies migration 59,
        # which retires these tables and records the schema change atomically.
        conn.commit()
    return expected


def create_proposal(*, title: str, rationale: str, patch: str, base_commit_sha: str) -> dict[str, Any]:
    title = title.strip() if isinstance(title, str) else ""
    rationale = rationale.strip() if isinstance(rationale, str) else ""
    if not title or len(title) > 160:
        raise ValueError("title must contain 1–160 characters.")
    if not rationale or len(rationale) > 4000:
        raise ValueError("rationale must contain 1–4000 characters.")
    if not isinstance(base_commit_sha, str) or not re.fullmatch(r"[0-9a-f]{40,64}", base_commit_sha):
        raise ValueError("base_commit_sha must be a verified Git commit identifier.")
    try:
        patch_meta = validate_patch_format(patch)
    except GovernanceError as exc:
        raise ValueError(str(exc)) from exc
    initialize_store()
    now = _now()
    with connection() as conn:
        cursor = conn.execute(
            """INSERT INTO self_improvement_proposals(
                   title,rationale,patch_text,patch_sha256,status,base_commit_sha,
                   validation_report_json,created_at,updated_at
               ) VALUES(?,?,?,?, 'proposed', ?,NULL,?,?)""",
            (title, rationale, patch, patch_meta["sha256"], base_commit_sha, now, now),
        )
        proposal_id = int(cursor.lastrowid)
        _append_event(conn, proposal_id, "proposed", {
            "patch_sha256": patch_meta["sha256"], "file_count": patch_meta["file_count"],
            "files": patch_meta["files"], "base_commit_sha": base_commit_sha,
        })
        row = conn.execute("SELECT * FROM self_improvement_proposals WHERE id=?", (proposal_id,)).fetchone()
    return _proposal(row, include_patch=True)


def get_proposal(proposal_id: int) -> dict[str, Any] | None:
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int) or proposal_id < 1:
        raise ValueError("proposal_id must be a positive integer.")
    initialize_store()
    with connection() as conn:
        row = conn.execute("SELECT * FROM self_improvement_proposals WHERE id=?", (proposal_id,)).fetchone()
    return _proposal(row, include_patch=True) if row else None


def list_proposals(limit: int = 50) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100.")
    initialize_store()
    with connection() as conn:
        rows = conn.execute(
            "SELECT * FROM self_improvement_proposals ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [_proposal(row) for row in rows]


_ALLOWED_COLUMNS = {
    "status", "validation_report_json", "validated_at", "static_check_json",
    "static_checked_at", "approved_at", "rejected_at", "updated_at",
}


def transition_proposal(
    proposal_id: int,
    *,
    expected_statuses: Iterable[str],
    values: dict[str, Any],
    event_type: str,
    details: dict[str, Any],
) -> dict[str, Any]:
    expected = tuple(expected_statuses)
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int) or proposal_id < 1:
        raise ValueError("proposal_id must be a positive integer.")
    if not expected or any(status not in {"proposed", "validated", "approved_for_pr", "rejected"} for status in expected):
        raise ValueError("expected_statuses are invalid.")
    if not values or set(values) - _ALLOWED_COLUMNS:
        raise ValueError("Proposal transition contains unsupported columns.")
    if event_type not in {"validated", "static_checked", "approved_for_pr", "rejected"}:
        raise ValueError("Proposal event type is invalid.")
    if not isinstance(details, dict):
        raise ValueError("Proposal event details must be an object.")
    assignments = ", ".join(f"{column}=?" for column in values)
    placeholders = ",".join("?" for _ in expected)
    with connection() as conn:
        cursor = conn.execute(
            f"UPDATE self_improvement_proposals SET {assignments} WHERE id=? AND status IN ({placeholders})",
            (*values.values(), proposal_id, *expected),
        )
        if cursor.rowcount != 1:
            raise ProposalRepositoryError("Proposal state changed; reload it before continuing.")
        _append_event(conn, proposal_id, event_type, details)
        row = conn.execute("SELECT * FROM self_improvement_proposals WHERE id=?", (proposal_id,)).fetchone()
    return _proposal(row, include_patch=True)


def append_publication_event(proposal_id: int, details: dict[str, Any]) -> None:
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int) or proposal_id < 1:
        raise ValueError("proposal_id must be a positive integer.")
    if not isinstance(details, dict):
        raise ValueError("Publication event details must be an object.")
    initialize_store()
    with connection() as conn:
        if conn.execute("SELECT 1 FROM self_improvement_proposals WHERE id=?", (proposal_id,)).fetchone() is None:
            raise KeyError(proposal_id)
        _append_event(conn, proposal_id, "approved_for_pr", details)


def proposal_events(proposal_id: int) -> list[dict[str, Any]]:
    if isinstance(proposal_id, bool) or not isinstance(proposal_id, int) or proposal_id < 1:
        raise ValueError("proposal_id must be a positive integer.")
    initialize_store()
    with connection() as conn:
        if conn.execute("SELECT 1 FROM self_improvement_proposals WHERE id=?", (proposal_id,)).fetchone() is None:
            raise KeyError(proposal_id)
        rows = conn.execute(
            "SELECT event_type,actor,details_json,created_at FROM self_improvement_events WHERE proposal_id=? ORDER BY id",
            (proposal_id,),
        ).fetchall()
    return [
        {"event_type": row["event_type"], "actor": row["actor"],
         "details": json.loads(row["details_json"]), "created_at": row["created_at"]}
        for row in rows
    ]


__all__ = [
    "ProposalRepositoryError", "create_proposal", "get_proposal", "list_proposals",
    "transition_proposal", "append_publication_event", "proposal_events",
]

"""Persistent, auditable opt-in consent for local research-chat capture."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from ..infrastructure import database, schema

POLICY_VERSION = "experience-auto-capture-v1"


def initialize_store() -> None:
    schema.initialize_store()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_consent() -> dict[str, Any]:
    initialize_store()
    with database.connection() as connection:
        row = connection.execute(
            """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
               FROM experience_auto_capture_consent WHERE id=1"""
        ).fetchone()
        events = connection.execute(
            """SELECT id,event_type,policy_version,created_at
               FROM experience_auto_capture_consent_events ORDER BY id DESC LIMIT 50"""
        ).fetchall()
    if row is None:
        return {
            "enabled": False, "policy_version": POLICY_VERSION,
            "consented_at": None, "revoked_at": None, "updated_at": None,
            "events": [dict(event) for event in events],
        }
    return {
        "enabled": bool(row["enabled"]), "policy_version": row["policy_version"],
        "consented_at": row["consented_at"], "revoked_at": row["revoked_at"],
        "updated_at": row["updated_at"], "events": [dict(event) for event in events],
    }


def is_enabled() -> bool:
    """Fail closed when the private consent database or record is unavailable."""
    try:
        return get_consent()["enabled"] is True
    except Exception:
        return False


def grant_consent() -> dict[str, Any]:
    now = _now()
    initialize_store()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """UPDATE experience_auto_capture_consent
               SET enabled=1,policy_version=?,consented_at=?,revoked_at=NULL,updated_at=?
               WHERE id=1""", (POLICY_VERSION,now,now)
        )
        connection.execute(
            """INSERT INTO experience_auto_capture_consent_events(event_type,policy_version)
               VALUES ('consent_granted',?)""", (POLICY_VERSION,)
        )
    return get_consent()


def revoke_consent() -> dict[str, Any]:
    now = _now()
    initialize_store()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """UPDATE experience_auto_capture_consent SET enabled=0,revoked_at=?,updated_at=?
               WHERE id=1""", (now,now)
        )
        connection.execute(
            """INSERT INTO experience_auto_capture_consent_events(event_type,policy_version)
               VALUES ('consent_revoked',?)""", (POLICY_VERSION,)
        )
    return get_consent()


def import_consent_export(export_path: str) -> dict[str, int]:
    """Import a versioned consent export without opening the legacy Settings database."""
    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Experience consent export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("Experience consent export must be a regular file no larger than 2 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Experience consent export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "state", "events"}
        or payload.get("format") != "experience-consent-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("state"), dict)
        or not isinstance(payload.get("events"), list)
        or len(payload["events"]) > 10000
    ):
        raise ValueError("Experience consent export contract is unsupported or invalid.")

    state = payload["state"]
    state_keys = {"enabled", "policy_version", "consented_at", "revoked_at", "updated_at"}
    if (
        set(state) != state_keys
        or state["enabled"] not in (0, 1, False, True)
        or not isinstance(state["policy_version"], str)
        or not state["policy_version"].strip()
        or not isinstance(state["updated_at"], str)
        or not state["updated_at"].strip()
        or any(state[key] is not None and not isinstance(state[key], str)
               for key in ("consented_at", "revoked_at"))
    ):
        raise ValueError("Experience consent export state is invalid.")
    if bool(state["enabled"]) and (not state["consented_at"] or state["revoked_at"]):
        raise ValueError("Enabled consent export state is inconsistent.")

    events = payload["events"]
    normalized_events: list[tuple[int, str, str, str]] = []
    for event in events:
        if (
            not isinstance(event, dict)
            or set(event) != {"id", "event_type", "policy_version", "created_at"}
            or isinstance(event["id"], bool)
            or not isinstance(event["id"], int)
            or event["id"] < 1
            or event["event_type"] not in {"consent_granted", "consent_revoked"}
            or not isinstance(event["policy_version"], str)
            or not event["policy_version"].strip()
            or not isinstance(event["created_at"], str)
            or not event["created_at"].strip()
        ):
            raise ValueError("Experience consent export contains an invalid audit event.")
        normalized_events.append((
            event["id"], event["event_type"], event["policy_version"], event["created_at"]
        ))
    if len({event[0] for event in normalized_events}) != len(normalized_events):
        raise ValueError("Experience consent export contains duplicate event IDs.")

    initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        current = destination.execute(
            """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
               FROM experience_auto_capture_consent WHERE id=1"""
        ).fetchone()
        current_events = int(destination.execute(
            "SELECT COUNT(*) FROM experience_auto_capture_consent_events"
        ).fetchone()[0])
        state_values = (
            int(bool(state["enabled"])), state["policy_version"], state["consented_at"],
            state["revoked_at"], state["updated_at"],
        )
        current_values = tuple(current[key] for key in (
            "enabled", "policy_version", "consented_at", "revoked_at", "updated_at"
        )) if current else None
        default_state = (
            current is not None and not bool(current["enabled"])
            and not current["consented_at"] and not current["revoked_at"]
            and current_events == 0
        )
        if default_state:
            destination.execute(
                """UPDATE experience_auto_capture_consent SET enabled=?,policy_version=?,
                   consented_at=?,revoked_at=?,updated_at=? WHERE id=1""", state_values
            )
        elif current_values != state_values:
            raise RuntimeError("Imported Experience consent conflicts with module-owned consent.")
        for values in normalized_events:
            destination.execute(
                """INSERT INTO experience_auto_capture_consent_events(
                       id,event_type,policy_version,created_at
                   ) VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING""", values
            )
            stored = destination.execute(
                """SELECT event_type,policy_version,created_at
                   FROM experience_auto_capture_consent_events WHERE id=?""", (values[0],)
            ).fetchone()
            if stored is None or tuple(stored) != values[1:]:
                raise RuntimeError("Imported Experience consent event conflicts with module-owned history.")
        if normalized_events:
            max_id = max(event[0] for event in normalized_events)
            current_sequence = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='experience_auto_capture_consent_events'"
            ).fetchone()
            if current_sequence is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('experience_auto_capture_consent_events',?)",
                    (max_id,),
                )
            elif int(current_sequence[0]) < max_id:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='experience_auto_capture_consent_events'",
                    (max_id,),
                )
    return {"events": len(normalized_events), "state": 1}

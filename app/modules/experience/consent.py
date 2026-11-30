"""Persistent, auditable opt-in consent for local research-chat capture."""
from __future__ import annotations

from datetime import datetime, timezone
import sqlite3
from pathlib import Path
from typing import Any

from . import database

POLICY_VERSION = "experience-auto-capture-v1"

_MIGRATIONS = (
    database.Migration(1, "experience-auto-capture-consent", (
        """CREATE TABLE experience_auto_capture_consent (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            policy_version TEXT NOT NULL DEFAULT 'experience-auto-capture-v1',
            consented_at TEXT,
            revoked_at TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(enabled = 0 OR (consented_at IS NOT NULL AND revoked_at IS NULL))
        )""",
        """CREATE TABLE experience_auto_capture_consent_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
            policy_version TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """INSERT INTO experience_auto_capture_consent(
            id,enabled,policy_version,updated_at
        ) VALUES (1,0,'experience-auto-capture-v1',CURRENT_TIMESTAMP)""",
        "CREATE INDEX idx_experience_consent_events_created ON experience_auto_capture_consent_events(created_at DESC,id DESC)",
    )),
)


def initialize_store() -> None:
    database.initialize_store(_MIGRATIONS)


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


def import_legacy_settings_consent(source_path: str) -> dict[str, int]:
    """Idempotently import consent state and audit events from the former Settings database."""
    initialize_store()
    source_uri = Path(source_path).resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(source_uri, uri=True, timeout=10) as legacy:
        legacy.row_factory = sqlite3.Row
        state = legacy.execute(
            """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
               FROM experience_auto_capture_consent WHERE id=1"""
        ).fetchone()
        events = legacy.execute(
            """SELECT id,event_type,policy_version,created_at
               FROM experience_auto_capture_consent_events ORDER BY id"""
        ).fetchall()
        sequence = legacy.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='experience_auto_capture_consent_events'"
        ).fetchone()
        old_sequence = int(sequence[0]) if sequence else 0
    if state is None:
        return {"events": 0, "state": 0}
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        current = destination.execute(
            """SELECT enabled,policy_version,consented_at,revoked_at,updated_at
               FROM experience_auto_capture_consent WHERE id=1"""
        ).fetchone()
        current_events = int(destination.execute(
            "SELECT COUNT(*) FROM experience_auto_capture_consent_events"
        ).fetchone()[0])
        state_values = tuple(state[key] for key in (
            "enabled","policy_version","consented_at","revoked_at","updated_at"
        ))
        current_values = tuple(current[key] for key in (
            "enabled","policy_version","consented_at","revoked_at","updated_at"
        )) if current else None
        default_state = current is not None and not bool(current["enabled"]) and not current["consented_at"] and not current["revoked_at"] and current_events == 0
        if default_state:
            destination.execute(
                """UPDATE experience_auto_capture_consent SET enabled=?,policy_version=?,
                   consented_at=?,revoked_at=?,updated_at=? WHERE id=1""", state_values
            )
        elif current_values != state_values:
            raise RuntimeError("Legacy Experience consent conflicts with existing module-owned consent.")
        for event in events:
            values = tuple(event[key] for key in ("id","event_type","policy_version","created_at"))
            destination.execute(
                """INSERT INTO experience_auto_capture_consent_events(id,event_type,policy_version,created_at)
                   VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING""", values
            )
            stored = destination.execute(
                """SELECT event_type,policy_version,created_at
                   FROM experience_auto_capture_consent_events WHERE id=?""", (event["id"],)
            ).fetchone()
            if stored is None or tuple(stored) != values[1:]:
                raise RuntimeError("Legacy Experience consent event conflicts with module-owned history.")
        if old_sequence:
            current_sequence = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='experience_auto_capture_consent_events'"
            ).fetchone()
            if current_sequence is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('experience_auto_capture_consent_events',?)",
                    (old_sequence,),
                )
            elif int(current_sequence[0]) < old_sequence:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='experience_auto_capture_consent_events'",
                    (old_sequence,),
                )
        if int(destination.execute("SELECT COUNT(*) FROM experience_auto_capture_consent_events").fetchone()[0]) < len(events):
            raise RuntimeError("Legacy Experience consent audit migration failed row-count validation.")
    return {"events": len(events), "state": 1}

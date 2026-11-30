"""Kaggle quota consent and snapshot persistence owned by cloud-quota."""
from __future__ import annotations

import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import database

KAGGLE_PROVIDER_ID = "kaggle"
KAGGLE_QUOTA_CONSENT_VERSION = "kaggle-quota-readonly-v1"

_MIGRATIONS = (
    database.Migration(1, "kaggle-provider-consent-and-quota-snapshots", (
        """CREATE TABLE provider_access_consents (
            provider_id TEXT PRIMARY KEY CHECK(provider_id = 'kaggle'),
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            user_consent INTEGER NOT NULL DEFAULT 0 CHECK(user_consent IN (0,1)),
            executable_path TEXT NOT NULL DEFAULT '',
            consent_version TEXT NOT NULL DEFAULT 'kaggle-quota-readonly-v1',
            consented_at TEXT, revoked_at TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(enabled = 0 OR (user_consent = 1 AND length(trim(executable_path)) > 0 AND consented_at IS NOT NULL))
        )""",
        """CREATE TABLE provider_access_consent_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id TEXT NOT NULL CHECK(provider_id = 'kaggle'),
            event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
            consent_version TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE provider_quota_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id TEXT NOT NULL CHECK(provider_id = 'kaggle'),
            resource TEXT NOT NULL CHECK(resource IN ('GPU','TPU')),
            used_hours REAL NOT NULL CHECK(used_hours >= 0),
            remaining_hours REAL NOT NULL CHECK(remaining_hours >= 0),
            total_hours REAL NOT NULL CHECK(total_hours >= 0),
            observed_at TEXT NOT NULL, refresh_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        "CREATE INDEX idx_provider_consent_events_created ON provider_access_consent_events(provider_id, created_at DESC, id DESC)",
        "CREATE INDEX idx_provider_quota_latest ON provider_quota_snapshots(provider_id, resource, observed_at DESC, id DESC)",
    )),
)


class CloudQuotaStoreError(RuntimeError):
    """Invalid consent, snapshot or cloud-quota persistence operation."""


def initialize_store() -> None:
    database.initialize_store(_MIGRATIONS)


def get_provider_consent(provider_id: str = KAGGLE_PROVIDER_ID) -> dict[str, Any]:
    if provider_id != KAGGLE_PROVIDER_ID:
        raise CloudQuotaStoreError("Unknown provider consent scope.")
    initialize_store()
    with database.connection() as connection:
        row = connection.execute(
            """SELECT provider_id, enabled, user_consent, executable_path, consent_version,
                      consented_at, revoked_at, updated_at
               FROM provider_access_consents WHERE provider_id=?""", (provider_id,)
        ).fetchone()
    if row is None:
        return {"provider_id": provider_id, "enabled": False, "user_consent": False,
                "executable_path": "", "consent_version": KAGGLE_QUOTA_CONSENT_VERSION,
                "consented_at": None, "revoked_at": None, "updated_at": None}
    result = dict(row)
    result["enabled"] = bool(result["enabled"])
    result["user_consent"] = bool(result["user_consent"])
    return result


def record_provider_consent(*, enabled: bool, user_consent: bool,
                            executable_path: str = "",
                            provider_id: str = KAGGLE_PROVIDER_ID) -> dict[str, Any]:
    if provider_id != KAGGLE_PROVIDER_ID:
        raise CloudQuotaStoreError("Unknown provider consent scope.")
    if type(enabled) is not bool or type(user_consent) is not bool:
        raise CloudQuotaStoreError("Consent and enablement must be explicit booleans.")
    if enabled and not user_consent:
        raise CloudQuotaStoreError("Provider access cannot be enabled without explicit consent.")
    if enabled:
        if not isinstance(executable_path, str) or len(executable_path) > 2048:
            raise CloudQuotaStoreError("A valid absolute Kaggle CLI executable path is required.")
        executable = Path(executable_path).expanduser()
        if not executable.is_absolute() or not executable.is_file():
            raise CloudQuotaStoreError("A valid absolute Kaggle CLI executable path is required.")
        normalized_path = str(executable)
    else:
        if user_consent:
            raise CloudQuotaStoreError("Revocation must disable access and clear consent.")
        normalized_path = ""
    initialize_store()
    now = datetime.now(timezone.utc).isoformat()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT enabled, executable_path FROM provider_access_consents WHERE provider_id=?",
            (provider_id,),
        ).fetchone()
        if enabled:
            changed = existing is None or not bool(existing["enabled"]) or existing["executable_path"] != normalized_path
            if changed:
                connection.execute(
                    "INSERT INTO provider_access_consent_events(provider_id,event_type,consent_version) VALUES (?,'consent_granted',?)",
                    (provider_id, KAGGLE_QUOTA_CONSENT_VERSION),
                )
                connection.execute("DELETE FROM provider_quota_snapshots WHERE provider_id=?", (provider_id,))
            connection.execute(
                """INSERT INTO provider_access_consents(
                    provider_id,enabled,user_consent,executable_path,consent_version,consented_at,revoked_at,updated_at
                ) VALUES (?,1,1,?,?,?,NULL,?)
                ON CONFLICT(provider_id) DO UPDATE SET
                    enabled=1,user_consent=1,executable_path=excluded.executable_path,
                    consent_version=excluded.consent_version,
                    consented_at=CASE WHEN provider_access_consents.enabled=1
                        AND provider_access_consents.executable_path=excluded.executable_path
                        THEN provider_access_consents.consented_at ELSE excluded.consented_at END,
                    revoked_at=NULL,updated_at=excluded.updated_at""",
                (provider_id, normalized_path, KAGGLE_QUOTA_CONSENT_VERSION, now, now),
            )
        elif existing is not None and bool(existing["enabled"]):
            connection.execute(
                "INSERT INTO provider_access_consent_events(provider_id,event_type,consent_version) VALUES (?,'consent_revoked',?)",
                (provider_id, KAGGLE_QUOTA_CONSENT_VERSION),
            )
            connection.execute(
                """UPDATE provider_access_consents SET enabled=0,user_consent=0,executable_path='',
                   revoked_at=?,updated_at=? WHERE provider_id=?""", (now, now, provider_id)
            )
            connection.execute("DELETE FROM provider_quota_snapshots WHERE provider_id=?", (provider_id,))
    return get_provider_consent(provider_id)


def list_provider_consent_events(provider_id: str = KAGGLE_PROVIDER_ID, *,
                                 limit: int = 20) -> list[dict[str, Any]]:
    if provider_id != KAGGLE_PROVIDER_ID:
        raise CloudQuotaStoreError("Unknown provider consent scope.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise CloudQuotaStoreError("Consent event limit must be between 1 and 100.")
    initialize_store()
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT id,provider_id,event_type,consent_version,created_at
               FROM provider_access_consent_events WHERE provider_id=? ORDER BY id DESC LIMIT ?""",
            (provider_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def save_provider_quota_snapshot(snapshot: Any, provider_id: str = KAGGLE_PROVIDER_ID, *,
                                 expected_executable_path: str | None = None,
                                 expected_consented_at: str | None = None) -> list[dict[str, Any]]:
    if expected_executable_path is not None and not isinstance(expected_executable_path, str):
        raise CloudQuotaStoreError("Expected Kaggle CLI identity is invalid.")
    if expected_consented_at is not None and not isinstance(expected_consented_at, str):
        raise CloudQuotaStoreError("Expected Kaggle consent generation is invalid.")
    if provider_id != KAGGLE_PROVIDER_ID:
        raise CloudQuotaStoreError("Unknown provider quota scope.")
    if not hasattr(snapshot, "observed_at") or not hasattr(snapshot, "refresh_at"):
        raise CloudQuotaStoreError("Quota snapshot has an invalid shape.")
    consent = get_provider_consent(provider_id)
    if not consent["enabled"] or not consent["user_consent"]:
        raise CloudQuotaStoreError("Quota cannot be stored without current provider consent.")
    rows = []
    for resource_name in ("GPU", "TPU"):
        quota = getattr(snapshot, resource_name.lower(), None)
        if quota is None:
            continue
        values = (quota.used_hours, quota.remaining_hours, quota.total_hours)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values):
            raise CloudQuotaStoreError("Quota snapshot contains invalid numeric values.")
        if any(not math.isfinite(v) or v < 0 for v in values):
            raise CloudQuotaStoreError("Quota snapshot contains invalid numeric values.")
        rows.append((resource_name, *(float(v) for v in values)))
    if not rows:
        raise CloudQuotaStoreError("Quota snapshot contains no known GPU or TPU quota.")
    observed_at = snapshot.observed_at.astimezone(timezone.utc).isoformat()
    refresh_at = snapshot.refresh_at.astimezone(timezone.utc).isoformat()
    initialize_store()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        current = connection.execute(
            """SELECT enabled,user_consent,executable_path,consented_at
               FROM provider_access_consents WHERE provider_id=?""", (provider_id,)
        ).fetchone()
        if (current is None or not current["enabled"] or not current["user_consent"]
            or (expected_executable_path is not None and current["executable_path"] != expected_executable_path)
            or (expected_consented_at is not None and current["consented_at"] != expected_consented_at)):
            raise CloudQuotaStoreError("Provider consent or CLI identity changed before quota persistence.")
        connection.execute("DELETE FROM provider_quota_snapshots WHERE provider_id=?", (provider_id,))
        for resource, used, remaining, total in rows:
            connection.execute(
                """INSERT INTO provider_quota_snapshots(
                    provider_id,resource,used_hours,remaining_hours,total_hours,observed_at,refresh_at
                ) VALUES (?,?,?,?,?,?,?)""",
                (provider_id, resource, used, remaining, total, observed_at, refresh_at),
            )
    return list_provider_quota_snapshots(provider_id)


def list_provider_quota_snapshots(provider_id: str = KAGGLE_PROVIDER_ID) -> list[dict[str, Any]]:
    if provider_id != KAGGLE_PROVIDER_ID:
        raise CloudQuotaStoreError("Unknown provider quota scope.")
    consent = get_provider_consent(provider_id)
    if not consent["enabled"] or not consent["user_consent"]:
        return []
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT resource,used_hours,remaining_hours,total_hours,observed_at,refresh_at
               FROM provider_quota_snapshots WHERE provider_id=? ORDER BY resource""",
            (provider_id,),
        ).fetchall()
    return [dict(row) for row in rows]

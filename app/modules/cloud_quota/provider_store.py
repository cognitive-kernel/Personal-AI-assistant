"""Kaggle quota consent and snapshot persistence owned by cloud-quota."""
from __future__ import annotations

import math
import re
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
    database.Migration(2, "oci-provider-consent-and-limit-snapshots", (
        """CREATE TABLE oci_limit_access_consents (
            provider_id TEXT PRIMARY KEY CHECK(provider_id = 'oracle_cloud'),
            enabled INTEGER NOT NULL DEFAULT 0 CHECK(enabled IN (0,1)),
            user_consent INTEGER NOT NULL DEFAULT 0 CHECK(user_consent IN (0,1)),
            executable_path TEXT NOT NULL DEFAULT '',
            config_file TEXT NOT NULL DEFAULT '',
            profile TEXT NOT NULL DEFAULT '',
            region TEXT NOT NULL DEFAULT '',
            compartment_id TEXT NOT NULL DEFAULT '',
            consent_version TEXT NOT NULL DEFAULT 'oci-readonly-limits-v1',
            consented_at TEXT, revoked_at TEXT,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK(enabled = 0 OR (
                user_consent = 1 AND length(trim(executable_path)) > 0
                AND length(trim(config_file)) > 0 AND length(trim(profile)) > 0
                AND length(trim(region)) > 0 AND length(trim(compartment_id)) > 0
                AND consented_at IS NOT NULL
            ))
        )""",
        """CREATE TABLE oci_limit_consent_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id TEXT NOT NULL CHECK(provider_id = 'oracle_cloud'),
            event_type TEXT NOT NULL CHECK(event_type IN ('consent_granted','consent_revoked')),
            consent_version TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE oci_limit_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            provider_id TEXT NOT NULL CHECK(provider_id = 'oracle_cloud'),
            resource_name TEXT NOT NULL,
            limit_value REAL NOT NULL CHECK(limit_value >= 0),
            used_value REAL CHECK(used_value IS NULL OR used_value >= 0),
            available_value REAL CHECK(available_value IS NULL OR available_value >= 0),
            scope_type TEXT NOT NULL DEFAULT '',
            scope_value TEXT NOT NULL DEFAULT '',
            region TEXT NOT NULL,
            observed_at TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(provider_id, resource_name, scope_type, scope_value, observed_at)
        )""",
        "CREATE INDEX idx_oci_limit_consent_events_created ON oci_limit_consent_events(created_at DESC, id DESC)",
        "CREATE INDEX idx_oci_limit_snapshots_latest ON oci_limit_snapshots(provider_id, resource_name, observed_at DESC, id DESC)",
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


OCI_PROVIDER_ID = "oracle_cloud"
OCI_LIMIT_CONSENT_VERSION = "oci-readonly-limits-v1"
_OCI_PROFILE = re.compile(r"[A-Za-z0-9_-]{1,64}")
_OCI_REGION = re.compile(r"[a-z0-9][a-z0-9-]{1,78}[a-z0-9]")
_OCI_OCID = re.compile(r"ocid1\.(?:tenancy|compartment)\.[A-Za-z0-9-]+\.[A-Za-z0-9._-]+")


def get_oci_limit_consent() -> dict[str, Any]:
    initialize_store()
    with database.connection() as connection:
        row = connection.execute(
            """SELECT provider_id,enabled,user_consent,executable_path,config_file,
                      profile,region,compartment_id,consent_version,consented_at,
                      revoked_at,updated_at
               FROM oci_limit_access_consents WHERE provider_id=?""",
            (OCI_PROVIDER_ID,),
        ).fetchone()
    if row is None:
        return {
            "provider_id": OCI_PROVIDER_ID, "enabled": False, "user_consent": False,
            "executable_path": "", "config_file": "", "profile": "", "region": "",
            "compartment_id": "", "consent_version": OCI_LIMIT_CONSENT_VERSION,
            "consented_at": None, "revoked_at": None, "updated_at": None,
        }
    result = dict(row)
    result["enabled"] = bool(result["enabled"])
    result["user_consent"] = bool(result["user_consent"])
    return result


def record_oci_limit_consent(
    *, enabled: bool, user_consent: bool, executable_path: str = "",
    config_file: str = "", profile: str = "", region: str = "",
    compartment_id: str = "",
) -> dict[str, Any]:
    if type(enabled) is not bool or type(user_consent) is not bool:
        raise CloudQuotaStoreError("Consent and enablement must be explicit booleans.")
    if enabled and not user_consent:
        raise CloudQuotaStoreError("OCI access cannot be enabled without explicit user consent.")
    if enabled:
        if not isinstance(executable_path, str) or len(executable_path) > 2048:
            raise CloudQuotaStoreError("A valid absolute OCI CLI executable path is required.")
        if not isinstance(config_file, str) or len(config_file) > 2048:
            raise CloudQuotaStoreError("A valid absolute OCI config file path is required.")
        executable = Path(executable_path).expanduser()
        config = Path(config_file).expanduser()
        if not executable.is_absolute() or not executable.is_file():
            raise CloudQuotaStoreError("A valid absolute OCI CLI executable path is required.")
        if not config.is_absolute() or not config.is_file():
            raise CloudQuotaStoreError("A valid absolute OCI config file path is required.")
        if not isinstance(profile, str) or not _OCI_PROFILE.fullmatch(profile):
            raise CloudQuotaStoreError("OCI profile contains unsupported characters.")
        if not isinstance(region, str) or not _OCI_REGION.fullmatch(region):
            raise CloudQuotaStoreError("OCI region contains unsupported characters.")
        if not isinstance(compartment_id, str) or not _OCI_OCID.fullmatch(compartment_id):
            raise CloudQuotaStoreError("OCI compartment ID must be a valid tenancy/compartment OCID.")
        values = (str(executable), str(config), profile, region, compartment_id)
    else:
        if user_consent:
            raise CloudQuotaStoreError("Revocation must disable access and clear consent.")
        values = ("", "", "", "", "")
    initialize_store()
    now = datetime.now(timezone.utc).isoformat()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            """SELECT enabled,executable_path,config_file,profile,region,compartment_id
               FROM oci_limit_access_consents WHERE provider_id=?""", (OCI_PROVIDER_ID,)
        ).fetchone()
        if enabled:
            changed = existing is None or not bool(existing["enabled"]) or tuple(
                existing[key] for key in ("executable_path","config_file","profile","region","compartment_id")
            ) != values
            if changed:
                connection.execute(
                    """INSERT INTO oci_limit_consent_events(provider_id,event_type,consent_version)
                       VALUES (?,'consent_granted',?)""",
                    (OCI_PROVIDER_ID, OCI_LIMIT_CONSENT_VERSION),
                )
                connection.execute("DELETE FROM oci_limit_snapshots WHERE provider_id=?", (OCI_PROVIDER_ID,))
            connection.execute(
                """INSERT INTO oci_limit_access_consents(
                    provider_id,enabled,user_consent,executable_path,config_file,profile,
                    region,compartment_id,consent_version,consented_at,revoked_at,updated_at
                ) VALUES (?,1,1,?,?,?,?,?,?,?,NULL,?)
                ON CONFLICT(provider_id) DO UPDATE SET
                    enabled=1,user_consent=1,executable_path=excluded.executable_path,
                    config_file=excluded.config_file,profile=excluded.profile,
                    region=excluded.region,compartment_id=excluded.compartment_id,
                    consent_version=excluded.consent_version,
                    consented_at=CASE WHEN oci_limit_access_consents.enabled=1
                        AND oci_limit_access_consents.executable_path=excluded.executable_path
                        AND oci_limit_access_consents.config_file=excluded.config_file
                        AND oci_limit_access_consents.profile=excluded.profile
                        AND oci_limit_access_consents.region=excluded.region
                        AND oci_limit_access_consents.compartment_id=excluded.compartment_id
                        THEN oci_limit_access_consents.consented_at ELSE excluded.consented_at END,
                    revoked_at=NULL,updated_at=excluded.updated_at""",
                (OCI_PROVIDER_ID, *values, OCI_LIMIT_CONSENT_VERSION, now, now),
            )
        elif existing is not None and bool(existing["enabled"]):
            connection.execute(
                """INSERT INTO oci_limit_consent_events(provider_id,event_type,consent_version)
                   VALUES (?,'consent_revoked',?)""",
                (OCI_PROVIDER_ID, OCI_LIMIT_CONSENT_VERSION),
            )
            connection.execute(
                """UPDATE oci_limit_access_consents SET enabled=0,user_consent=0,
                   executable_path='',config_file='',profile='',region='',compartment_id='',
                   revoked_at=?,updated_at=? WHERE provider_id=?""",
                (now, now, OCI_PROVIDER_ID),
            )
            connection.execute("DELETE FROM oci_limit_snapshots WHERE provider_id=?", (OCI_PROVIDER_ID,))
    return get_oci_limit_consent()


def list_oci_limit_consent_events(*, limit: int = 20) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise CloudQuotaStoreError("OCI consent event limit must be between 1 and 100.")
    initialize_store()
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT id,provider_id,event_type,consent_version,created_at
               FROM oci_limit_consent_events WHERE provider_id=? ORDER BY id DESC LIMIT ?""",
            (OCI_PROVIDER_ID, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def save_oci_limit_snapshot(snapshot: Any, *, expected_consent: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    expected_keys = ("executable_path","config_file","profile","region","compartment_id","consented_at")
    if expected_consent is not None and (
        not isinstance(expected_consent, dict)
        or any(not isinstance(expected_consent.get(key), str) for key in expected_keys)
    ):
        raise CloudQuotaStoreError("Expected OCI consent scope is invalid.")
    if not hasattr(snapshot, "observed_at") or not hasattr(snapshot, "region") or not hasattr(snapshot, "limits"):
        raise CloudQuotaStoreError("OCI limit snapshot has an invalid shape.")
    if not isinstance(snapshot.observed_at, datetime) or snapshot.observed_at.tzinfo is None or snapshot.observed_at.utcoffset() is None:
        raise CloudQuotaStoreError("OCI limit snapshot requires a timezone-aware observation time.")
    consent = get_oci_limit_consent()
    if not consent["enabled"] or not consent["user_consent"]:
        raise CloudQuotaStoreError("OCI limit snapshot cannot be stored without current consent.")
    if expected_consent is not None and any(
        consent.get(key) != expected_consent[key] for key in expected_keys
    ):
        raise CloudQuotaStoreError("OCI consent scope changed before limit snapshot persistence.")
    if snapshot.region != consent["region"]:
        raise CloudQuotaStoreError("OCI snapshot region does not match the consented region.")
    if not isinstance(snapshot.limits, (list, tuple)) or not snapshot.limits:
        raise CloudQuotaStoreError("OCI limit snapshot contains no limits.")
    rows = []
    for item in snapshot.limits:
        name = getattr(item, "name", None)
        value, used, available = (getattr(item, key, None) for key in ("value","used","available"))
        scope_type = getattr(item, "scope_type", None) or ""
        scope_value = getattr(item, "scope_value", None) or ""
        if not isinstance(name, str) or not name.strip() or len(name) > 200:
            raise CloudQuotaStoreError("OCI limit name is invalid.")
        normalized = {}
        for field, number in (("value",value),("used",used),("available",available)):
            if number is None and field != "value":
                normalized[field] = None
                continue
            if isinstance(number, bool) or not isinstance(number,(int,float)):
                raise CloudQuotaStoreError(f"OCI limit {field} must be finite and non-negative.")
            try:
                finite = math.isfinite(float(number))
            except (OverflowError, TypeError, ValueError):
                finite = False
            if not finite or number < 0:
                raise CloudQuotaStoreError(f"OCI limit {field} must be finite and non-negative.")
            normalized[field] = float(number)
        if not isinstance(scope_type,str) or not isinstance(scope_value,str):
            raise CloudQuotaStoreError("OCI limit scope fields must be strings.")
        rows.append((name.strip(),normalized["value"],normalized["used"],
                     normalized["available"],scope_type[:80],scope_value[:200]))
    observed_at = snapshot.observed_at.astimezone(timezone.utc).isoformat()
    initialize_store()
    with database.connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        current = connection.execute(
            """SELECT enabled,user_consent,executable_path,config_file,profile,region,
                      compartment_id,consented_at FROM oci_limit_access_consents WHERE provider_id=?""",
            (OCI_PROVIDER_ID,),
        ).fetchone()
        if (current is None or not current["enabled"] or not current["user_consent"]
            or current["region"] != snapshot.region
            or (expected_consent is not None and any(current[key] != expected_consent[key] for key in expected_keys))):
            raise CloudQuotaStoreError("OCI consent scope changed before limit snapshot persistence.")
        connection.execute("DELETE FROM oci_limit_snapshots WHERE provider_id=?", (OCI_PROVIDER_ID,))
        for name,value,used,available,scope_type,scope_value in rows:
            connection.execute(
                """INSERT INTO oci_limit_snapshots(provider_id,resource_name,limit_value,used_value,
                   available_value,scope_type,scope_value,region,observed_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (OCI_PROVIDER_ID,name,value,used,available,scope_type,scope_value,snapshot.region,observed_at),
            )
    return list_oci_limit_snapshots()


def list_oci_limit_snapshots() -> list[dict[str, Any]]:
    consent = get_oci_limit_consent()
    if not consent["enabled"] or not consent["user_consent"]:
        return []
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT resource_name,limit_value,used_value,available_value,scope_type,scope_value,region,observed_at
               FROM oci_limit_snapshots WHERE provider_id=?
               ORDER BY resource_name,scope_type,scope_value""", (OCI_PROVIDER_ID,)
        ).fetchall()
    return [dict(row) for row in rows]



def import_legacy_cloud_resources(source_path: str) -> dict[str, int]:
    """Idempotently transfer Kaggle and OCI consent/audit/snapshots from Cloud Resources."""
    initialize_store()
    source_uri = Path(source_path).resolve().as_uri() + "?mode=ro"
    specifications = {
        "provider_access_consents": (
            ("provider_id","enabled","user_consent","executable_path","consent_version","consented_at","revoked_at","updated_at"),
            "provider_id",
        ),
        "provider_access_consent_events": (
            ("id","provider_id","event_type","consent_version","created_at"),
            "id",
        ),
        "provider_quota_snapshots": (
            ("id","provider_id","resource","used_hours","remaining_hours","total_hours","observed_at","refresh_at","created_at"),
            "id",
        ),
        "oci_limit_access_consents": (
            ("provider_id","enabled","user_consent","executable_path","config_file","profile","region","compartment_id","consent_version","consented_at","revoked_at","updated_at"),
            "provider_id",
        ),
        "oci_limit_consent_events": (
            ("id","provider_id","event_type","consent_version","created_at"),
            "id",
        ),
        "oci_limit_snapshots": (
            ("id","provider_id","resource_name","limit_value","used_value","available_value","scope_type","scope_value","region","observed_at","created_at"),
            "id",
        ),
    }
    with sqlite3.connect(source_uri, uri=True, timeout=10) as legacy:
        legacy.row_factory = sqlite3.Row
        source_tables = {
            row[0] for row in legacy.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        source_rows = {
            table: (
                legacy.execute(
                    f"SELECT {','.join(columns)} FROM {table} ORDER BY {key}"
                ).fetchall()
                if table in source_tables else []
            )
            for table, (columns, key) in specifications.items()
        }
        sequences = {}
        if "sqlite_sequence" in source_tables:
            for table in (
                "provider_access_consent_events","provider_quota_snapshots",
                "oci_limit_consent_events","oci_limit_snapshots",
            ):
                row = legacy.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
                ).fetchone()
                if row is not None:
                    sequences[table] = int(row[0])
    counts = {table: len(rows) for table, rows in source_rows.items()}
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for table, rows in source_rows.items():
            columns, key = specifications[table]
            column_sql = ",".join(columns)
            placeholders = ",".join("?" for _ in columns)
            for row in rows:
                values = tuple(row[column] for column in columns)
                destination.execute(
                    f"INSERT INTO {table}({column_sql}) VALUES ({placeholders}) ON CONFLICT DO NOTHING",
                    values,
                )
                stored = destination.execute(
                    f"SELECT {column_sql} FROM {table} WHERE {key}=?",
                    (row[key],),
                ).fetchone()
                if stored is None or tuple(stored) != values:
                    raise CloudQuotaStoreError(
                        f"Legacy {table} row conflicts with module-owned Cloud Quota data."
                    )
        for table, sequence in sequences.items():
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)", (table,sequence)
                )
            elif int(current[0]) < sequence:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name=?", (sequence,table)
                )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        violations = destination.execute("PRAGMA foreign_key_check").fetchall()
        if integrity is None or integrity[0] != "ok" or violations:
            raise CloudQuotaStoreError("Cloud Quota database failed integrity validation after import.")
    return counts

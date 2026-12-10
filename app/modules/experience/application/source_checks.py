"""Portable source-evidence revalidation history owned by Experience.

Parent records are read through Experience's own service and public pages are
re-fetched through its versioned Research HTTP client. No Host objects are injected.
"""
from __future__ import annotations

import hashlib
import ipaddress
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from ..infrastructure import database, schema, http_clients
from ..domain.source_urls import normalize_source_url
from . import service as experience

# The public Research port is HTTP in a standalone install and is injected with
# the in-process Research facade by the Host composition adapter.
web_sources = http_clients.research
_normalized_source_url = normalize_source_url

MAX_SOURCES_PER_REFRESH = 3


class SourceCheckError(RuntimeError):
    """A source-check operation failed its contract."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _latest_hash(experience_id: int, source_url: str) -> str | None:
    schema.initialize_store()
    with database.connection() as conn:
        row = conn.execute(
            """SELECT content_sha256 FROM experience_source_checks
               WHERE experience_id=? AND source_url=? AND content_sha256 IS NOT NULL
               ORDER BY checked_at DESC, id DESC LIMIT 1""",
            (experience_id, source_url),
        ).fetchone()
    return str(row["content_sha256"]) if row and row["content_sha256"] else None


def _record(*, experience_id: int, version: int, source_url: str,
            outcome: str, checked_at: str, content_sha256: str | None = None,
            previous_content_sha256: str | None = None, title: str = "",
            error_kind: str = "") -> dict[str, Any]:
    schema.initialize_store()
    with database.connection() as conn:
        cursor = conn.execute(
            """INSERT INTO experience_source_checks(
                   experience_id, experience_version, source_url, outcome,
                   content_sha256, previous_content_sha256, title, error_kind, checked_at
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (experience_id, version, source_url, outcome, content_sha256,
             previous_content_sha256, title[:300], error_kind[:80], checked_at),
        )
        row = conn.execute(
            "SELECT * FROM experience_source_checks WHERE id=?",
            (int(cursor.lastrowid),),
        ).fetchone()
    return dict(row)


def refresh_experience_sources(experience_id: int) -> dict[str, Any]:
    """Re-fetch at most three saved HTTPS sources through Research and persist fingerprints only."""
    if isinstance(experience_id, bool) or not isinstance(experience_id, int) or experience_id < 1:
        raise ValueError("experience_id must be a positive integer.")
    item = experience.get_experience(experience_id)
    normalize_url = _normalized_source_url

    def validate_url(value: str) -> None:
        parsed = urlparse(value)
        host = (parsed.hostname or "").casefold().rstrip(".")
        if (
            parsed.scheme != "https" or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.port not in (None, 443)
            or host == "localhost" or host.endswith(".localhost")
            or host.endswith(".local")
        ):
            raise ValueError("Research source URL must be a public HTTPS URL.")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError("Research source URL must not resolve to a non-public IP address.")

    fetch_document = web_sources.fetch_public_document
    if not isinstance(item, dict):
        raise ValueError("Experience record is invalid.")
    evidence = item.get("source_evidence", [])
    if not isinstance(evidence, list) or not evidence:
        raise ValueError("Experience has no saved source evidence to revalidate.")

    urls: list[tuple[str, str]] = []
    seen: set[str] = set()
    for entry in evidence:
        if not isinstance(entry, dict) or not isinstance(entry.get("url"), str):
            continue
        raw_url = entry["url"]
        try:
            url = normalize_url(raw_url)
        except ValueError:
            url = raw_url[:2048]
        if url in seen:
            continue
        seen.add(url)
        urls.append((url, str(entry.get("claim", ""))[:300]))
        if len(urls) >= MAX_SOURCES_PER_REFRESH:
            break
    if not urls:
        raise ValueError("Experience has no revalidatable source URLs.")

    raw_version = item.get("version", 1)
    if isinstance(raw_version, bool) or not isinstance(raw_version, int) or raw_version < 1:
        raise ValueError("Experience version must be a positive integer.")
    version = raw_version
    checked_at = _now()
    results: list[dict[str, Any]] = []
    for url, title_hint in urls:
        try:
            normalized = normalize_url(url)
            validate_url(normalized)
            host_validator = getattr(web_sources, "_validate_public_url", None)
            if callable(host_validator):
                host_validator(normalized)
        except Exception as exc:
            # The validator is a security boundary: any rejection is fail-closed.
            results.append(_record(
                experience_id=experience_id, version=version, source_url=url,
                outcome="blocked", error_kind=type(exc).__name__, checked_at=checked_at,
            ))
            continue

        previous_hash = _latest_hash(experience_id, normalized)
        try:
            host_fetcher = getattr(web_sources, "_fetch_document", None)
            if callable(host_fetcher) and callable(getattr(web_sources, "_validate_public_url", None)):
                document = host_fetcher(normalized, title_hint, max_chars=6000)
            else:
                document = fetch_document(normalized, title_hint, max_chars=6000)
            if not isinstance(getattr(document, "title", None), str) or not isinstance(getattr(document, "text", None), str):
                raise SourceCheckError("Source fetch returned an invalid document.")
        except SourceCheckError:
            results.append(_record(
                experience_id=experience_id, version=version, source_url=normalized,
                outcome="unavailable", previous_content_sha256=previous_hash,
                error_kind="InvalidDocument", checked_at=checked_at,
            ))
            continue
        except Exception:
            results.append(_record(
                experience_id=experience_id, version=version, source_url=normalized,
                outcome="unavailable", previous_content_sha256=previous_hash,
                error_kind="SourceFetchError", checked_at=checked_at,
            ))
            continue

        fingerprint = hashlib.sha256(
            (document.title.strip() + "\\n" + " ".join(document.text.split())).encode("utf-8")
        ).hexdigest()
        outcome = "baseline" if previous_hash is None else (
            "unchanged" if previous_hash == fingerprint else "changed"
        )
        results.append(_record(
            experience_id=experience_id, version=version, source_url=normalized,
            outcome=outcome, content_sha256=fingerprint,
            previous_content_sha256=previous_hash, title=document.title,
            checked_at=checked_at,
        ))

    counts: dict[str, int] = {}
    for result in results:
        counts[result["outcome"]] = counts.get(result["outcome"], 0) + 1
    return {
        "experience_id": experience_id, "experience_version": version,
        "checked_at": checked_at, "checks": results, "counts": counts,
        "experience_mutated": False, "verified": False,
        "note": "Content fingerprints cover bounded extracted text, not the entire page. Changed or unavailable sources require manual review.",
    }


def list_source_checks(experience_id: int, limit: int = 30) -> list[dict[str, Any]]:
    if isinstance(experience_id, bool) or not isinstance(experience_id, int) or experience_id < 1:
        raise ValueError("experience_id must be a positive integer.")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer.")
    schema.initialize_store()
    with database.connection() as conn:
        rows = conn.execute(
            """SELECT id, experience_id, experience_version, source_url, outcome,
                      content_sha256, previous_content_sha256, title, error_kind, checked_at
               FROM experience_source_checks
               WHERE experience_id=? ORDER BY checked_at DESC, id DESC LIMIT ?""",
            (experience_id, max(1, min(100, limit))),
        ).fetchall()
    return [dict(row) for row in rows]


def import_source_checks_export(export_path: str) -> int:
    """Import a versioned source-check exchange file without opening Learning's database."""
    import json
    from pathlib import Path

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Experience source-check export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Experience source-check export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Experience source-check export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records"}
        or payload.get("format") != "experience-source-check-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > 50000
    ):
        raise ValueError("Experience source-check export contract is unsupported or invalid.")

    columns = (
        "id", "experience_id", "experience_version", "source_url", "outcome",
        "content_sha256", "previous_content_sha256", "title", "error_kind",
        "checked_at", "created_at",
    )
    normalized: list[tuple[Any, ...]] = []
    allowed_outcomes = {"baseline", "unchanged", "changed", "unavailable", "blocked"}
    for record in payload["records"]:
        if not isinstance(record, dict) or set(record) != set(columns):
            raise ValueError("Experience source-check export contains an invalid record shape.")
        if any(
            isinstance(record[key], bool) or not isinstance(record[key], int) or record[key] < 1
            for key in ("id", "experience_id", "experience_version")
        ):
            raise ValueError("Experience source-check export contains invalid identifiers.")
        if not isinstance(record["source_url"], str) or not record["source_url"].strip() or len(record["source_url"]) > 2048:
            raise ValueError("Experience source-check export contains an invalid source URL.")
        if record["outcome"] not in allowed_outcomes:
            raise ValueError("Experience source-check export contains an invalid outcome.")
        for key in ("content_sha256", "previous_content_sha256"):
            value = record[key]
            if value is not None and (
                not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                raise ValueError("Experience source-check export contains an invalid content hash.")
        for key in ("title", "error_kind", "checked_at", "created_at"):
            if not isinstance(record[key], str) or len(record[key]) > 2048:
                raise ValueError("Experience source-check export contains invalid metadata.")
        normalized.append(tuple(record[key] for key in columns))
    if len({row[0] for row in normalized}) != len(normalized):
        raise ValueError("Experience source-check export contains duplicate IDs.")

    schema.initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO experience_source_checks(
                       id,experience_id,experience_version,source_url,outcome,
                       content_sha256,previous_content_sha256,title,error_kind,checked_at,created_at
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                """SELECT id,experience_id,experience_version,source_url,outcome,
                          content_sha256,previous_content_sha256,title,error_kind,checked_at,created_at
                   FROM experience_source_checks WHERE id=?""",
                (values[0],),
            ).fetchone()
            if stored is None or tuple(stored) != values:
                raise RuntimeError("Imported Experience source check conflicts with module-owned history.")
        if normalized:
            max_id = max(row[0] for row in normalized)
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='experience_source_checks'"
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('experience_source_checks',?)",
                    (max_id,),
                )
            elif int(current[0]) < max_id:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='experience_source_checks'",
                    (max_id,),
                )
    return len(normalized)

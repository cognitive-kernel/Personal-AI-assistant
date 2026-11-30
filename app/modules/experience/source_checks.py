"""Portable source-evidence revalidation history owned by Experience.

The package receives parent-record and network operations as callables. It does
not import the host, Research, or any other module.
"""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any, Callable

from . import database, schema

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


def refresh_experience_sources(
    experience_id: int, *,
    get_experience: Callable[[int], dict[str, Any]],
    normalize_url: Callable[[str], str],
    validate_url: Callable[[str], Any],
    fetch_document: Callable[..., Any],
) -> dict[str, Any]:
    """Re-fetch at most three saved HTTPS sources and persist fingerprints only."""
    if isinstance(experience_id, bool) or not isinstance(experience_id, int) or experience_id < 1:
        raise ValueError("experience_id must be a positive integer.")
    item = get_experience(experience_id)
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
        except Exception as exc:
            # The validator is a security boundary: any rejection is fail-closed.
            results.append(_record(
                experience_id=experience_id, version=version, source_url=url,
                outcome="blocked", error_kind=type(exc).__name__, checked_at=checked_at,
            ))
            continue

        previous_hash = _latest_hash(experience_id, normalized)
        try:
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
    database.initialize_store(MIGRATIONS)
    with database.connection() as conn:
        rows = conn.execute(
            """SELECT id, experience_id, experience_version, source_url, outcome,
                      content_sha256, previous_content_sha256, title, error_kind, checked_at
               FROM experience_source_checks
               WHERE experience_id=? ORDER BY checked_at DESC, id DESC LIMIT ?""",
            (experience_id, max(1, min(100, limit))),
        ).fetchall()
    return [dict(row) for row in rows]


def import_legacy_learning_source_checks(source_path: str) -> int:
    """Idempotently transfer the former Learning-owned source-check history."""
    from contextlib import closing
    import sqlite3
    from pathlib import Path

    schema.initialize_store()
    source_uri = Path(source_path).resolve().as_uri() + "?mode=ro"
    columns = (
        "id", "experience_id", "experience_version", "source_url", "outcome",
        "content_sha256", "previous_content_sha256", "title", "error_kind",
        "checked_at", "created_at",
    )
    with closing(sqlite3.connect(source_uri, uri=True, timeout=10)) as legacy:
        legacy.row_factory = sqlite3.Row
        exists = legacy.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='learning_experience_source_checks'"
        ).fetchone()
        if exists is None:
            return 0
        rows = legacy.execute(
            "SELECT " + ",".join(columns) + " FROM learning_experience_source_checks ORDER BY id"
        ).fetchall()
        sequence_row = legacy.execute(
            "SELECT seq FROM sqlite_sequence WHERE name='learning_experience_source_checks'"
        ).fetchone()
        old_sequence = int(sequence_row[0]) if sequence_row else 0

    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for row in rows:
            values = tuple(row[key] for key in columns)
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
                (row["id"],),
            ).fetchone()
            if stored is None or tuple(stored) != values:
                raise RuntimeError("Legacy Experience source check conflicts with module-owned data.")
        if old_sequence:
            current = destination.execute(
                "SELECT seq FROM sqlite_sequence WHERE name='experience_source_checks'"
            ).fetchone()
            if current is None:
                destination.execute(
                    "INSERT INTO sqlite_sequence(name,seq) VALUES ('experience_source_checks',?)",
                    (old_sequence,),
                )
            elif int(current[0]) < old_sequence:
                destination.execute(
                    "UPDATE sqlite_sequence SET seq=? WHERE name='experience_source_checks'",
                    (old_sequence,),
                )
    return len(rows)

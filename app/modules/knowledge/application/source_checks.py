"""Portable factual-source freshness history owned by Knowledge.

Claim records and the network transport are injected ports. The package owns
only its source-check policy and history database; it never imports Host,
Learning, Research, or another module.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from typing import Any, Callable
from urllib.parse import urlparse, urlunparse

from ..infrastructure import database, schema

MAX_SOURCES_PER_CLAIM_REFRESH = 3
_REVIEW_REQUIRED_OUTCOMES = {"changed", "excerpt_missing", "unavailable", "blocked"}


def normalize_https_url(value: str) -> str:
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError("Saved source URL is invalid.")
    parsed = urlparse(value)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        raise ValueError("Only saved HTTPS source URLs can be revalidated.")
    if parsed.username or parsed.password:
        raise ValueError("Saved source URLs containing credentials are blocked.")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Saved source URL has an invalid port.") from exc
    if port not in {None, 443}:
        raise ValueError("Only standard HTTPS ports can be revalidated.")
    return urlunparse(parsed._replace(fragment=""))


def _normalized_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _fingerprint(title: str, text: str) -> str:
    normalized = title.strip() + "\n" + " ".join(text.split())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _record(*, knowledge_id: int, source_ref: str, outcome: str,
            previous_hash: str | None, current_hash: str | None,
            excerpt_hash: str | None, error_kind: str) -> dict[str, Any]:
    schema.initialize_store()
    with database.connection() as connection:
        cursor = connection.execute(
            """INSERT INTO knowledge_source_revalidation_history(
                   knowledge_id, source_ref, outcome, previous_content_sha256,
                   current_content_sha256, evidence_excerpt_sha256, error_kind
               ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (knowledge_id, source_ref, outcome, previous_hash, current_hash,
             excerpt_hash, error_kind[:80]),
        )
        row = connection.execute(
            "SELECT * FROM knowledge_source_revalidation_history WHERE id=?",
            (int(cursor.lastrowid),),
        ).fetchone()
    return dict(row)


def _latest_hash(knowledge_id: int, source_ref: str) -> str | None:
    schema.initialize_store()
    with database.connection() as connection:
        row = connection.execute(
            """SELECT current_content_sha256
               FROM knowledge_source_revalidation_history
               WHERE knowledge_id=? AND source_ref=? AND current_content_sha256 IS NOT NULL
               ORDER BY checked_at DESC, id DESC LIMIT 1""",
            (knowledge_id, source_ref),
        ).fetchone()
    return str(row["current_content_sha256"]) if row else None


def refresh_claim_sources(
    knowledge_id: int, *, confirm: bool,
    get_claim: Callable[[int], dict[str, Any]],
    mark_needs_review: Callable[[int], Any],
    validate_url: Callable[[str], Any],
    fetch_document: Callable[..., Any],
) -> dict[str, Any]:
    """Refresh at most three saved official/source-code URLs; never assert truth."""
    if isinstance(knowledge_id, bool) or not isinstance(knowledge_id, int) or knowledge_id < 1:
        raise ValueError("knowledge_id must be a positive integer.")
    if confirm is not True:
        raise ValueError("Explicit confirmation to fetch saved source URLs is required.")
    claim = get_claim(knowledge_id)
    if not isinstance(claim, dict):
        raise ValueError("Knowledge claim lookup returned an invalid record.")
    evidence = claim.get("evidence")
    if not isinstance(evidence, list):
        raise ValueError("Knowledge claim evidence is invalid.")

    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for entry in evidence:
        if not isinstance(entry, dict):
            continue
        if entry.get("source_type") not in {"official_docs", "source_code"}:
            continue
        raw_url = entry.get("source_ref")
        if not isinstance(raw_url, str):
            continue
        try:
            url = normalize_https_url(raw_url)
        except ValueError:
            url = raw_url[:2048]
        if url in seen:
            continue
        seen.add(url)
        sources.append({
            "source_ref": url,
            "evidence_source_hash": str(entry.get("source_hash") or ""),
            "excerpt": str(entry.get("excerpt") or "")[:6000],
        })
        if len(sources) >= MAX_SOURCES_PER_CLAIM_REFRESH:
            break
    if not sources:
        raise ValueError("Factual claim has no eligible saved HTTPS official/source-code evidence.")

    results: list[dict[str, Any]] = []
    for source in sources:
        source_ref = source["source_ref"]
        excerpt = source["excerpt"]
        excerpt_hash = hashlib.sha256(excerpt.encode("utf-8")).hexdigest() if excerpt else None
        previous_hash = _latest_hash(knowledge_id, source_ref)
        current_hash: str | None = None
        error_kind = ""
        try:
            normalized_url = normalize_https_url(source_ref)
            validate_url(normalized_url)
        except Exception as exc:
            outcome = "blocked"
            error_kind = type(exc).__name__[:80]
        else:
            try:
                document = fetch_document(normalized_url, "", max_chars=6000)
                title = getattr(document, "title", None)
                body = getattr(document, "text", None)
                if not isinstance(title, str) or not isinstance(body, str) or not body.strip():
                    raise ValueError("Fetched source has no readable text.")
                current_hash = _fingerprint(title, body)
                normalized_excerpt = _normalized_text(excerpt)
                normalized_document = _normalized_text(body)
                if not normalized_excerpt or normalized_excerpt not in normalized_document:
                    outcome = "excerpt_missing"
                elif previous_hash is None:
                    outcome = "baseline"
                elif previous_hash == current_hash:
                    outcome = "unchanged"
                else:
                    outcome = "changed"
            except Exception as exc:
                outcome = "unavailable"
                error_kind = type(exc).__name__[:80]
        results.append(_record(
            knowledge_id=knowledge_id, source_ref=source_ref, outcome=outcome,
            previous_hash=previous_hash, current_hash=current_hash,
            excerpt_hash=excerpt_hash, error_kind=error_kind,
        ))

    needs_review = any(item["outcome"] in _REVIEW_REQUIRED_OUTCOMES for item in results)
    if needs_review:
        mark_needs_review(knowledge_id)
    return {
        "knowledge_id": knowledge_id, "checks": results,
        "counts": dict(Counter(item["outcome"] for item in results)),
        "needs_review": needs_review,
        "lifecycle_status": "needs_review" if needs_review else str(claim.get("lifecycle_status", "")),
        "evidence_level": str(claim.get("evidence_level", "")),
        "verified": False,
        "note": "Source checks are freshness signals only. They never prove truth or promote an evidence level.",
    }


def list_source_checks(
    knowledge_id: int, limit: int = 50, *,
    get_claim: Callable[[int], dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if isinstance(knowledge_id, bool) or not isinstance(knowledge_id, int) or knowledge_id < 1:
        raise ValueError("knowledge_id must be a positive integer.")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200.")
    if get_claim is not None:
        get_claim(knowledge_id)
    schema.initialize_store()
    with database.connection() as connection:
        rows = connection.execute(
            """SELECT id, knowledge_id, source_ref, outcome, previous_content_sha256,
                      current_content_sha256, evidence_excerpt_sha256, error_kind, checked_at
               FROM knowledge_source_revalidation_history
               WHERE knowledge_id=? ORDER BY checked_at DESC, id DESC LIMIT ?""",
            (knowledge_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


def import_source_checks_export(export_path: str) -> int:
    """Import versioned source-check history without opening the Learning database."""
    import json
    from pathlib import Path

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Knowledge source-check export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 10 * 1024 * 1024:
        raise ValueError("Knowledge source-check export must be a regular file no larger than 10 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Knowledge source-check export is not valid UTF-8 JSON.") from exc
    columns = (
        "id", "knowledge_id", "source_ref", "outcome", "previous_content_sha256",
        "current_content_sha256", "evidence_excerpt_sha256", "error_kind", "checked_at",
    )
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records"}
        or payload.get("format") != "knowledge-source-check-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or len(payload["records"]) > 50000
    ):
        raise ValueError("Knowledge source-check export contract is unsupported or invalid.")

    normalized: list[tuple[Any, ...]] = []
    for record in payload["records"]:
        if not isinstance(record, dict) or set(record) != set(columns):
            raise ValueError("Knowledge source-check export contains an invalid record shape.")
        if any(
            isinstance(record[key], bool) or not isinstance(record[key], int) or record[key] < 1
            for key in ("id", "knowledge_id")
        ):
            raise ValueError("Knowledge source-check export contains invalid identifiers.")
        if not isinstance(record["source_ref"], str) or not record["source_ref"].strip() or len(record["source_ref"]) > 2048:
            raise ValueError("Knowledge source-check export contains an invalid source reference.")
        if not isinstance(record["outcome"], str) or not record["outcome"].strip() or len(record["outcome"]) > 40:
            raise ValueError("Knowledge source-check export contains an invalid outcome.")
        for key in ("previous_content_sha256", "current_content_sha256", "evidence_excerpt_sha256"):
            value = record[key]
            if value is not None and (
                not isinstance(value, str) or len(value) != 64
                or any(char not in "0123456789abcdef" for char in value)
            ):
                raise ValueError("Knowledge source-check export contains an invalid hash.")
        if not isinstance(record["error_kind"], str) or len(record["error_kind"]) > 100:
            raise ValueError("Knowledge source-check export contains an invalid error kind.")
        if not isinstance(record["checked_at"], str) or not record["checked_at"].strip() or len(record["checked_at"]) > 64:
            raise ValueError("Knowledge source-check export contains an invalid timestamp.")
        normalized.append(tuple(record[key] for key in columns))
    if len({row[0] for row in normalized}) != len(normalized):
        raise ValueError("Knowledge source-check export contains duplicate IDs.")

    schema.initialize_store()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized:
            destination.execute(
                """INSERT INTO knowledge_source_revalidation_history(
                       id,knowledge_id,source_ref,outcome,previous_content_sha256,
                       current_content_sha256,evidence_excerpt_sha256,error_kind,checked_at
                   ) VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                values,
            )
            copied = destination.execute(
                """SELECT knowledge_id,source_ref,outcome,previous_content_sha256,
                          current_content_sha256,evidence_excerpt_sha256,error_kind,checked_at
                   FROM knowledge_source_revalidation_history WHERE id=?""",
                (values[0],),
            ).fetchone()
            if copied is None or tuple(copied) != values[1:]:
                raise RuntimeError("Imported Knowledge source check conflicts with module-owned history.")
    return len(normalized)

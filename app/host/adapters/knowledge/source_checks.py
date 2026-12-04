"""Host adapter for Knowledge-owned factual source revalidation history."""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from .... import factual_knowledge, web_sources
from ....modules.knowledge import repository as knowledge_repository
from ....modules.knowledge import source_checks as knowledge_source_checks


MAX_SOURCES_PER_CLAIM_REFRESH = knowledge_source_checks.MAX_SOURCES_PER_CLAIM_REFRESH


class SourcePolicyRejected(ValueError):
    pass


_NORMALIZE = knowledge_source_checks.normalize_https_url


def _normalized_https_url(value: str) -> str:
    return _NORMALIZE(value)


def _get_claim(knowledge_id: int) -> dict[str, Any]:
    with knowledge_repository.connection() as connection:
        row = connection.execute(
            """SELECT id, lifecycle_status, evidence_level
               FROM factual_knowledge WHERE id=?""",
            (knowledge_id,),
        ).fetchone()
        if row is None:
            raise KeyError(knowledge_id)
        evidence = connection.execute(
            """SELECT source_type, source_ref, source_hash, excerpt
               FROM factual_evidence WHERE knowledge_id=? ORDER BY id""",
            (knowledge_id,),
        ).fetchall()
    return {**dict(row), "evidence": [dict(item) for item in evidence]}


def _mark_needs_review(knowledge_id: int) -> None:
    with knowledge_repository.connection() as connection:
        row = connection.execute(
            "SELECT lifecycle_status FROM factual_knowledge WHERE id=?",
            (knowledge_id,),
        ).fetchone()
        if row is None:
            raise KeyError(knowledge_id)
        if row["lifecycle_status"] == "active":
            factual_knowledge.transition_lifecycle(connection, knowledge_id, "needs_review")


def _validate_public_url(url: str) -> None:
    try:
        web_sources._validate_public_url(url)
    except Exception as exc:
        raise SourcePolicyRejected(str(exc)) from exc


def _fetch_document(url: str, _user_agent: str, *, max_chars: int):
    host = urlparse(url).hostname or "public source"
    return web_sources._fetch_document(url, host, max_chars=max_chars)


def list_refresh_queue(limit: int = 50) -> list[dict[str, Any]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("limit must be between 1 and 200.")
    with knowledge_repository.connection() as connection:
        rows = connection.execute(
            """SELECT k.id, k.claim, k.domain_name, k.environment_name,
                      k.environment_version, k.evidence_level, k.lifecycle_status,
                      k.risk_level, k.updated_at
               FROM factual_knowledge AS k
               WHERE k.lifecycle_status='active'
                 AND EXISTS (
                     SELECT 1 FROM factual_evidence AS e
                     WHERE e.knowledge_id=k.id
                       AND e.source_type IN ('official_docs','source_code')
                       AND e.source_ref LIKE 'https://%'
                 )
               ORDER BY k.updated_at, k.id LIMIT ?""",
            (limit,),
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            evidence = connection.execute(
                """SELECT source_type, source_ref, source_hash, excerpt
                   FROM factual_evidence WHERE knowledge_id=?
                     AND source_type IN ('official_docs','source_code')
                     AND source_ref LIKE 'https://%' ORDER BY id""",
                (item["id"],),
            ).fetchall()
            item["evidence"] = [dict(source) for source in evidence]
            items.append(item)
    return items


def refresh_claim_sources(knowledge_id: int, *, confirm: bool) -> dict[str, Any]:
    return knowledge_source_checks.refresh_claim_sources(
        knowledge_id,
        confirm=confirm,
        get_claim=_get_claim,
        mark_needs_review=_mark_needs_review,
        validate_url=_validate_public_url,
        fetch_document=_fetch_document,
    )


def list_source_checks(knowledge_id: int, limit: int = 50) -> list[dict[str, Any]]:
    return knowledge_source_checks.list_source_checks(
        knowledge_id, limit=limit, get_claim=_get_claim,
    )

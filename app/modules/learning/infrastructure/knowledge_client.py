"""Loopback-only HTTP client for the optional Knowledge claim-review contract v1."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_ENDPOINT = "/api/factual-knowledge/v1/claim-review"
_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024


def _unavailable(reason: str) -> dict[str, Any]:
    return {
        "passed": False,
        "overall": "insufficient_evidence",
        "claims": [],
        "source_conflicts": [],
        "error": reason,
    }


def _loopback_origin(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        try:
            is_loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            is_loopback = hostname.casefold() == "localhost"
        if not is_loopback:
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def maintain_factual_knowledge(
    *, source_check_limit: int = 2, extension_days: int = 30, deadline_limit: int = 100
) -> int:
    """Request bounded Knowledge-owned maintenance; unavailable service is a no-op."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if base_url is None:
        return 0
    if (
        isinstance(source_check_limit, bool) or not isinstance(source_check_limit, int) or not 1 <= source_check_limit <= 10
        or isinstance(extension_days, bool) or not isinstance(extension_days, int) or not 1 <= extension_days <= 365
        or isinstance(deadline_limit, bool) or not isinstance(deadline_limit, int) or not 1 <= deadline_limit <= 500
    ):
        return 0
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    payload = {
        "contract_version": 1, "source_check_limit": source_check_limit,
        "extension_days": extension_days, "deadline_limit": deadline_limit,
    }
    request = Request(
        base_url + "/api/factual-knowledge/v1/maintenance",
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json", "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return 0
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return 0
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
        return 0
    source_checks, deadline_reviews = envelope.get("source_checks"), envelope.get("deadline_reviews")
    if any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in (source_checks, deadline_reviews)):
        return 0
    return source_checks + deadline_reviews


def estimate_review_prompt_tokens(question: str, sources: list[dict[str, Any]]) -> int:
    """Conservative Learning-side budget estimate without importing Knowledge internals."""
    if not isinstance(question, str) or not question.strip() or not isinstance(sources, list) or not sources:
        return 0
    source_chars = 0
    for source in sources[:8]:
        if not isinstance(source, dict):
            continue
        source_chars += sum(
            len(str(source.get(key, ""))) for key in ("url", "title", "content")
        )
    # Reserve a 10k-character answer and a conservative system/schema envelope.
    return max(1, (len(question) + source_chars + 13000 + 1) // 2)


def retrieve_factual_knowledge(
    query: str,
    *,
    domain: str,
    environment_name: str,
    environment_version: str,
) -> list[dict[str, Any]]:
    """Retrieve bounded, eligible Knowledge records over the versioned HTTP contract."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if base_url is None or (
        not isinstance(query, str) or not query.strip() or len(query) > 3000
        or not isinstance(domain, str) or not domain.strip() or len(domain) > 100
        or not isinstance(environment_name, str) or not environment_name.strip() or len(environment_name) > 100
        or not isinstance(environment_version, str) or not environment_version.strip() or len(environment_version) > 100
        or domain != environment_name
    ):
        return []
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    payload = {
        "contract_version": 1, "query": query, "domain": domain,
        "environment_name": environment_name, "environment_version": environment_version,
    }
    request = Request(
        base_url + "/api/factual-knowledge/v1/retrieval",
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json", "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return []
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return []
    items = envelope.get("items") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict) or envelope.get("contract_version") != 1
        or not isinstance(items, list) or len(items) > 3
    ):
        return []
    safe: list[dict[str, Any]] = []
    for item in items:
        if (
            not isinstance(item, dict)
            or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int) or item["id"] < 1
            or not isinstance(item.get("claim"), str) or not item["claim"].strip() or len(item["claim"]) > 1000
            or item.get("status") != "eligible_verified_factual_knowledge"
            or not isinstance(item.get("sources"), list) or len(item["sources"]) > 3
            or not isinstance(item.get("passing_tests"), list) or len(item["passing_tests"]) > 3
        ):
            return []
        safe.append(item)
    return safe


def persist_reviewed_claims(
    *,
    topic: str,
    environment_name: str,
    environment_version: str,
    version_specificity: str,
    reviewer: str,
    sources: list[dict[str, Any]],
    claims: list[dict[str, Any]],
) -> int:
    """Persist reviewed claims through Knowledge's versioned HTTP contract."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if base_url is None or not isinstance(topic, str) or not topic.strip() or len(topic) > 300:
        return 0
    if not isinstance(sources, list) or not 1 <= len(sources) <= 3 or not isinstance(claims, list) or len(claims) > 30:
        return 0
    safe_sources = []
    for source in sources:
        if not isinstance(source, dict):
            return 0
        url, content = source.get("url"), source.get("content")
        if not isinstance(url, str) or not url.startswith("https://") or not isinstance(content, str) or not 40 <= len(content) <= 2500:
            return 0
        safe_sources.append({"url": url, "title": str(source.get("title", ""))[:250], "content": content})
    safe_claims = []
    for claim in claims:
        if not isinstance(claim, dict) or not isinstance(claim.get("claim"), str) or not claim["claim"].strip():
            continue
        urls = claim.get("evidence_urls", [])
        quotes = claim.get("evidence_quotes", [])
        safe_claims.append({
            "claim": claim["claim"][:1000],
            "evidence_urls": [url for url in urls[:8] if isinstance(url, str)] if isinstance(urls, list) else [],
            "evidence_quotes": [item for item in quotes[:10] if isinstance(item, dict)] if isinstance(quotes, list) else [],
        })
    payload = {
        "contract_version": 1, "topic": topic,
        "environment_name": environment_name, "environment_version": environment_version,
        "version_specificity": version_specificity, "reviewer": str(reviewer or "unknown")[:120],
        "sources": safe_sources, "claims": safe_claims,
    }
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    request = Request(
        base_url + "/api/factual-knowledge/v1/claims/persist-reviewed",
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json", "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return 0
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return 0
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
        return 0
    count = envelope.get("persisted_claim_count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 0 or count > len(safe_claims):
        return 0
    return count


def review_answer_claims(
    question: str,
    answer: str,
    sources: list[dict[str, Any]],
    *,
    model_override: str | None = None,
) -> dict[str, Any]:
    """Call Knowledge over HTTP; absent, disabled, or invalid services fail closed."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if base_url is None:
        return _unavailable("knowledge_service_disabled_or_invalid_endpoint")
    if (
        not isinstance(question, str) or not question.strip() or len(question) > 3000
        or not isinstance(answer, str) or not answer.strip() or len(answer) > 10000
        or not isinstance(sources, list) or not 1 <= len(sources) <= 8
    ):
        return _unavailable("invalid_claim_review_request")
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    payload = {
        "contract_version": 1,
        "question": question,
        "answer": answer,
        "sources": sources,
        "model_override": model_override,
    }
    request = Request(
        base_url + _ENDPOINT,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return _unavailable("knowledge_service_response_too_large")
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return _unavailable("knowledge_service_unavailable")
    if (
        not isinstance(envelope, dict)
        or set(envelope) != {"contract_version", "result"}
        or envelope.get("contract_version") != 1
        or not isinstance(envelope.get("result"), dict)
    ):
        return _unavailable("knowledge_service_contract_mismatch")
    result = envelope["result"]
    if (
        not isinstance(result.get("passed"), bool)
        or result.get("overall") not in {"supported", "contradicted", "insufficient_evidence"}
        or not isinstance(result.get("claims"), list)
        or len(result["claims"]) > 30
    ):
        return _unavailable("knowledge_service_invalid_result")
    return result



def search_knowledge(query: str, *, limit: int = 3) -> list[dict[str, Any]]:
    """Search the Knowledge-owned source index through its versioned HTTP contract."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if (
        base_url is None
        or not isinstance(query, str)
        or not query.strip()
        or len(query) > 500
        or isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= 3
    ):
        return []
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    payload = {"contract_version": 1, "query": query, "limit": limit}
    request = Request(
        base_url + "/api/knowledge/v1/sources/search",
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            return []
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return []
    results = envelope.get("results") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict)
        or set(envelope) != {"contract_version", "query", "results"}
        or envelope.get("contract_version") != 1
        or envelope.get("query") != query
        or not isinstance(results, list)
        or len(results) > limit
    ):
        return []
    allowed_hosts = {"learn.microsoft.com", "www.w3schools.com", "microsoft.github.io"}
    safe: list[dict[str, Any]] = []
    for item in results:
        if not isinstance(item, dict):
            return []
        url = item.get("url")
        try:
            parsed = urlsplit(url) if isinstance(url, str) else None
            valid_port = parsed is not None and parsed.port in (None, 443)
        except ValueError:
            valid_port = False
            parsed = None
        if (
            isinstance(item.get("chunk_id"), bool)
            or not isinstance(item.get("chunk_id"), int)
            or item["chunk_id"] < 1
            or isinstance(item.get("source_id"), bool)
            or not isinstance(item.get("source_id"), int)
            or item["source_id"] < 1
            or not isinstance(item.get("title"), str)
            or not item["title"].strip()
            or len(item["title"]) > 300
            or parsed is None
            or parsed.scheme != "https"
            or parsed.hostname not in allowed_hosts
            or not valid_port
            or not isinstance(item.get("content"), str)
            or not item["content"].strip()
            or len(item["content"]) > 1800
            or item.get("retrieval") != "sqlite_fts5"
        ):
            return []
        safe.append({
            "chunk_id": item["chunk_id"],
            "source_id": item["source_id"],
            "title": item["title"],
            "url": url,
            "content": item["content"],
            "retrieval": "sqlite_fts5",
        })
    return safe

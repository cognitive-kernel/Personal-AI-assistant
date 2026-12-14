"""Research-owned loopback HTTP client for the versioned Knowledge contracts."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024
_REVIEW_PATH = "/api/factual-knowledge/v1/claim-review"
_RETRIEVAL_PATH = "/api/factual-knowledge/v1/retrieval"


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"} or not hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
            or port == 0
        ):
            return None
        try:
            loopback = ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            loopback = hostname.casefold() == "localhost"
        return f"{parsed.scheme}://{parsed.netloc}" if loopback else None
    except ValueError:
        return None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _post(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    request = Request(
        base + path,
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
            return None
        result = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return None
    if not isinstance(result, dict) or result.get("contract_version") != 1:
        return None
    return result


def review_answer_claims(
    question: str, answer: str, sources: list[dict[str, Any]],
    *, model_override: str | None = None,
) -> dict[str, Any]:
    """Review claims through Knowledge; an unavailable provider fails closed."""
    if (
        not isinstance(question, str) or not question.strip() or len(question) > 3000
        or not isinstance(answer, str) or not answer.strip() or len(answer) > 10000
        or not isinstance(sources, list) or not 1 <= len(sources) <= 8
    ):
        return {"passed": False, "overall": "insufficient_evidence", "claims": [], "error": "invalid_claim_review_request"}
    envelope = _post(_REVIEW_PATH, {
        "contract_version": 1, "question": question, "answer": answer,
        "sources": sources, "model_override": model_override,
    })
    result = envelope.get("result") if isinstance(envelope, dict) else None
    if (
        not isinstance(result, dict) or not isinstance(result.get("passed"), bool)
        or result.get("overall") not in {"supported", "contradicted", "insufficient_evidence"}
        or not isinstance(result.get("claims"), list) or len(result["claims"]) > 30
    ):
        return {"passed": False, "overall": "insufficient_evidence", "claims": [], "error": "knowledge_service_unavailable"}
    return result


def retrieve_factual_knowledge_context(
    query: str, *, domain: str, environment_name: str, environment_version: str,
) -> list[dict[str, Any]]:
    """Retrieve only bounded, validated factual context for one exact environment."""
    if (
        not isinstance(query, str) or not query.strip() or len(query) > 3000
        or not isinstance(domain, str) or not domain.strip()
        or domain != environment_name
        or not isinstance(environment_version, str) or not environment_version.strip()
    ):
        return []
    envelope = _post(_RETRIEVAL_PATH, {
        "contract_version": 1, "query": query[:3000], "domain": domain,
        "environment_name": environment_name, "environment_version": environment_version,
    })
    items = envelope.get("items") if isinstance(envelope, dict) else None
    if not isinstance(items, list) or len(items) > 3:
        return []
    validated: list[dict[str, Any]] = []
    for item in items:
        if (
            not isinstance(item, dict)
            or isinstance(item.get("id"), bool) or not isinstance(item.get("id"), int) or item["id"] < 1
            or not isinstance(item.get("claim"), str) or len(item["claim"]) > 1000
            or not isinstance(item.get("sources"), list) or not 1 <= len(item["sources"]) <= 3
            or not isinstance(item.get("passing_tests"), list) or not 1 <= len(item["passing_tests"]) <= 3
            or not isinstance(item.get("relations"), list) or len(item["relations"]) > 12
            or item.get("status") != "eligible_verified_factual_knowledge"
        ):
            return []
        for source in item["sources"]:
            if (
                not isinstance(source, dict) or not isinstance(source.get("url"), str)
                or not source["url"].startswith("https://")
                or not isinstance(source.get("sha256"), str) or len(source["sha256"]) > 100
                or not isinstance(source.get("excerpt"), str) or len(source["excerpt"]) > 1000
            ):
                return []
        for test in item["passing_tests"]:
            if (
                not isinstance(test, dict) or not isinstance(test.get("name"), str)
                or not isinstance(test.get("environment"), str)
                or not isinstance(test.get("result"), str)
            ):
                return []
        validated.append(dict(item))
    return validated

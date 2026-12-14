"""Research-owned HTTP client for the versioned Experience API."""
from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_TIMEOUT = 4.0
_MAX_BYTES = 2_000_000


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    raw = os.environ.get("EXPERIENCE_API_BASE_URL", "http://127.0.0.1:8000").strip()
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return None
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            return None
        host = parsed.hostname.lower()
        loopback = host in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme == "http" and not loopback and os.environ.get("EXPERIENCE_API_ALLOW_REMOTE_HTTP") != "1":
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def _request(method: str, path: str, *, params: dict[str, Any] | None = None, payload: dict[str, Any] | None = None):
    origin = _origin()
    if origin is None:
        return None
    query = urlencode({key: value for key, value in (params or {}).items() if value is not None})
    url = f"{origin}{path}" + (f"?{query}" if query else "")
    token = os.environ.get("EXPERIENCE_API_TOKEN", "").strip()
    headers = {"Accept": "application/json", "X-Contract-Version": "1"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None, headers=headers, method=method)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        return result if isinstance(result, dict) else None
    except (HTTPError, URLError, TimeoutError, OSError, ValueError, TypeError, json.JSONDecodeError):
        return None


def search_relevant_experiences(query: str, *, limit: int = 3) -> list[dict[str, Any]]:
    result = _request("GET", "/api/experience/v1/experiences/search", params={"query": query[:4000], "limit": min(max(limit, 1), 20)})
    if not result:
        return []
    verified = result.get("verified", [])
    return verified[:limit] if isinstance(verified, list) else []


def search_relevant_failures(query: str, *, limit: int = 3) -> list[dict[str, Any]]:
    result = _request("GET", "/api/experience/v1/failures/search", params={"query": query[:4000], "limit": min(max(limit, 1), 20)})
    items = result.get("items", []) if result else []
    return items[:limit] if isinstance(items, list) else []


def list_experiences(*, topic: str, limit: int = 100) -> list[dict[str, Any]]:
    result = _request("GET", "/api/experience/v1/experiences", params={"topic": topic[:300], "limit": min(max(limit, 1), 500)})
    items = result.get("items", []) if result else []
    return items if isinstance(items, list) else []


def create_experience(topic: str, problem: str, hypothesis: str) -> dict[str, Any] | None:
    result = _request("POST", "/api/experience/v1/experiences", payload={"topic": topic[:300], "problem": problem[:10000], "hypothesis": hypothesis[:5000]})
    item = result.get("experience") if result else None
    return item if isinstance(item, dict) else None


def update_experience(experience_id: int, *, status: str, source_evidence: list[dict[str, Any]], takeaway: str) -> dict[str, Any] | None:
    if isinstance(experience_id, bool) or not isinstance(experience_id, int) or experience_id < 1:
        return None
    result = _request("PATCH", f"/api/experience/v1/experiences/{experience_id}", payload={"status": status, "source_evidence": source_evidence[:50], "takeaway": takeaway[:10000]})
    item = result.get("experience") if result else None
    return item if isinstance(item, dict) else None


def is_enabled() -> bool:
    result = _request("GET", "/api/experience/v1/consent")
    consent = result.get("consent") if result else None
    return isinstance(consent, dict) and consent.get("enabled") is True

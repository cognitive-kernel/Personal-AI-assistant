"""Learning-owned HTTP client for the optional Research source contract v1."""
from __future__ import annotations

import ipaddress
import json
import os
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from typing import Any

_BASE = "/api/research/v1"
_TIMEOUT_SECONDS = 12.0
_MAX_BYTES = 1024 * 1024


class ResearchUnavailable(RuntimeError):
    """Research source discovery or retrieval is disabled or unavailable."""


@dataclass(frozen=True)
class SourceDocument:
    url: str
    title: str
    text: str
    publication_date: str | None = None
    last_updated: str | None = None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    try:
        parsed = urlsplit(os.environ.get("RESEARCH_API_BASE_URL", "").strip())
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


def _request(path: str, payload: dict[str, Any]) -> dict[str, Any] | None:
    base = _origin()
    if base is None:
        return None
    token = os.environ.get("RESEARCH_API_TOKEN", "").strip()
    request = Request(
        base + _BASE + path,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(_NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return None
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
        return None
    return envelope


def _document(value: Any, *, max_chars: int = 6000) -> SourceDocument | None:
    if not isinstance(value, dict):
        return None
    url, title, content = value.get("url"), value.get("title"), value.get("text")
    publication_date, last_updated = value.get("publication_date"), value.get("last_updated")
    if (
        not isinstance(url, str) or not url.strip() or len(url) > 2048
        or not isinstance(title, str) or len(title) > 500
        or not isinstance(content, str) or len(content) > max_chars
        or publication_date is not None and not isinstance(publication_date, str)
        or last_updated is not None and not isinstance(last_updated, str)
    ):
        return None
    return SourceDocument(url, title, content, publication_date, last_updated)


def discover_sources(query: str, *, limit: int = 3) -> list[SourceDocument]:
    if not isinstance(query, str) or not query.strip() or len(query) > 1000:
        return []
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 5:
        return []
    envelope = _request("/sources/discover", {
        "contract_version": 1, "query": query.strip(), "limit": limit,
    })
    values = envelope.get("sources") if isinstance(envelope, dict) else None
    if not isinstance(values, list) or len(values) > limit:
        return []
    documents = [_document(value) for value in values]
    if any(value is None for value in documents):
        return []
    return [value for value in documents if value is not None]


def fetch_public_document(
    url: str, title_hint: str = "", *, max_chars: int = 6000,
) -> SourceDocument:
    if (
        not isinstance(url, str) or not url.strip() or len(url) > 2048
        or not isinstance(title_hint, str) or len(title_hint) > 200
        or isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 500 <= max_chars <= 100000
    ):
        raise ResearchUnavailable("Research source request is invalid.")
    envelope = _request("/sources/fetch", {
        "contract_version": 1, "url": url, "title_hint": title_hint, "max_chars": max_chars,
    })
    value = envelope.get("source") if isinstance(envelope, dict) else None
    document = _document(value, max_chars=max_chars)
    if document is None:
        raise ResearchUnavailable("Research source retrieval is unavailable or malformed.")
    return document

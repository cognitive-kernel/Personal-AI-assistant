"""Research-owned client for Chat's versioned privacy-preserving audit API."""
from __future__ import annotations

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_TIMEOUT = 2.0
_MAX_BYTES = 64_000
_HTTP_TRANSPORT = None


def configure_http_transport(transport) -> None:
    """Install an optional Host-supplied HTTP transport; request semantics remain module-owned."""
    if transport is not None and not callable(transport):
        raise TypeError("HTTP transport must be callable or None.")
    global _HTTP_TRANSPORT
    _HTTP_TRANSPORT = transport


def _open_request(request: Request, timeout: float):
    if _HTTP_TRANSPORT is not None and _origin() is None:
        return _HTTP_TRANSPORT(request, timeout)
    return build_opener(_NoRedirect()).open(request, timeout=timeout)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    configured = os.environ.get("CHAT_API_BASE_URL")
    if configured is None and _HTTP_TRANSPORT is not None:
        return None
    raw = (configured or "http://127.0.0.1:8000").strip()
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            return None
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            return None
        host = parsed.hostname.lower()
        loopback = host in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme == "http" and not loopback and os.environ.get("CHAT_API_ALLOW_REMOTE_HTTP") != "1":
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def record_research_run(
    *,
    question: str,
    answer: str,
    sources: list[dict[str, Any]],
    review_status: str,
    review: dict[str, Any] | None = None,
    memory: dict[str, Any] | None = None,
    duration_ms: int = 0,
) -> int | None:
    origin = _origin() or ("http://chat-api.internal" if _HTTP_TRANSPORT is not None else None)
    if origin is None:
        return None
    token = os.environ.get("CHAT_API_TOKEN", "").strip()
    payload = {
        "contract_version": 1,
        "question": question[:12000],
        "answer": answer[:12000],
        "sources": sources[:50],
        "review_status": review_status,
        "review": review,
        "memory": memory,
        "duration_ms": max(0, min(int(duration_ms), 86_400_000)),
    }
    headers = {"Accept": "application/json", "Content-Type": "application/json", "X-Contract-Version": "1"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(
        f"{origin}/api/chat/v1/research-audit",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with _open_request(request, _TIMEOUT) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        result = json.loads(raw.decode("utf-8"))
        identifier = result.get("id") if isinstance(result, dict) else None
        if isinstance(identifier, bool) or not isinstance(identifier, int) or identifier < 1 or result.get("contract_version") != 1:
            return None
        return identifier
    except (HTTPError, URLError, TimeoutError, OSError, RuntimeError, ValueError, TypeError, json.JSONDecodeError):
        return None

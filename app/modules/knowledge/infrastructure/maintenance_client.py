"""Loopback-only client for Knowledge's versioned factual-maintenance API."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_ENDPOINT = "/api/factual-knowledge/v1/maintenance"
_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024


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
    """Request bounded maintenance from the local Knowledge API; fail closed when unavailable."""
    base_url = _loopback_origin(os.environ.get("KNOWLEDGE_API_BASE_URL", "").strip())
    if base_url is None:
        return 0
    if (
        isinstance(source_check_limit, bool) or not isinstance(source_check_limit, int) or not 1 <= source_check_limit <= 10
        or isinstance(extension_days, bool) or not isinstance(extension_days, int) or not 1 <= extension_days <= 365
        or isinstance(deadline_limit, bool) or not isinstance(deadline_limit, int) or not 1 <= deadline_limit <= 500
    ):
        return 0
    payload = {
        "contract_version": 1,
        "source_check_limit": source_check_limit,
        "extension_days": extension_days,
        "deadline_limit": deadline_limit,
    }
    token = os.environ.get("KNOWLEDGE_API_TOKEN", "").strip()
    request = Request(
        base_url + _ENDPOINT,
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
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
            return 0
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return 0
    if not isinstance(envelope, dict) or envelope.get("contract_version") != 1:
        return 0
    source_checks = envelope.get("source_checks")
    deadline_reviews = envelope.get("deadline_reviews")
    if any(
        isinstance(value, bool) or not isinstance(value, int) or value < 0
        for value in (source_checks, deadline_reviews)
    ):
        return 0
    return source_checks + deadline_reviews

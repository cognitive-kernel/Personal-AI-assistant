"""Optional versioned HTTP client for Learning retained-knowledge records."""
from __future__ import annotations

import ipaddress
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_BYTES = 16 * 1024


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
        host = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"} or not host
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
        ):
            return None
        try:
            loopback = ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = host.casefold() == "localhost"
        return f"{parsed.scheme}://{parsed.netloc}" if loopback else None
    except ValueError:
        return None


def get_retained_knowledge_item(knowledge_id: int) -> dict[str, Any] | None:
    """Fetch one retained Learning record; disabled or unavailable service returns None."""
    if isinstance(knowledge_id, bool) or not isinstance(knowledge_id, int) or knowledge_id < 1:
        return None
    enabled = os.environ.get("EXPERIENCE_LEARNING_ENABLED", "true").strip().casefold()
    if enabled in {"0", "false", "no", "off", "disabled"}:
        return None
    base = _origin(os.environ.get("EXPERIENCE_LEARNING_API_BASE_URL", "http://127.0.0.1:8000").strip())
    if base is None:
        return None
    token = os.environ.get("LEARNING_API_TOKEN", "").strip()
    request = Request(
        f"{base}/api/learning/v1/retained-knowledge/get",
        data=json.dumps(
            {"version": 1, "knowledge_id": knowledge_id},
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8"),
        headers={
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": f"Bearer {token}"} if token else {}),
        },
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            return None
        envelope = json.loads(raw.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, HTTPError, URLError, TimeoutError, ValueError):
        return None
    item = envelope.get("item") if isinstance(envelope, dict) else None
    if (
        not isinstance(envelope, dict) or envelope.get("contract_version") != 1
        or not isinstance(item, dict) or item.get("id") != knowledge_id
        or not isinstance(item.get("topic"), str) or not item["topic"].strip()
        or not isinstance(item.get("content"), str) or not item["content"].strip()
        or isinstance(item.get("version"), bool) or not isinstance(item.get("version"), int)
        or not isinstance(item.get("status"), str)
    ):
        return None
    return {
        "id": knowledge_id, "topic": item["topic"][:300],
        "content": item["content"][:12000], "version": item["version"],
        "status": item["status"][:80],
    }


__all__ = ["get_retained_knowledge_item"]

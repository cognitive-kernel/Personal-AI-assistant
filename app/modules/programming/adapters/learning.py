"""Optional HTTP client for retrieving unverified Learning context."""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from typing import Any

_SENSITIVE_VALUE = re.compile(
    r"(?i)\b(?:password|passphrase|passcode|api[_ -]?key|secret|access[_ -]?token|"
    r"refresh[_ -]?token|private[_ -]?key)\b\s*[:=]\s*[^\s,;]{6,}"
)

_API_PATH = "/api/learning/v1/chat-candidate-context"
_BASE_URL: str | None = None
_TIMEOUT_SECONDS = 2.0
_TOKEN: str | None = None
_ENABLED = False
_MAX_RESPONSE_BYTES = 32768


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def configure_learning_client(
    *,
    base_url: str | None = None,
    timeout_seconds: float = 2.0,
    token: str | None = None,
    enabled: bool = False,
) -> None:
    if not isinstance(enabled, bool):
        raise ValueError("enabled must be a boolean.")
    global _BASE_URL, _TIMEOUT_SECONDS, _TOKEN, _ENABLED
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)):
        raise ValueError("timeout_seconds must be numeric.")
    if not 0.1 <= float(timeout_seconds) <= 10:
        raise ValueError("timeout_seconds must be between 0.1 and 10 seconds.")
    value = (base_url or "").strip()
    if value:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"http", "https"} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.path not in {"", "/"}
        ):
            raise ValueError("Learning base URL must be an HTTP(S) origin.")
        if parsed.scheme != "https" and parsed.hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Non-loopback Learning endpoints require HTTPS.")
    _BASE_URL = value or None
    _TIMEOUT_SECONDS = float(timeout_seconds)
    _TOKEN = token.strip() if isinstance(token, str) and token.strip() else None
    _ENABLED = enabled


def retrieve_candidate_context(topic: str, *, max_candidates: int = 3, max_chars: int = 4000) -> list[dict[str, Any]]:
    """Return verified-integrity but explicitly unverified observations, or an empty list."""
    env_enabled = os.getenv("PROGRAMMING_LEARNING_API_ENABLED", "0").strip().casefold() in {"1", "true", "yes", "on"}
    if not (_ENABLED or env_enabled) or not isinstance(topic, str) or not topic.strip() or _SENSITIVE_VALUE.search(topic):
        return []
    base_url = _BASE_URL or os.getenv("PROGRAMMING_LEARNING_API_BASE_URL", "").strip()
    if not base_url:
        return []
    timeout = _TIMEOUT_SECONDS
    raw_timeout = os.getenv("PROGRAMMING_LEARNING_API_TIMEOUT_SECONDS")
    if raw_timeout:
        try:
            timeout = min(10.0, max(0.1, float(raw_timeout)))
        except ValueError:
            return []
    token = _TOKEN or (os.getenv("LEARNING_API_TOKEN", "").strip() or None)
    payload = {
        "version": 1,
        "topic": topic[:300],
        "max_candidates": min(3, max(1, int(max_candidates))),
        "max_chars": min(4000, max(1000, int(max_chars))),
    }
    request = urllib.request.Request(
        base_url.rstrip("/") + _API_PATH,
        data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Contract-Version": "1",
            **({"Authorization": "Bearer " + token} if token else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
            if response.status not in {200, 201, 202}:
                return []
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(raw) > _MAX_RESPONSE_BYTES:
                return []
            result = json.loads(raw.decode("utf-8"))
        if (
            not isinstance(result, dict)
            or result.get("contract_version") != 1
            or result.get("trust") != "unverified"
            or not isinstance(result.get("items"), list)
        ):
            return []
        accepted: list[dict[str, Any]] = []
        used_chars = 0
        for item in result["items"][:3]:
            if not isinstance(item, dict) or item.get("status") != "unverified":
                continue
            content = item.get("content")
            digest = item.get("content_sha256")
            if not isinstance(content, str) or not content or not isinstance(digest, str):
                continue
            if hashlib.sha256(content.encode("utf-8")).hexdigest() != digest:
                continue
            remaining = payload["max_chars"] - used_chars
            if remaining <= 0:
                break
            content = content[:remaining]
            source_digest = digest
            content_digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
            accepted.append({
                "candidate_id": item.get("candidate_id"),
                "topic_hint": str(item.get("topic_hint", ""))[:300],
                "content": content,
                "content_sha256": content_digest,
                "source_content_sha256": source_digest,
                "status": "unverified",
            })
            used_chars += len(content)
        return accepted
    except Exception:
        return []


__all__ = ["configure_learning_client", "retrieve_candidate_context"]

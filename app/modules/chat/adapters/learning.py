"""Optional versioned HTTP client for Chat-to-Learning candidate staging."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from typing import Any

from ..domain.hooks import CandidateStagingEvent

_SENSITIVE_VALUE = re.compile(
    r"(?i)\b(?:password|passphrase|passcode|api[_ -]?key|secret|access[_ -]?token|"
    r"refresh[_ -]?token|private[_ -]?key)\b\s*[:=]\s*[^\s,;]{6,}"
)

_API_PATH = "/api/learning/v1/chat-candidates"
_BASE_URL: str | None = None
_TIMEOUT_SECONDS = 2.0
_TOKEN: str | None = None
_ENABLED = False
_MAX_RESPONSE_BYTES = 8192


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
    """Configure the optional remote Learning endpoint; an empty URL disables it."""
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
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Learning base URL contains an invalid port.") from exc
        hostname = (parsed.hostname or "").casefold()
        loopback = hostname in {"127.0.0.1", "localhost", "::1"}
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
            or port == 0
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("Learning base URL must be a valid HTTP(S) origin without credentials or path.")
        if parsed.scheme != "https" and not loopback:
            raise ValueError("Non-loopback Learning endpoints require HTTPS.")
    _BASE_URL = value or None
    _TIMEOUT_SECONDS = float(timeout_seconds)
    _TOKEN = token.strip() if isinstance(token, str) and token.strip() else None
    _ENABLED = enabled


def _configured_base_url() -> str | None:
    return _BASE_URL or (os.getenv("CHAT_LEARNING_API_BASE_URL", "").strip() or None)


def stage_candidate(event: CandidateStagingEvent) -> bool:
    """Send one candidate event; unavailable/disabled Learning is a safe no-op."""
    if not _ENABLED:
        return False
    if not isinstance(event, CandidateStagingEvent) or event.version != 1:
        return False
    if _SENSITIVE_VALUE.search(event.user_query) or _SENSITIVE_VALUE.search(event.answer):
        return False
    base_url = _configured_base_url()
    if not base_url:
        return False
    timeout = _TIMEOUT_SECONDS
    raw_timeout = os.getenv("CHAT_LEARNING_API_TIMEOUT_SECONDS")
    if raw_timeout:
        try:
            timeout = min(10.0, max(0.1, float(raw_timeout)))
        except ValueError:
            return False
    token = _TOKEN or (os.getenv("LEARNING_API_TOKEN", "").strip() or None)
    payload: dict[str, Any] = {
        "version": 1,
        "conversation_id": event.conversation_id,
        "message_id": event.message_id,
        "user_message_id": event.user_message_id,
        "task_id": event.task_id,
        "user_query": event.user_query,
        "answer": event.answer,
        "created_at": event.created_at,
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
        opener = urllib.request.build_opener(_NoRedirect())
        with opener.open(request, timeout=timeout) as response:
            if response.status not in {200, 201, 202}:
                return False
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
            if len(raw) > _MAX_RESPONSE_BYTES:
                return False
            result = json.loads(raw.decode("utf-8"))
        return (
            isinstance(result, dict)
            and result.get("contract_version") == 1
            and isinstance(result.get("stored"), bool)
        )
    except Exception:
        return False


__all__ = ["configure_learning_client", "stage_candidate"]

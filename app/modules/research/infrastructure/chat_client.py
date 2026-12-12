"""Research-owned client for Chat's versioned conversation API."""
from __future__ import annotations

import json
import os
from http.client import HTTPException as HTTPClientException
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, HTTPRedirectHandler, Request, build_opener
from typing import Any

_TIMEOUT_SECONDS = 4.0
_MAX_RESPONSE_BYTES = 1024 * 1024


class ChatUnavailable(RuntimeError):
    """Chat is disabled, unconfigured, or unreachable."""


class ChatConversationNotFound(LookupError):
    """The requested Chat conversation does not exist."""


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str | None:
    if os.environ.get("RESEARCH_CHAT_ENABLED", "false").strip().lower() not in {"1", "true", "yes", "on"}:
        return None
    raw = os.environ.get("CHAT_API_BASE_URL", "").strip()
    try:
        parsed = urlsplit(raw)
        host = parsed.hostname
        if (
            parsed.scheme not in {"http", "https"}
            or not host
            or parsed.username is not None
            or parsed.password is not None
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            return None
        normalized_host = host.casefold()
        if normalized_host not in {"127.0.0.1", "localhost", "::1"}:
            return None
        authority = {
            "127.0.0.1": "127.0.0.1",
            "localhost": "localhost",
            "::1": "[::1]",
        }[normalized_host]
        port = parsed.port
        if port == 0:
            return None
        port_suffix = f":{port}" if port is not None else ""
        return f"{parsed.scheme}://{authority}{port_suffix}"
    except ValueError:
        return None


def _request(payload: dict[str, Any]) -> dict[str, Any]:
    base = _origin()
    if base is None:
        raise ChatUnavailable("Chat conversation API is disabled or not configured.")
    token = os.environ.get("CHAT_API_TOKEN", "").strip()
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "X-Contract-Version": "1",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
    request = Request(
        f"{base}/api/chat/v1/conversations/messages",
        data=data,
        headers=headers,
        method="POST",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=_TIMEOUT_SECONDS) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise ChatUnavailable("Chat response exceeded the size limit.")
        result = json.loads(raw.decode("utf-8"))
        if not isinstance(result, dict) or result.get("contract_version") != 1:
            raise ChatUnavailable("Chat returned an invalid contract envelope.")
        return result
    except HTTPError as exc:
        if exc.code == 404:
            raise ChatConversationNotFound("Chat conversation was not found.") from exc
        raise ChatUnavailable("Chat conversation request failed.") from exc
    except (URLError, HTTPClientException, TimeoutError, OSError, ValueError, TypeError) as exc:
        raise ChatUnavailable("Chat conversation request failed.") from exc


def _validate_conversation_id(conversation_id: int) -> None:
    if isinstance(conversation_id, bool) or not isinstance(conversation_id, int) or conversation_id < 1:
        raise ValueError("conversation_id must be a positive integer.")


def get_conversation(conversation_id: int) -> dict[str, Any] | None:
    _validate_conversation_id(conversation_id)
    try:
        envelope = _request({"action": "get", "conversation_id": conversation_id})
    except ChatConversationNotFound:
        return None
    conversation = envelope.get("conversation")
    return conversation if isinstance(conversation, dict) else None


def get_recent_history(conversation_id: int, *, limit: int = 30) -> list[dict[str, str]]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100.")
    _validate_conversation_id(conversation_id)
    envelope = _request({"action": "get", "conversation_id": conversation_id, "limit": limit})
    messages = envelope.get("messages")
    if not isinstance(messages, list):
        raise ChatUnavailable("Chat returned an invalid message list.")
    normalized = []
    for item in messages[-limit:]:
        if not isinstance(item, dict):
            continue
        role, content = item.get("role"), item.get("content")
        if role in {"user", "assistant"} and isinstance(content, str):
            normalized.append({"role": role, "content": content[:5000]})
    return normalized


def append_user_message(conversation_id: int, content: str) -> dict[str, Any]:
    if not isinstance(content, str) or not content.strip():
        raise ValueError("message content must be non-empty.")
    _validate_conversation_id(conversation_id)
    envelope = _request({
        "action": "append",
        "conversation_id": conversation_id,
        "role": "user",
        "content": content,
    })
    message = envelope.get("message")
    if not isinstance(message, dict):
        raise ChatUnavailable("Chat returned an invalid message record.")
    return message


def append_assistant_message(
    conversation_id: int,
    content: str,
    *,
    task_id: int | None = None,
) -> dict[str, Any]:
    if not isinstance(content, str) or not content.strip():
        raise ValueError("message content must be non-empty.")
    payload: dict[str, Any] = {"role": "assistant", "content": content}
    if task_id is not None:
        if isinstance(task_id, bool) or not isinstance(task_id, int) or task_id < 1:
            raise ValueError("task_id must be a positive integer.")
        payload["task_id"] = task_id
    _validate_conversation_id(conversation_id)
    payload.update({"action": "append", "conversation_id": conversation_id})
    envelope = _request(payload)
    message = envelope.get("message")
    if not isinstance(message, dict):
        raise ChatUnavailable("Chat returned an invalid message record.")
    return message

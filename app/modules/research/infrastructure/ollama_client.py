"""Research-owned bounded HTTP client for the Ollama chat API."""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

_MAX_BYTES = 4_000_000


class OllamaUnavailable(RuntimeError):
    """The configured model endpoint did not return a usable response."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _origin() -> str:
    raw = os.environ.get("RESEARCH_OLLAMA_BASE_URL", os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).strip()
    try:
        parsed = urlsplit(raw)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError
        if parsed.path not in {"", "/"} or parsed.query or parsed.fragment:
            raise ValueError
        host = parsed.hostname.lower()
        loopback = host in {"localhost", "127.0.0.1", "::1"}
        if parsed.scheme == "http" and not loopback and os.environ.get("RESEARCH_OLLAMA_ALLOW_REMOTE_HTTP") != "1":
            raise ValueError
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError as exc:
        raise OllamaUnavailable("Ollama endpoint configuration is invalid.") from exc


def chat(message: str, history: list[dict[str, str]] | None = None, *, system_prompt: str = "", purpose: str | None = None) -> str:
    model = os.environ.get("RESEARCH_OLLAMA_MODEL", os.environ.get("OLLAMA_MODEL", "")).strip()
    if not model:
        raise OllamaUnavailable("RESEARCH_OLLAMA_MODEL is not configured.")
    messages: list[dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt[:12000]})
    if isinstance(history, list):
        for item in history[-20:]:
            if isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
                messages.append({"role": item["role"], "content": item["content"][:12000]})
    messages.append({"role": "user", "content": str(message)[:20000]})
    payload = {"model": model, "messages": messages, "stream": False}
    request = Request(
        f"{_origin()}/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        configured_timeout = float(os.environ.get("RESEARCH_OLLAMA_TIMEOUT_SECONDS", "45"))
    except (TypeError, ValueError):
        configured_timeout = 45.0
    timeout = min(max(configured_timeout, 1.0), 120.0)
    try:
        with build_opener(_NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise OllamaUnavailable("Ollama response exceeded the size limit.")
        result = json.loads(raw.decode("utf-8"))
        content = result.get("message", {}).get("content") if isinstance(result, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise OllamaUnavailable("Ollama returned no text content.", retryable=True)
        return content.strip()
    except OllamaUnavailable:
        raise
    except HTTPError as exc:
        retryable = exc.code == 429 or 500 <= exc.code < 600
        raise OllamaUnavailable(
            f"Ollama chat request failed (HTTP {exc.code}).",
            retryable=retryable,
        ) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OllamaUnavailable(
            f"Ollama chat request failed ({type(exc).__name__}).",
            retryable=True,
        ) from exc
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise OllamaUnavailable(
            f"Ollama returned an invalid response ({type(exc).__name__}).",
            retryable=False,
        ) from exc

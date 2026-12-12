"""Learning-owned HTTP client for Ollama and OpenAI-compatible inference."""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from .settings import get_settings

_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
_DEFAULT_OLLAMA_BASE_URL = "http://127.0.0.1:11434"


class OllamaError(RuntimeError):
    """Inference endpoint error with retry guidance for the Learning worker."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = bool(retryable)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _is_loopback(hostname: str) -> bool:
    try:
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return hostname.casefold() == "localhost"


def _validated_origin(raw: str, *, allow_remote_https: bool) -> str | None:
    try:
        parsed = urlsplit(raw.strip())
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
        if parsed.scheme == "http" and not _is_loopback(hostname):
            return None
        if parsed.scheme == "https" and not allow_remote_https and not _is_loopback(hostname):
            return None
        return f"{parsed.scheme}://{parsed.netloc}"
    except ValueError:
        return None


def _ollama_origin() -> str | None:
    raw = os.getenv("OLLAMA_BASE_URL", _DEFAULT_OLLAMA_BASE_URL)
    return _validated_origin(raw, allow_remote_https=True)


def _openai_endpoint() -> tuple[str, str] | None:
    settings = get_settings()
    raw = str(settings.get("learning_llm_base_url", "")).strip()
    if not raw:
        return None
    try:
        parsed = urlsplit(raw)
        hostname = parsed.hostname
        port = parsed.port
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
            or port == 0
        ):
            return None
        if parsed.scheme == "http" and not _is_loopback(hostname):
            return None
        path = parsed.path.rstrip("/")
        if path.endswith("/chat/completions"):
            endpoint = path
        elif path.endswith("/v1"):
            endpoint = path + "/chat/completions"
        else:
            endpoint = path + "/v1/chat/completions"
        return f"{parsed.scheme}://{parsed.netloc}", endpoint
    except ValueError:
        return None


def _open(request: Request, timeout: float) -> dict[str, Any]:
    try:
        with build_opener(ProxyHandler({}), _NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise OllamaError("Inference response exceeded the configured size limit.")
        value = json.loads(raw.decode("utf-8"))
    except HTTPError as exc:
        retryable = exc.code in {408, 425, 429} or exc.code >= 500
        raise OllamaError(f"Inference endpoint returned HTTP {exc.code}.", retryable=retryable) from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise OllamaError("Inference endpoint is unavailable.", retryable=True) from exc
    except (UnicodeError, json.JSONDecodeError, TypeError) as exc:
        raise OllamaError("Inference endpoint returned invalid JSON.") from exc
    if not isinstance(value, dict):
        raise OllamaError("Inference endpoint returned an unexpected response.")
    return value


def _ollama_request(path: str, payload: dict[str, Any] | None, timeout: float) -> dict[str, Any]:
    origin = _ollama_origin()
    if origin is None:
        raise OllamaError("OLLAMA_BASE_URL is invalid or disabled.")
    if path not in {"/api/chat", "/api/tags", "/api/show"}:
        raise ValueError("Unsupported Ollama API path.")
    token = os.getenv("OLLAMA_API_TOKEN", "").strip()
    headers = {
        "Accept": "application/json",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    data = None
    method = "GET"
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        headers["Content-Type"] = "application/json"
        method = "POST"
    return _open(Request(origin + path, data=data, headers=headers, method=method), timeout)


def _openai_chat(payload: dict[str, Any], timeout: float) -> dict[str, Any]:
    endpoint = _openai_endpoint()
    if endpoint is None:
        raise OllamaError("LEARNING_LLM_BASE_URL is invalid or disabled.")
    settings = get_settings()
    messages = payload.get("messages")
    model = str(payload.get("model") or settings.get("learning_ollama_model", "")).strip()
    if not model or len(model) > 200 or not isinstance(messages, list) or not messages:
        raise OllamaError("OpenAI-compatible Learning chat request is invalid.")
    key_env = str(settings.get("learning_llm_api_key_env", "")).strip()
    if key_env and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}", key_env):
        raise OllamaError("LEARNING_LLM_API_KEY_ENV must be a valid environment variable name.")
    token = os.getenv(key_env, "").strip() if key_env else ""
    hostname = urlsplit(settings["learning_llm_base_url"]).hostname or ""
    if hostname.casefold() == "api.openai.com" and not token:
        raise OllamaError("The configured OpenAI-compatible API key is missing.")
    body: dict[str, Any] = {"model": model, "messages": messages, "stream": False}
    options = payload.get("options")
    if isinstance(options, dict):
        if isinstance(options.get("num_predict"), int) and not isinstance(options.get("num_predict"), bool):
            body["max_tokens"] = options["num_predict"]
        for key in ("temperature", "top_p"):
            if key in options:
                body[key] = options[key]
    if payload.get("format") == "json":
        body["response_format"] = {"type": "json_object"}
    elif isinstance(payload.get("format"), dict):
        body["response_format"] = payload["format"]
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        **({"Authorization": f"Bearer {token}"} if token else {}),
    }
    url = endpoint[0] + endpoint[1]
    request = Request(
        url,
        data=json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    response = _open(request, timeout)
    choices = response.get("choices")
    first = choices[0] if isinstance(choices, list) and choices else None
    message = first.get("message") if isinstance(first, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise OllamaError("OpenAI-compatible endpoint returned no chat content.", retryable=True)
    usage = response.get("usage")
    prompt_tokens = usage.get("prompt_tokens") if isinstance(usage, dict) else None
    completion_tokens = usage.get("completion_tokens") if isinstance(usage, dict) else None
    return {
        "message": {"content": content},
        "provider": "openai_compatible",
        "usage": usage,
        "prompt_eval_count": prompt_tokens,
        "eval_count": completion_tokens,
    }


def request(
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float | None = None,
    *,
    purpose: str = "learning",
) -> dict[str, Any]:
    """Perform a Learning-scoped chat request through its configured external provider."""
    if purpose != "learning":
        raise ValueError("Learning inference client only supports the learning purpose.")
    settings = get_settings()
    request_timeout = float(timeout or settings["learning_ollama_timeout_seconds"])
    provider = str(settings.get("learning_llm_provider", "ollama")).strip().lower()
    if path == "/api/chat" and provider == "openai_compatible":
        return _openai_chat(payload or {}, request_timeout)
    if provider != "ollama":
        raise OllamaError(f"Unsupported Learning inference provider: {provider}.")
    return _ollama_request(path, payload, request_timeout)


def list_models() -> list[dict[str, Any]]:
    """Return installed Ollama models, or the configured compatible model identity."""
    settings = get_settings()
    provider = str(settings.get("learning_llm_provider", "ollama")).strip().lower()
    if provider == "openai_compatible":
        model = str(settings.get("learning_ollama_model", "")).strip()
        endpoint = str(settings.get("learning_llm_base_url", "")).strip()
        if not model or _openai_endpoint() is None:
            return []
        digest = hashlib.sha256(f"openai_compatible|{endpoint}|{model}".encode("utf-8")).hexdigest()
        return [{"name": model, "size": None, "modified_at": None, "digest": digest}]
    if provider != "ollama":
        return []
    try:
        models = _ollama_request("/api/tags", None, 5.0).get("models", [])
    except OllamaError:
        return []
    if not isinstance(models, list):
        return []
    return [
        {
            "name": item.get("name"),
            "size": item.get("size"),
            "modified_at": item.get("modified_at"),
            "digest": item.get("digest") if isinstance(item.get("digest"), str) else None,
        }
        for item in models
        if isinstance(item, dict)
    ]


def chat(
    message: str,
    history: list[dict[str, str]] | None = None,
    system_prompt: str | None = None,
    *,
    purpose: str = "learning",
    model_override: str | None = None,
    num_predict: int | None = None,
    num_ctx_override: int | None = None,
) -> str:
    """Generate one non-streaming response for a Learning task."""
    if purpose != "learning":
        raise ValueError("Learning inference client only supports the learning purpose.")
    if not isinstance(message, str) or not message.strip() or len(message) > 200_000:
        raise ValueError("message must be a non-empty string within the configured limit.")
    settings = get_settings()
    model = str(model_override or settings.get("learning_ollama_model", "")).strip()
    if not model or len(model) > 200:
        raise ValueError("The configured Learning model name is invalid.")
    messages: list[dict[str, str]] = []
    if isinstance(system_prompt, str) and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt})
    for item in history or []:
        if isinstance(item, dict) and item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
            messages.append({"role": item["role"], "content": item["content"]})
    messages.append({"role": "user", "content": message})
    options: dict[str, Any] = {}
    if num_predict is not None:
        if isinstance(num_predict, bool) or not isinstance(num_predict, int) or num_predict < 1:
            raise ValueError("num_predict must be a positive integer.")
        options["num_predict"] = num_predict
    if num_ctx_override is not None:
        if isinstance(num_ctx_override, bool) or not isinstance(num_ctx_override, int) or num_ctx_override < 1:
            raise ValueError("num_ctx_override must be a positive integer.")
        options["num_ctx"] = num_ctx_override
    payload: dict[str, Any] = {"model": model, "messages": messages, "stream": False}
    if options:
        payload["options"] = options
    response = request("/api/chat", payload, purpose="learning")
    result = response.get("message")
    content = result.get("content") if isinstance(result, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise OllamaError("Ollama returned an empty or unexpected chat response.", retryable=True)
    return content


__all__ = ["OllamaError", "chat", "list_models", "request"]

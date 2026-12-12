from __future__ import annotations
import hashlib
import http.client
import ipaddress
import json
import math
import os
import re
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from typing import Any
from . import hardware as _module_hardware
from ..domain.ollama_context import OllamaModelMetadataError, maximum_context_tokens, resolve_model_architecture
from ..domain.urls import (
    ProviderURLValidationError,
    normalize_loopback_base_url as _normalize_loopback_base_url,
    normalize_openai_base_url as _normalize_openai_base_url,
)
from .transport import (
    ProviderTransportError,
    request_json,
)
from ..application.memory import (
    _dedicated_gpu_budget_gb,
    _model_memory_estimate,
    recommended_context_tokens as _recommended_context_tokens_portable,
)

class OllamaError(RuntimeError):
    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = bool(retryable)


_SETTINGS: dict[str, Any] | None = None
_HARDWARE_PROVIDER: Any = _module_hardware


def _env_int(name: str, default: int) -> int:
    try:
        value = int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().casefold() in {"1", "true", "yes", "on"}


def _environment_settings() -> dict[str, Any]:
    """Load standalone settings without importing the application Host."""
    timeout = _env_int("LLM_RUNTIME_OLLAMA_TIMEOUT_SECONDS", 120)
    context = _env_int("LLM_RUNTIME_OLLAMA_NUM_CTX", 4096)
    threads = _env_int("LLM_RUNTIME_OLLAMA_NUM_THREAD", 0)
    settings: dict[str, Any] = {
        "ollama_base_url": os.getenv("LLM_RUNTIME_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        "ollama_timeout_seconds": timeout,
        "ollama_model": os.getenv("LLM_RUNTIME_OLLAMA_MODEL", "qwen2.5:7b"),
        "ollama_embedding_model": os.getenv("LLM_RUNTIME_OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"),
        "ollama_num_ctx": context,
        "ollama_num_thread": threads,
        "gpu_enabled": _env_bool("LLM_RUNTIME_GPU_ENABLED", False),
        "cpu_resource_limit_percent": _env_int("LLM_RUNTIME_CPU_RESOURCE_LIMIT_PERCENT", 90),
        "ram_budget_max_gb": _env_int("LLM_RUNTIME_RAM_BUDGET_MAX_GB", 25),
        "ram_safety_reserve_gb": _env_int("LLM_RUNTIME_RAM_SAFETY_RESERVE_GB", 4),
        "programming_source_max_chars": _env_int("LLM_RUNTIME_PROGRAMMING_SOURCE_MAX_CHARS", 12000),
    }
    for profile in ("chat", "learning", "programming", "factual_review", "research_plan"):
        prefix = f"LLM_RUNTIME_{profile.upper()}_"
        settings[f"{profile}_llm_provider"] = os.getenv(prefix + "PROVIDER", "ollama").strip().casefold()
        settings[f"{profile}_ollama_model"] = os.getenv(prefix + "MODEL", str(settings["ollama_model"]))
        settings[f"{profile}_ollama_timeout_seconds"] = _env_int(prefix + "TIMEOUT_SECONDS", timeout)
        settings[f"{profile}_ollama_num_ctx"] = _env_int(prefix + "NUM_CTX", context)
        settings[f"{profile}_ollama_num_thread"] = _env_int(prefix + "NUM_THREAD", threads)
        settings[f"{profile}_llm_base_url"] = os.getenv(prefix + "BASE_URL", os.getenv("LLM_RUNTIME_OPENAI_BASE_URL", ""))
        settings[f"{profile}_llm_api_key_env"] = os.getenv(prefix + "API_KEY_ENV", "LLM_RUNTIME_OPENAI_API_KEY")
    settings["embedding_llm_provider"] = os.getenv("LLM_RUNTIME_EMBEDDING_PROVIDER", "ollama").strip().casefold()
    settings["embedding_llm_base_url"] = os.getenv("LLM_RUNTIME_EMBEDDING_BASE_URL", os.getenv("LLM_RUNTIME_OPENAI_BASE_URL", ""))
    settings["embedding_llm_api_key_env"] = os.getenv("LLM_RUNTIME_EMBEDDING_API_KEY_ENV", "LLM_RUNTIME_OPENAI_API_KEY")
    return settings


def configure_runtime(*, settings: dict[str, Any] | None = None) -> None:
    """Configure with plain settings data; hardware and telemetry stay module-owned."""
    if settings is not None and not isinstance(settings, dict):
        raise TypeError("settings must be a dictionary or None.")
    global _SETTINGS, _HARDWARE_PROVIDER
    _SETTINGS = dict(settings) if settings is not None else None
    _HARDWARE_PROVIDER = _module_hardware


def get_settings() -> dict[str, Any]:
    """Return a defensive settings snapshot from Host-supplied data or module environment."""
    settings = _SETTINGS if _SETTINGS is not None else _environment_settings()
    if not isinstance(settings, dict):
        raise OllamaError("LLM Runtime settings are invalid.")
    return dict(settings)


def _hardware_call(name: str, *args: Any, **kwargs: Any) -> Any:
    function = getattr(_HARDWARE_PROVIDER, name, None)
    if not callable(function):
        raise OllamaError(f"LLM Runtime module hardware adapter '{name}' is unavailable.")
    return function(*args, **kwargs)


def detect_hardware() -> dict[str, Any]:
    return _hardware_call("detect_hardware")


def ensure_resource_headroom(settings: dict[str, Any]) -> Any:
    return _hardware_call("ensure_resource_headroom", settings)


def model_keep_alive(purpose: str, hardware: dict[str, Any], settings: dict[str, Any]) -> Any:
    return _hardware_call("model_keep_alive", purpose, hardware, settings)


def runtime_limits(
    settings: dict[str, Any],
    hardware: dict[str, Any],
    *,
    maximum_context_tokens: int | None = None,
) -> dict[str, Any]:
    return _hardware_call(
        "runtime_limits", settings, hardware,
        maximum_context_tokens=maximum_context_tokens,
    )


def dynamic_ram_budget_gb(*args: Any, **kwargs: Any) -> float:
    return _hardware_call("dynamic_ram_budget_gb", *args, **kwargs)


def _ensure_resource_headroom() -> None:
    try:
        ensure_resource_headroom(get_settings())
    except RuntimeError as exc:
        raise OllamaError(str(exc), retryable=True) from exc


_MAX_RESPONSE_BYTES = 8 * 1024 * 1024
# Keep this process from running multiple model inferences at once across task lanes.
_INFERENCE_LOCK = threading.Lock()
_INFERENCE_PATHS = frozenset({"/api/chat", "/api/embed", "/api/generate"})

def normalize_base_url(value: str) -> str:
    """Backward-compatible host wrapper around the portable LLM Runtime URL policy."""
    try:
        return _normalize_loopback_base_url(value)
    except ProviderURLValidationError as exc:
        raise OllamaError(str(exc)) from exc

def _base_url() -> str:
    settings = get_settings()
    value = settings.get(
        "ollama_base_url",
        os.getenv("LLM_RUNTIME_OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
    )
    return normalize_base_url(str(value))

class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Prevent a loopback Ollama endpoint from redirecting requests elsewhere."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _request(
    path: str,
    payload: dict[str, Any] | None = None,
    timeout: float | None = None,
    *,
    purpose: str | None = None,
) -> dict[str, Any]:
    settings = get_settings()
    if path == "/api/chat" and purpose in {"chat", "learning", "programming", "factual_review", "research_plan"}:
        profile = purpose
        if settings.get(f"{profile}_llm_provider", "ollama") == "openai_compatible":
            request_payload = payload if isinstance(payload, dict) else {}
            messages = request_payload.get("messages", [])
            if not isinstance(messages, list) or not messages:
                raise OllamaError("OpenAI-compatible chat requires a non-empty messages list.")
            system_prompt = None
            history = []
            user_message = None
            for item in messages:
                if not isinstance(item, dict) or item.get("role") not in {"system", "user", "assistant"}:
                    continue
                content = item.get("content")
                if not isinstance(content, str):
                    continue
                if item["role"] == "system" and system_prompt is None:
                    system_prompt = content
                elif item["role"] == "user":
                    if user_message is not None:
                        history.append({"role": "user", "content": user_message})
                    user_message = content
                elif item["role"] == "assistant":
                    history.append({"role": "assistant", "content": content})
            if not isinstance(user_message, str):
                raise OllamaError("OpenAI-compatible chat requires a user message.")
            options = request_payload.get("options", {})
            options = options if isinstance(options, dict) else {}
            content = _openai_compatible_chat(
                user_message, history, system_prompt,
                purpose=profile,
                model=str(request_payload.get("model") or settings.get(f"{profile}_ollama_model", "")).strip(),
                timeout=int(timeout or settings.get(f"{profile}_ollama_timeout_seconds", 120)),
                num_predict=options.get("num_predict"),
                response_format=request_payload.get("format"),
                usage_out=(usage := {}),
            )
            return {"message": {"content": content}, "provider": "openai_compatible", **usage}
    if path in _INFERENCE_PATHS and settings.get("gpu_enabled", False) is not True:
        payload = dict(payload or {})
        options = payload.get("options")
        options = dict(options) if isinstance(options, dict) else {}
        options["num_gpu"] = 0
        payload["options"] = options
    try:
        return request_json(
            _base_url(),
            path,
            payload,
            timeout if timeout is not None else int(settings["ollama_timeout_seconds"]),
            inference_paths=_INFERENCE_PATHS,
            inference_lock=_INFERENCE_LOCK,
            before_inference=_ensure_resource_headroom,
            max_response_bytes=_MAX_RESPONSE_BYTES,
        )
    except ProviderTransportError as exc:
        message = str(exc)
        if message == "Provider response exceeded the configured size limit.":
            message = "LLM response exceeded the 8 MiB limit."
        raise OllamaError(message, retryable=exc.retryable) from exc

def health() -> dict[str, Any]:
    try:
        payload = _request("/api/tags", timeout=4)
        models = payload.get("models", [])
        return {"available": True, "model_count": len(models) if isinstance(models, list) else 0, "error": None}
    except OllamaError as exc:
        return {"available": False, "model_count": 0, "error": str(exc)}

def list_models() -> list[dict[str, Any]]:
    models = _request("/api/tags", timeout=5).get("models", [])
    if not isinstance(models, list):
        return []
    return [
        {
            "name": item.get("name"),
            "size": item.get("size"),
            "modified_at": item.get("modified_at"),
            "digest": item.get("digest") if isinstance(item.get("digest"), str) else None,
        }
        for item in models if isinstance(item, dict)
    ]


def _model_context_metadata(model_info: dict[str, Any], architecture: str | None = None) -> int | None:
    try:
        return maximum_context_tokens(model_info, architecture)
    except OllamaModelMetadataError:
        return None

def _recommended_context_tokens(
    maximum_context: int | None,
    memory_estimate: dict[str, Any] | None,
    hardware: dict[str, Any],
    *,
    model_is_loaded: bool = False,
    running_context_tokens: int | None = None,
) -> int | None:
    """Host adapter supplying live RAM budget to the portable LLM Runtime policy."""
    return _recommended_context_tokens_portable(
        maximum_context,
        memory_estimate,
        hardware,
        settings=get_settings(),
        memory_budget_provider=dynamic_ram_budget_gb,
        model_is_loaded=model_is_loaded,
        running_context_tokens=running_context_tokens,
    )


def model_identity(
    purpose: str, model: str, *, settings: dict[str, Any] | None = None
) -> dict[str, str]:
    """Return a stable identity for a configured model without claiming remote weight attestation."""
    settings = settings if isinstance(settings, dict) else get_settings()
    provider = settings.get(f"{purpose}_llm_provider", "ollama")
    if provider == "ollama":
        entry = next(
            (item for item in list_models()
             if isinstance(item, dict) and str(item.get("name", "")).strip() == model),
            None,
        )
        digest = entry.get("digest") if entry else None
        if not isinstance(digest, str) or not digest.strip():
            raise OllamaError("The configured Ollama model is not installed or does not expose a digest.")
        return {"provider": provider, "model": model, "identity": digest, "identity_kind": "ollama_model_digest"}
    if provider == "openai_compatible":
        base_url = normalize_openai_compatible_base_url(
            settings.get(f"{purpose}_llm_base_url", "")
        )
        fingerprint = hashlib.sha256(
            f"{provider}|{base_url}|{model}".encode("utf-8")
        ).hexdigest()
        return {
            "provider": provider,
            "model": model,
            "identity": fingerprint,
            "identity_kind": "endpoint_model_configuration_fingerprint",
        }
    raise OllamaError(f"Unsupported {purpose} model identity provider.")


def _find_running_model_entry(running_models: Any, model: str) -> dict[str, Any] | None:
    if not isinstance(running_models, list):
        return None
    variant_prefix = f"{model}-codex-ctx"
    return next((
        item for item in running_models
        if isinstance(item, dict)
        and (
            item.get("name") == model
            or (
                isinstance(item.get("name"), str)
                and item["name"].startswith(variant_prefix)
                and (not item["name"][len(variant_prefix):] or item["name"][len(variant_prefix):].isdigit())
            )
        )
    ), None)


def model_details(model: str, context_tokens: int | None = None) -> dict[str, Any]:
    """Return local Ollama model metadata and a conservative memory/context estimate."""
    name = str(model or "").strip()
    if not name or len(name) > 200:
        raise OllamaError("Model name is invalid.")
    info = _request("/api/show", {"model": name}, timeout=8)
    model_info = info.get("model_info") if isinstance(info.get("model_info"), dict) else {}
    details = info.get("details") if isinstance(info.get("details"), dict) else {}
    try:
        architecture = resolve_model_architecture(model_info, details.get("family"))
    except OllamaModelMetadataError:
        architecture = details.get("family")
    maximum_context = _model_context_metadata(model_info, architecture)
    tag = next((item for item in list_models() if item.get("name") == name), None)
    weight_bytes = tag.get("size") if isinstance(tag, dict) else None
    estimate = _model_memory_estimate(
        name,
        model_info,
        details,
        weight_bytes,
        context_tokens if context_tokens is not None else maximum_context,
    )
    running = _request("/api/ps", timeout=4).get("models", [])
    running_item = _find_running_model_entry(running, name)
    hardware = detect_hardware()
    running_context = running_item.get("context_length") if isinstance(running_item, dict) else None
    recommended_context = _recommended_context_tokens(
        maximum_context,
        estimate,
        hardware,
        model_is_loaded=running_item is not None,
        running_context_tokens=running_context,
    )
    raw_capabilities = info.get("capabilities")
    capabilities = sorted({
        value for value in raw_capabilities if isinstance(value, str) and value
    }) if isinstance(raw_capabilities, list) else []
    return {
        "name": name,
        "parameter_size": details.get("parameter_size"),
        "quantization": details.get("quantization_level"),
        "maximum_context_tokens": maximum_context,
        "recommended_context_tokens": recommended_context,
        "context_metadata_available": maximum_context is not None,
        "weight_size_bytes": weight_bytes,
        "architecture": architecture,
        "capabilities": capabilities,
        "memory_estimate": estimate,
        "memory_estimate_note": (
            "Safe planning uses an FP32 upper bound for KV cache because Ollama does not consistently expose the runtime cache dtype. "
            "A hardware-safe recommendation is omitted when model dimensions, weights, or available RAM are unknown."
        ),
        "running": {
            "context_length": running_item.get("context_length"),
            "size_bytes": running_item.get("size"),
            "size_vram_bytes": running_item.get("size_vram"),
            "processor": ("GPU" if isinstance(running_item.get("size_vram"), int) and running_item.get("size_vram") > 0 else "CPU" if isinstance(running_item.get("size_vram"), int) else None),
        } if running_item else None,
    }



def runtime_diagnostics(
    model: str | None = None,
    context_tokens: int | None = None,
    purpose: str = "chat",
) -> dict[str, Any]:
    """Combine host telemetry with Ollama's observed loaded-model allocation."""
    hardware = detect_hardware()
    settings = get_settings()
    profile = purpose if purpose in {"chat", "learning", "programming"} else "chat"
    requested_context = context_tokens if isinstance(context_tokens, int) and not isinstance(context_tokens, bool) else settings.get(f"{profile}_ollama_num_ctx", settings.get("ollama_num_ctx", 2048))
    result: dict[str, Any] = {
        "hardware": hardware,
        "ollama_running_models": [],
        "runtime_limits": runtime_limits({
            "ollama_num_ctx": requested_context,
            "ollama_num_thread": settings.get(f"{profile}_ollama_num_thread", settings.get("ollama_num_thread", 0)),
            "cpu_resource_limit_percent": settings.get("cpu_resource_limit_percent", 90),
            "ram_budget_max_gb": settings.get("ram_budget_max_gb", 25),
            "ram_safety_reserve_gb": settings.get("ram_safety_reserve_gb", 4),
        }, hardware),
    }
    if settings.get(f"{profile}_llm_provider", "ollama") == "openai_compatible":
        result["provider"] = "openai_compatible"
        result["runtime_limits"] = {"num_ctx": requested_context, "cpu_threads": 0}
        if model:
            result["selected_model"] = {
                "name": model,
                "maximum_context_tokens": None,
                "recommended_context_tokens": None,
                "memory_estimate": None,
                "provider_metadata_available": False,
            }
        return result
    result["provider"] = "ollama"
    try:
        running = _request("/api/ps", timeout=4).get("models", [])
        if isinstance(running, list):
            result["ollama_running_models"] = [
                {
                    "name": item.get("name"),
                    "context_length": item.get("context_length"),
                    "size_bytes": item.get("size"),
                    "size_vram_bytes": item.get("size_vram"),
                    "processor": ("GPU" if isinstance(item.get("size_vram"), int) and item.get("size_vram") > 0 else "CPU" if isinstance(item.get("size_vram"), int) else None),
                }
                for item in running if isinstance(item, dict)
            ]
    except OllamaError as exc:
        result["ollama_ps_error"] = str(exc)
    if model:
        try:
            result["selected_model"] = model_details(model, context_tokens)
            maximum = result["selected_model"].get("maximum_context_tokens")
            result["runtime_limits"] = runtime_limits({
                "ollama_num_ctx": requested_context,
                "ollama_num_thread": settings.get(f"{profile}_ollama_num_thread", settings.get("ollama_num_thread", 0)),
                "cpu_resource_limit_percent": settings.get("cpu_resource_limit_percent", 90),
                "ram_budget_max_gb": settings.get("ram_budget_max_gb", 25),
                "ram_safety_reserve_gb": settings.get("ram_safety_reserve_gb", 4),
            }, hardware, maximum_context_tokens=maximum if isinstance(maximum, int) else None)
        except OllamaError as exc:
            result["selected_model_error"] = str(exc)
    return result


def normalize_openai_compatible_base_url(value: str) -> str:
    """Backward-compatible host wrapper around the portable LLM Runtime URL policy."""
    try:
        return _normalize_openai_base_url(value)
    except ProviderURLValidationError as exc:
        raise OllamaError(str(exc)) from exc

def _openai_compatible_chat(
    message: str,
    history: list[dict[str, str]] | None,
    system_prompt: str | None,
    *,
    purpose: str,
    model: str,
    timeout: int,
    num_predict: int | None,
    response_format: str | None = None,
    usage_out: dict[str, int] | None = None,
) -> str:
    """Call an OpenAI-compatible endpoint, including local LM Studio/vLLM/llama.cpp servers."""
    settings = get_settings()
    base_url = settings.get(f"{purpose}_llm_base_url", "")
    normalized_base = normalize_openai_compatible_base_url(base_url)
    parsed = urllib.parse.urlparse(normalized_base)
    api_key_env = settings.get(f"{purpose}_llm_api_key_env", "")
    headers = {"Content-Type": "application/json"}
    if api_key_env:
        if not isinstance(api_key_env, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,127}", api_key_env):
            raise OllamaError("The API-key environment variable name is invalid.")
        api_key = os.environ.get(api_key_env)
        if not api_key:
            raise OllamaError(f"The configured API-key environment variable '{api_key_env}' is not set.")
        if len(api_key) > 4096 or any(ord(character) < 32 for character in api_key):
            raise OllamaError("The configured API key contains invalid header characters or exceeds 4096 characters.")
        headers["Authorization"] = f"Bearer {api_key}"
    messages = []
    if isinstance(system_prompt, str) and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()[:6000]})
    for item in history or []:
        if item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
            messages.append({"role": item["role"], "content": item["content"][:12000]})
    message_limit = (
        256000 if purpose == "learning"
        else 72000 if purpose == "programming"
        else 16000 if purpose == "factual_review"
        else 12000
    )
    messages.append({"role": "user", "content": message[:message_limit]})
    payload: dict[str, Any] = {"model": model, "messages": messages, "stream": False}
    if num_predict is not None:
        if isinstance(num_predict, bool) or not isinstance(num_predict, int) or not 1 <= num_predict <= 8192:
            raise ValueError("num_predict must be an integer between 1 and 8192.")
        payload["max_tokens"] = num_predict
    if response_format == "json":
        payload["response_format"] = {"type": "json_object"}
    if purpose == "factual_review":
        payload["max_tokens"] = 500
    elif purpose == "research_plan":
        payload["max_tokens"] = 700
    request = urllib.request.Request(
        normalized_base + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST"
    )
    try:
        acquired = _INFERENCE_LOCK.acquire(timeout=max(1.0, min(float(timeout), 600.0)))
        if not acquired:
            raise OllamaError("Timed out waiting for the shared LLM inference slot.", retryable=True)
        try:
            if parsed.scheme == "http":
                _ensure_resource_headroom()
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}), _NoRedirectHandler()
            )
            with opener.open(request, timeout=max(5, min(int(timeout), 600))) as response:
                body = response.read(_MAX_RESPONSE_BYTES + 1)
        finally:
            _INFERENCE_LOCK.release()
        if len(body) > _MAX_RESPONSE_BYTES:
            raise OllamaError("LLM response exceeded the 8 MiB limit.")
        result = json.loads(body.decode("utf-8"))
        usage = result.get("usage") if isinstance(result, dict) else None
        if usage_out is not None and isinstance(usage, dict):
            for source_key, target_key in (
                ("prompt_tokens", "prompt_eval_count"),
                ("completion_tokens", "eval_count"),
                ("total_tokens", "total_tokens"),
            ):
                value = usage.get(source_key)
                if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
                    usage_out[target_key] = value
        choices = result.get("choices") if isinstance(result, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        content = choice.get("message", {}).get("content") if isinstance(choice, dict) else None
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content
                if isinstance(part, dict) and isinstance(part.get("text"), str)
            )
        if not isinstance(content, str) or not content.strip():
            raise OllamaError("The selected LLM returned no text content.")
        return content.strip()
    except urllib.error.HTTPError as exc:
        raise OllamaError(
            f"OpenAI-compatible provider returned HTTP {exc.code}.",
            retryable=exc.code in {408, 425, 429, 500, 502, 503, 504},
        ) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise OllamaError(
            f"OpenAI-compatible request failed: {type(exc).__name__}", retryable=True
        ) from exc


def chat(
    message: str,
    history: list[dict[str, str]] | None = None,
    system_prompt: str | None = None,
    *,
    purpose: str = "chat",
    model_override: str | None = None,
    num_predict: int | None = None,
    num_ctx_override: int | None = None,
) -> str:
    if purpose not in {"chat", "learning", "programming", "factual_review", "research_plan"}:
        raise ValueError("purpose must be chat, learning, programming, factual_review, or research_plan.")
    settings = get_settings()
    prefix = purpose
    provider_profile = purpose
    hardware = detect_hardware()
    request_timeout = int(settings.get(f"{prefix}_ollama_timeout_seconds", settings.get("ollama_timeout_seconds", 120)))
    if purpose in {"factual_review", "research_plan"}:
        request_timeout = max(1, min(request_timeout, 45))
    model = str(model_override if model_override is not None else settings.get(f"{prefix}_ollama_model", settings.get("ollama_model", "qwen2.5:7b"))).strip()
    if not model or len(model) > 200:
        raise ValueError("model must be a non-empty name of at most 200 characters.")
    provider = settings.get(f"{provider_profile}_llm_provider", "ollama")
    if provider == "openai_compatible":
        return _openai_compatible_chat(
            message, history, system_prompt, purpose=provider_profile, model=model,
            timeout=request_timeout, num_predict=num_predict,
        )
    if provider != "ollama":
        raise OllamaError(f"Unsupported {purpose} LLM provider: {provider}.")
    model_details_payload = _request("/api/show", {"model": model}, timeout=8)
    model_info = model_details_payload.get("model_info", {})
    model_details_meta = model_details_payload.get("details", {})
    architecture = model_details_meta.get("family") if isinstance(model_details_meta, dict) else None
    maximum_context = _model_context_metadata(model_info if isinstance(model_info, dict) else {}, architecture)
    configured_context = settings.get(f"{prefix}_ollama_num_ctx", settings.get("ollama_num_ctx", 4096))
    if num_ctx_override is not None:
        if (
            maximum_context is None
            or isinstance(num_ctx_override, bool)
            or not isinstance(num_ctx_override, int)
            or not 0 < num_ctx_override <= maximum_context
        ):
            raise OllamaError("The selected model cannot provide the required learning context length.")
        configured_context = max(int(configured_context), num_ctx_override)
    runtime_settings = {
        "ollama_num_ctx": configured_context,
        "ollama_num_thread": settings.get(f"{prefix}_ollama_num_thread", settings.get("ollama_num_thread", 0)),
        "cpu_resource_limit_percent": settings.get("cpu_resource_limit_percent", 90),
        "ram_budget_max_gb": settings.get("ram_budget_max_gb", 25),
        "ram_safety_reserve_gb": settings.get("ram_safety_reserve_gb", 4),
    }
    if maximum_context is None:
        raise OllamaError(
            f"Ollama did not publish a verifiable context_length for '{model}'; "
            "refusing to send a request with an unverified context limit."
        )
    tag = next((item for item in list_models() if item.get("name") == model), None)
    weight_bytes = tag.get("size") if isinstance(tag, dict) else None
    memory_estimate = _model_memory_estimate(
        model,
        model_info if isinstance(model_info, dict) else {},
        model_details_meta if isinstance(model_details_meta, dict) else {},
        weight_bytes,
    )
    hardware_safe_context = _recommended_context_tokens(maximum_context, memory_estimate, hardware)
    if hardware_safe_context is None:
        raise OllamaError(
            f"Cannot calculate a hardware-safe context for '{model}': verified model weights, "
            "KV-cache dimensions, or available-memory telemetry are missing or insufficient. "
            "No inference request was sent."
        )
    limits = runtime_limits(
        runtime_settings,
        hardware,
        maximum_context_tokens=maximum_context,
    )
    # Enforce all three ceilings at dispatch: configured request, model metadata,
    # and current measured host/GPU memory. Integrated shared RAM is never VRAM.
    limits["num_ctx"] = min(limits["num_ctx"], maximum_context, hardware_safe_context)
    if num_ctx_override is not None and limits["num_ctx"] < num_ctx_override:
        raise OllamaError(
            "The current safe RAM budget cannot provide the context required for this learning generation; "
            "the request was stopped rather than producing a truncated outline."
        )
    keep_alive = model_keep_alive(purpose, hardware, settings)
    messages = []
    if isinstance(system_prompt, str) and system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()[:6000]})
    for item in history or []:
        if item.get("role") in {"user", "assistant"} and isinstance(item.get("content"), str):
            messages.append({"role": item["role"], "content": item["content"][:12000]})
    message_limit = 16000 if purpose == "factual_review" else 12000
    if purpose == "programming":
        message_limit = min(72000, max(12000, int(settings.get("programming_source_max_chars", 12000)) + 6500))
    messages.append({"role": "user", "content": message[:message_limit]})
    options = {"num_ctx": limits["num_ctx"], "num_thread": limits["cpu_threads"]}
    if not bool(settings.get("gpu_enabled", False)):
        options["num_gpu"] = 0
    if num_predict is not None:
        if isinstance(num_predict, bool) or not isinstance(num_predict, int) or not 1 <= num_predict <= 8192:
            raise ValueError("num_predict must be an integer between 1 and 8192.")
        options["num_predict"] = num_predict
    if purpose == "factual_review":
        options["num_ctx"] = min(int(options["num_ctx"]), 4096)
        options["num_predict"] = 500
    elif purpose == "research_plan":
        options["num_ctx"] = min(int(options["num_ctx"]), 4096)
        options["num_predict"] = 700
    response = _request("/api/chat", {
        "model": model, "stream": False, "messages": messages, "keep_alive": keep_alive,
        "options": options,
    }, timeout=request_timeout)
    result = response.get("message", {}).get("content")
    if not isinstance(result, str) or not result.strip():
        raise OllamaError("Ollama returned an empty or unexpected chat response.", retryable=True)
    from .. import cost_estimation, usage_metrics
    prompt_tokens, completion_tokens = usage_metrics.token_counts(response)
    try:
        estimate = cost_estimation.estimate_model_usage(
            get_settings(), model, prompt_tokens, completion_tokens
        )
        estimated_cost = estimate.get("estimated_cost_microusd") if isinstance(estimate, dict) else None
    except Exception:
        estimated_cost = None
    usage_metrics.record_ollama_response(
        purpose=purpose,
        model=model,
        response=response,
        estimated_cost_microusd=estimated_cost,
    )
    return result



def _openai_compatible_embeddings(
    texts: list[str], *, model: str, timeout: int
) -> list[list[float]]:
    settings = get_settings()
    base_url = normalize_openai_compatible_base_url(
        settings.get("embedding_llm_base_url", "")
    )
    api_key_env = settings.get("embedding_llm_api_key_env", "")
    headers = {"Content-Type": "application/json"}
    if api_key_env:
        if not isinstance(api_key_env, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,127}", api_key_env):
            raise OllamaError("The embedding API-key environment variable name is invalid.")
        api_key = os.environ.get(api_key_env)
        if not api_key:
            raise OllamaError(f"The configured embedding API-key environment variable '{api_key_env}' is not set.")
        if len(api_key) > 4096 or any(ord(character) < 32 for character in api_key):
            raise OllamaError("The embedding API key contains invalid header characters or exceeds 4096 characters.")
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        base_url + "/embeddings",
        data=json.dumps({"model": model, "input": texts}).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        acquired = _INFERENCE_LOCK.acquire(timeout=max(1.0, min(float(timeout), 600.0)))
        if not acquired:
            raise OllamaError("Timed out waiting for the shared embedding inference slot.", retryable=True)
        try:
            if urllib.parse.urlparse(base_url).scheme == "http":
                _ensure_resource_headroom()
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({}), _NoRedirectHandler()
            )
            with opener.open(request, timeout=max(1, min(int(timeout), 600))) as response:
                body = response.read(_MAX_RESPONSE_BYTES + 1)
        finally:
            _INFERENCE_LOCK.release()
        if len(body) > _MAX_RESPONSE_BYTES:
            raise OllamaError("Embedding response exceeded the 8 MiB limit.")
        payload = json.loads(body.decode("utf-8"))
        rows = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or len(rows) != len(texts):
            raise OllamaError("OpenAI-compatible provider returned an unexpected embedding count.")
        ordered: list[list[float] | None] = [None] * len(texts)
        for row in rows:
            if not isinstance(row, dict):
                raise OllamaError("OpenAI-compatible provider returned an invalid embedding item.")
            index = row.get("index")
            vector = row.get("embedding")
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(texts):
                raise OllamaError("OpenAI-compatible provider returned an invalid embedding index.")
            if ordered[index] is not None or not isinstance(vector, list):
                raise OllamaError("OpenAI-compatible provider returned duplicate or invalid embedding data.")
            ordered[index] = vector
        if any(vector is None for vector in ordered):
            raise OllamaError("OpenAI-compatible provider omitted an embedding.")
        return [vector for vector in ordered if vector is not None]
    except urllib.error.HTTPError as exc:
        raise OllamaError(
            f"OpenAI-compatible embedding provider returned HTTP {exc.code}.",
            retryable=exc.code in {408, 425, 429, 500, 502, 503, 504},
        ) from exc
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise OllamaError(
            f"OpenAI-compatible embedding request failed: {type(exc).__name__}", retryable=True
        ) from exc


def embed(texts: list[str], model: str | None = None) -> list[list[float]]:
    """Generate bounded local embeddings; reject malformed vectors rather than caching them."""
    if not isinstance(texts, list) or not texts or len(texts) > 32:
        raise OllamaError("Embedding input must contain between 1 and 32 texts.")
    normalized: list[str] = []
    for text in texts:
        if not isinstance(text, str) or not text.strip() or len(text) > 6000:
            raise OllamaError("Each embedding input must contain 1–6000 characters.")
        normalized.append(text.strip())

    settings = get_settings()
    selected_model = str(model or settings.get("ollama_embedding_model", "nomic-embed-text")).strip()
    if not selected_model or len(selected_model) > 200:
        raise OllamaError("Embedding model name is invalid.")

    configured_timeout = int(settings["ollama_timeout_seconds"])
    if settings.get("embedding_llm_provider", "ollama") == "openai_compatible":
        embeddings = _openai_compatible_embeddings(
            normalized, model=selected_model, timeout=configured_timeout
        )
    elif settings.get("embedding_llm_provider", "ollama") == "ollama":
        response = _request(
            "/api/embed",
            {"model": selected_model, "input": normalized},
            timeout=max(1, min(configured_timeout, 8)),
        )
        embeddings = response.get("embeddings")
    else:
        raise OllamaError("Unsupported embedding provider.")
    if not isinstance(embeddings, list) or len(embeddings) != len(normalized):
        raise OllamaError("Ollama returned an unexpected embedding count.")

    validated: list[list[float]] = []
    dimension: int | None = None
    for vector in embeddings:
        if not isinstance(vector, list) or not vector or len(vector) > 8192:
            raise OllamaError("Ollama returned an invalid embedding vector.")
        values: list[float] = []
        for value in vector:
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise OllamaError("Ollama returned a non-finite or non-numeric embedding value.")
            values.append(float(value))
        if dimension is None:
            dimension = len(values)
        elif len(values) != dimension:
            raise OllamaError("Ollama returned embeddings with inconsistent dimensions.")
        validated.append(values)
    return validated

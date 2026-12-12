"""Autonomous Engineering's private Ollama and process-status adapters.

All external Ollama traffic is performed directly by this module; it does not
reuse the Host or LLM Runtime implementation.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

import psutil

from . import ollama_status
from ..adapters import ollama_metadata
from ..adapters.native_runner import native_runner_status


# Optional Host-only probes are injected at the public API composition boundary.
_HOST_STATUS_PORTS: dict[str, Any] = {}


def configure_host_status_ports(**ports: Any) -> None:
    """Inject Host-owned diagnostic probes without importing Host code here."""
    allowed = {
        "codex_status",
        "runner_status",
        "github_snapshot",
        "storage_pending_status",
    }
    unknown = set(ports) - allowed
    if unknown:
        raise ValueError("Unknown Host status ports: " + ", ".join(sorted(unknown)))
    if any(not callable(value) for value in ports.values()):
        raise TypeError("Host status ports must be callable.")
    _HOST_STATUS_PORTS.update(ports)


def _host_status_port(name: str):
    value = _HOST_STATUS_PORTS.get(name)
    if not callable(value):
        raise RuntimeError(f"Host status provider is not configured: {name}")
    return value



def call_host_status_port(name: str, **kwargs: Any):
    """Call one explicitly injected Host-owned status provider."""
    return _host_status_port(name)(**kwargs)



def _request(path: str, payload: dict[str, Any] | None = None, *, timeout: float = 4.0) -> dict[str, Any]:
    request = urllib.request.Request(
        "http://127.0.0.1:11434" + path,
        data=json.dumps(payload).encode("utf-8") if payload is not None else None,
        headers={"Accept": "application/json", **({"Content-Type": "application/json"} if payload is not None else {})},
        method="POST" if payload is not None else "GET",
    )
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), ollama_status.NoRedirectHandler()
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("Ollama response exceeded the configured safety limit.")
        result = json.loads(raw.decode("utf-8"))
        if not isinstance(result, dict):
            raise ValueError("Ollama returned a non-object response.")
        return result
    except (OSError, ValueError, urllib.error.URLError, TimeoutError) as exc:
        raise RuntimeError("The local Ollama endpoint is unavailable or returned invalid data.") from exc


def _find_running_model_entry(models: list[dict[str, Any]], model: str) -> dict[str, Any] | None:
    for item in models:
        if not isinstance(item, dict):
            continue
        if model in {item.get("name"), item.get("model")}:
            return item
    return None


def collect_ollama_status(
    model: str,
    *,
    is_codex_context_variant,
    allow_live_tool_probe: bool,
) -> dict[str, Any]:
    def recommended_context_details(selected_model, model_info, details, model_entry):
        running_payload = _request("/api/ps")
        running = running_payload.get("models", [])
        running_entry = _find_running_model_entry(running, selected_model) if isinstance(running, list) else None
        architecture = ollama_metadata.resolve_model_architecture(model_info, details.get("family"))
        weight_bytes = model_entry.get("size")
        if type(weight_bytes) is not int or weight_bytes <= 0:
            return "weight_metadata"
        running_context = running_entry.get("context_length") if running_entry is not None else None
        if running_entry is not None and (type(running_context) is not int or running_context <= 0):
            return "resident_context"
        available_bytes = psutil.virtual_memory().available
        if available_bytes <= 0:
            return None
        try:
            selection = ollama_metadata.select_context_window(
                model_info=model_info,
                architecture=architecture,
                model_weight_bytes=weight_bytes,
                available_memory_bytes=available_bytes,
                model_is_loaded=running_entry is not None,
                running_context_tokens=running_context,
            )
        except ollama_metadata.OllamaModelMetadataError:
            return None
        return selection["selected_context_tokens"]

    def tool_probe(payload: dict[str, Any]):
        try:
            running = _request("/api/ps").get("models", [])
            if isinstance(running, list) and _find_running_model_entry(running, str(payload.get("model") or "")) is None:
                payload["keep_alive"] = "0"
        except Exception:
            pass
        return _request("/api/chat", payload, timeout=45)

    return ollama_status.ollama_status(
        model,
        build_opener=urllib.request.build_opener,
        maximum_context_fn=ollama_metadata.maximum_context_tokens,
        supports_tool_calling_fn=ollama_metadata.supports_tool_calling,
        is_context_variant=is_codex_context_variant,
        recommended_context_details_fn=recommended_context_details,
        tool_probe_fn=tool_probe,
        allow_live_tool_probe=allow_live_tool_probe,
    )


def collect_storage_pending_status(*, storage_accessible, pending_work_status):
    """Compose storage and pending-work diagnostics without Host dependencies."""
    return {"accessible": storage_accessible(), "pending_work": pending_work_status()}


def collect_codex_status(*, which, run_command):
    """Expose the module-owned Codex readiness adapter."""
    return ollama_status.codex_status(which, run_command)


def collect_runner_status(*, native_state_enabled, execution_state_directory, process_iter):
    """Select the native runner state or portable process probe."""
    if native_state_enabled():
        return native_runner_status(execution_state_directory)
    return ollama_status.runner_status(process_iter)


def collect_github_snapshot(
    *,
    run_command,
    which,
    repository,
    workflow,
    default_interval_hours,
    allowed_interval_hours,
    model_pattern,
):
    """Collect the module-owned GitHub workflow snapshot."""
    return ollama_status.github_snapshot(
        run_command=run_command,
        which=which,
        repository=repository,
        workflow=workflow,
        default_interval_hours=default_interval_hours,
        allowed_interval_hours=allowed_interval_hours,
        model_pattern=model_pattern,
    )

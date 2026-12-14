"""Injected service layer for Autonomous Engineering status and repository controls."""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
import psutil
import urllib.error
import urllib.request
from typing import Any

try:
    from fastapi import HTTPException
except ImportError:  # The HTTP extra is optional for standalone package consumers.
    class HTTPException(RuntimeError):
        def __init__(self, status_code: int, detail: str):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

from ..domain.contracts import ACTIVE_RUN_STATES
from ..adapters.ollama_metadata import OllamaModelMetadataError, resolve_model_architecture


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Keep local Ollama status checks on the loopback endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_TOOL_PROBE_CACHE: dict[tuple[str, str], tuple[float, bool]] = {}
_TOOL_PROBE_TTL_SECONDS = 600
_MAX_OLLAMA_SHOW_RESPONSE_BYTES = 32 * 1024 * 1024


def _probe_tool_calling(request_fn, model: str, digest: str) -> bool:
    """Verify a real local tool-call response through Ollama's guarded inference path."""
    key = (model, digest)
    cached = _TOOL_PROBE_CACHE.get(key)
    now = time.monotonic()
    if cached and now - cached[0] < _TOOL_PROBE_TTL_SECONDS:
        return cached[1]
    payload = {
        "model": model,
        "stream": False,
        "messages": [
            {
                "role": "system",
                "content": "This is a local compatibility check. Call the provided function exactly once. Do not answer in plain text.",
            },
            {"role": "user", "content": "Call the compatibility probe function now."},
        ],
        "tools": [{
            "type": "function",
            "function": {
                "name": "autonomous_engineering_capability_probe",
                "description": "Confirms that the model can emit a structured tool call.",
                "parameters": {"type": "object", "properties": {}, "required": []},
            },
        }],
        "options": {"temperature": 0, "num_predict": 64},
        "think": False,
    }
    supported = False
    try:
        result = request_fn(payload)
        message = result.get("message") if isinstance(result, dict) else None
        calls = message.get("tool_calls") if isinstance(message, dict) else None
        supported = isinstance(calls, list) and any(
            isinstance(call, dict)
            and isinstance(call.get("function"), dict)
            and call["function"].get("name") == "autonomous_engineering_capability_probe"
            for call in calls
        )
    except Exception:
        supported = False
    _TOOL_PROBE_CACHE[key] = (now, supported)
    return supported


def ollama_status(model: str, *, build_opener, maximum_context_fn, supports_tool_calling_fn, is_context_variant, recommended_context_fn=None, recommended_context_details_fn=None, tool_probe_fn=None, allow_live_tool_probe: bool = True) -> dict[str, Any]:
    empty = {
        "online": False,
        "model": model,
        "model_installed": False,
        "model_selectable": False,
        "model_is_codex_context_variant": is_context_variant(model),
        "models": [],
        "selectable_models": [],
        "model_context_length": None,
        "model_recommended_context_length": None,
        "model_capabilities": [],
        "model_tools_metadata_available": False,
        "model_tools_verification_method": "unverified",
        "model_supports_tools": False,
        "model_metadata_available": False,
        "model_context_supported": False,
        "model_context_error": "A hardware-safe context allocation has not been verified.",
        "model_metadata_error": "Ollama metadata is unavailable.",
    }
    # Local Ollama metadata must never be sent through an environment proxy.
    opener = build_opener(
        urllib.request.ProxyHandler({}),
        NoRedirectHandler(),
    )
    request = urllib.request.Request(
        "http://127.0.0.1:11434/api/tags",
        headers={"Accept": "application/json"},
    )
    try:
        with opener.open(request, timeout=3) as response:
            body = response.read(8_000_001)
        if len(body) > 8_000_000:
            raise ValueError("Ollama /api/tags response exceeded the safety limit.")
        payload = json.loads(body.decode("utf-8"))
        models = payload.get("models", []) if isinstance(payload, dict) else []
        names = sorted({
            str(item.get("name", ""))
            for item in models
            if isinstance(item, dict) and item.get("name")
        })
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        return empty

    installed = bool(model) and model in names
    selected_is_context_variant = is_context_variant(model)
    selectable_names = [name for name in names if not is_context_variant(name)]
    result = {
        **empty,
        "online": True,
        "model_installed": installed,
        "model_selectable": installed and not selected_is_context_variant,
        "model_is_codex_context_variant": selected_is_context_variant,
        "models": names,
        "selectable_models": selectable_names,
        "model_metadata_error": (
            "The saved model is an internal Codex context variant; select its original Ollama model."
            if selected_is_context_variant else
            None if installed else
            "No Ollama model is saved in repository settings." if not model else
            "The saved model is not installed locally."
        ),
    }
    if not installed or selected_is_context_variant:
        return result

    show_request = urllib.request.Request(
        "http://127.0.0.1:11434/api/show",
        data=json.dumps({"model": model, "verbose": True}).encode("utf-8"),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with opener.open(show_request, timeout=5) as response:
            body = response.read(_MAX_OLLAMA_SHOW_RESPONSE_BYTES + 1)
        if len(body) > _MAX_OLLAMA_SHOW_RESPONSE_BYTES:
            raise ValueError("Ollama /api/show response exceeded the safety limit.")
        details_payload = json.loads(body.decode("utf-8"))
        if not isinstance(details_payload, dict):
            raise ValueError("Ollama /api/show returned an invalid response.")
        details = details_payload.get("details") if isinstance(details_payload.get("details"), dict) else {}
        model_info = details_payload.get("model_info") if isinstance(details_payload.get("model_info"), dict) else {}
        architecture = details.get("family")
        try:
            architecture = resolve_model_architecture(model_info, architecture)
        except OllamaModelMetadataError:
            architecture = architecture if isinstance(architecture, str) else None
        try:
            context_length = maximum_context_fn(model_info, architecture)
        except OllamaModelMetadataError:
            context_length = None
        raw_capabilities = details_payload.get("capabilities")
        capabilities = sorted({
            value for value in raw_capabilities
            if isinstance(value, str) and value
        }) if isinstance(raw_capabilities, list) else []
        tools_metadata_available = isinstance(raw_capabilities, list)
        model_entry = next(
            (item for item in models if isinstance(item, dict) and item.get("name") == model),
            {},
        )
        model_digest = str(model_entry.get("digest") or "")
        if tools_metadata_available:
            model_supports_tools = supports_tool_calling_fn(capabilities)
            tools_verification_method = "ollama_model_capabilities"
        else:
            model_supports_tools = False
            tools_verification_method = "unverified"
        metadata_available = context_length is not None
        recommended_context = None
        recommendation_error = None
        context_blocker = "context_metadata" if not metadata_available else "probe_unavailable"
        if metadata_available and (callable(recommended_context_details_fn) or callable(recommended_context_fn)):
            prefix = f"{architecture}." if isinstance(architecture, str) and architecture else ""
            kv_dimensions_present = bool(prefix) and all(
                isinstance(model_info.get(key), int)
                and not isinstance(model_info.get(key), bool)
                and model_info.get(key) > 0
                for key in (
                    f"{prefix}block_count",
                    f"{prefix}attention.key_length",
                    f"{prefix}attention.value_length",
                )
            ) and any(
                isinstance(model_info.get(f"{prefix}{suffix}"), int)
                and not isinstance(model_info.get(f"{prefix}{suffix}"), bool)
                and model_info.get(f"{prefix}{suffix}") > 0
                for suffix in ("attention.head_count_kv", "attention.head_count")
            )
            if not kv_dimensions_present:
                context_blocker = "kv_metadata"
                recommendation_error = "Ollama did not expose enough architecture-specific KV-cache metadata to calculate a hardware-safe context."
            else:
                try:
                    if callable(recommended_context_details_fn):
                        candidate = recommended_context_details_fn(model, model_info, details, model_entry)
                    else:
                        candidate = recommended_context_fn(model)
                    if isinstance(candidate, int) and not isinstance(candidate, bool) and candidate > 0:
                        recommended_context = min(candidate, context_length)
                        context_blocker = None
                    elif candidate in ("weight_metadata", "resident_context"):
                        context_blocker = candidate
                        recommendation_error = "Ollama did not expose enough runtime model metadata."
                    else:
                        context_blocker = "memory_budget"
                        recommendation_error = "Current hardware and model metadata do not yield a safe context allocation."
                except Exception as exc:
                    context_blocker = "probe_failed"
                    recommendation_error = f"Hardware context calculation failed: {type(exc).__name__}"
        context_supported = recommended_context is not None
        # Probe only after the hardware estimate: a first probe may load the model,
        # which changes free RAM and would otherwise cause the same weights to be
        # subtracted twice on the next status refresh.
        if not tools_metadata_available:
            if context_supported and callable(tool_probe_fn):
                if allow_live_tool_probe:
                    model_supports_tools = _probe_tool_calling(tool_probe_fn, model, model_digest)
                    tools_verification_method = "live_tool_call_probe" if model_supports_tools else "unverified"
                else:
                    cached_probe = _TOOL_PROBE_CACHE.get((model, model_digest))
                    if cached_probe and time.monotonic() - cached_probe[0] < _TOOL_PROBE_TTL_SECONDS:
                        model_supports_tools = cached_probe[1]
                        tools_verification_method = "live_tool_call_probe" if model_supports_tools else "unverified"
                    else:
                        tools_verification_method = "probe_required"
            else:
                tools_verification_method = "skipped_no_safe_context" if not context_supported else "probe_unavailable"
        result.update({
            "model_context_length": context_length,
            "model_recommended_context_length": recommended_context,
            "model_capabilities": capabilities,
            "model_tools_metadata_available": tools_metadata_available,
            "model_tools_verification_method": tools_verification_method,
            "model_supports_tools": model_supports_tools,
            "model_metadata_available": metadata_available,
            "model_context_supported": context_supported,
            "model_context_blocker": context_blocker,
            "model_context_error": (
                None if context_supported else
                recommendation_error if metadata_available else
                "Selected model context metadata is unavailable."
            ),
            "model_metadata_error": (
                None if metadata_available else
                "Ollama did not publish a valid architecture-specific context_length."
            ),
        })
    except (OSError, ValueError, urllib.error.URLError, TimeoutError) as exc:
        result["model_metadata_error"] = f"Could not verify selected-model metadata: {type(exc).__name__}"
    return result

def codex_status(which, run_command) -> dict[str, Any]:
    executable = which("codex")
    if not executable:
        return {"installed": False, "version": None}
    result = run_command([executable, "--version"], timeout=5)
    version = (result.stdout or "").strip()[:120] if result and result.returncode == 0 else None
    return {"installed": bool(version), "version": version}


def runner_status(process_iter) -> dict[str, Any]:
    found = False
    for process in process_iter(["name", "cmdline"]):
        try:
            name = (process.info.get("name") or "").casefold()
            command = " ".join(process.info.get("cmdline") or []).casefold()
            if "runner.listener" in name or "runner.listener" in command:
                found = True
                break
        except (psutil.Error, OSError):
            continue
    return {"running": found, "process_detected": found}


def _repository_variable_values(raw: str) -> dict[str, str]:
    rows = json.loads(raw)
    if not isinstance(rows, list):
        raise ValueError("Expected a repository-variable list.")
    values: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid repository-variable row.")
        name, value = row.get("name"), row.get("value")
        if not isinstance(name, str) or not name or name in values or not isinstance(value, str):
            raise ValueError("Invalid repository-variable name or value.")
        values[name] = value
    return values


def github_snapshot(*, run_command, which, repository, workflow, default_interval_hours, allowed_interval_hours, model_pattern) -> dict[str, Any]:
    gh = which("gh")
    if not gh:
        return {
            "cli_installed": False,
            "authenticated": False,
            "recent_runs": [],
            "runs_available": False,
        }
    auth = run_command([gh, "auth", "status", "--hostname", "github.com"], timeout=8)
    authenticated = bool(auth and auth.returncode == 0)
    recent_runs: list[dict[str, Any]] = []
    runs_available = False
    settings_available = False
    settings = {"model": "", "interval_hours": default_interval_hours, "execution_mode": "continuous", "paused": False}
    if authenticated:
        # The run inventory and repository settings are independent reads.
        # Fetch them concurrently so one slow GitHub CLI call does not add its
        # full timeout to the other call on every dashboard refresh.
        with ThreadPoolExecutor(max_workers=2, thread_name_prefix="autonomous-status-gh") as pool:
            runs_future = pool.submit(
                run_command,
                [
                    gh, "run", "list", "--repo", repository, "--workflow", workflow,
                    "--limit", "30", "--json",
                    "databaseId,status,conclusion,createdAt,url,headBranch",
                ],
                timeout=12,
            )
            variables_future = pool.submit(
                run_command,
                [gh, "variable", "list", "--repo", repository, "--json", "name,value"],
                timeout=12,
            )
            result = runs_future.result()
            variables = variables_future.result()
        if result and result.returncode == 0:
            try:
                parsed = json.loads(result.stdout)
                if isinstance(parsed, list):
                    mapped_runs = [
                        {
                            "id": item.get("databaseId"),
                            "status": item.get("status"),
                            "conclusion": item.get("conclusion"),
                            "created_at": item.get("createdAt"),
                            "url": item.get("url"),
                            "branch": item.get("headBranch"),
                        }
                        for item in parsed
                        if isinstance(item, dict)
                    ]
                    recent_runs = mapped_runs[:5]
                    visible_ids = {item["id"] for item in recent_runs}
                    recent_runs.extend(
                        item for item in mapped_runs[5:]
                        if item.get("status") in ACTIVE_RUN_STATES and item.get("id") not in visible_ids
                    )
                    runs_available = True
            except ValueError:
                recent_runs = []
        if variables and variables.returncode == 0:
            try:
                configured = _repository_variable_values(variables.stdout)
                candidate_model = configured.get("AUTONOMOUS_ENGINEERING_MODEL", "")
                candidate_interval = configured.get("AUTONOMOUS_ENGINEERING_INTERVAL_HOURS", "")
                candidate_mode = configured.get("AUTONOMOUS_ENGINEERING_MODE", "continuous")
                settings["paused"] = configured.get("AUTONOMOUS_ENGINEERING_PAUSED", "false").lower() == "true"
                if model_pattern.fullmatch(candidate_model):
                    settings["model"] = candidate_model
                if candidate_interval.isdigit() and int(candidate_interval) in allowed_interval_hours:
                    settings["interval_hours"] = int(candidate_interval)
                if candidate_mode in {"scheduled", "continuous"}:
                    settings["execution_mode"] = candidate_mode
                settings_available = True
            except (ValueError, TypeError):
                pass
    return {
        "cli_installed": True,
        "authenticated": authenticated,
        "recent_runs": recent_runs,
        "runs_available": runs_available,
        "settings": settings,
        "settings_available": settings_available,
    }


def save_repository_variables(gh: str, updates: tuple[tuple[str, str], ...], *, run_command, repository) -> None:
    """Apply repository-variable updates as a rollback-protected transaction."""
    listing = run_command(
        [gh, "variable", "list", "--repo", repository, "--json", "name,value"],
        timeout=12,
    )
    if not listing or listing.returncode != 0:
        raise HTTPException(
            status_code=502,
            detail="Could not snapshot existing GitHub repository settings; no settings were changed.",
        )
    try:
        previous = _repository_variable_values(listing.stdout)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="GitHub returned invalid repository-variable state; no settings were changed.",
        ) from exc
    applied: list[str] = []
    for name, value in updates:
        result = run_command(
            [gh, "variable", "set", name, "--body", value, "--repo", repository],
            timeout=15,
        )
        if result and result.returncode == 0:
            applied.append(name)
            continue

        rollback_errors: list[str] = []
        # Include the failed write itself: a client timeout/non-zero exit can
        # occur after GitHub accepted the update, so its remote state is uncertain.
        for changed_name in reversed([*applied, name]):
            if changed_name in previous:
                rollback = run_command(
                    [gh, "variable", "set", changed_name, "--body", previous[changed_name], "--repo", repository],
                    timeout=15,
                )
            else:
                rollback = run_command(
                    [gh, "variable", "delete", changed_name, "--repo", repository],
                    timeout=15,
                )
            if not rollback or rollback.returncode != 0:
                verification = run_command(
                    [gh, "variable", "list", "--repo", repository, "--json", "name,value"],
                    timeout=12,
                )
                try:
                    observed_values = (
                        _repository_variable_values(verification.stdout)
                        if verification and verification.returncode == 0 else None
                    )
                except (TypeError, ValueError):
                    observed_values = None
                restored = (
                    observed_values is not None
                    and (
                        observed_values.get(changed_name) == previous[changed_name]
                        if changed_name in previous
                        else changed_name not in observed_values
                    )
                )
                if not restored:
                    rollback_errors.append(changed_name)
        if rollback_errors:
            detail = (
                f"Saving {name} failed and rollback could not restore: "
                + ", ".join(rollback_errors)
                + ". Inspect the repository Actions variables before retrying."
            )
        else:
            detail = f"Saving {name} failed; all earlier changes were rolled back."
        raise HTTPException(status_code=502, detail=detail)

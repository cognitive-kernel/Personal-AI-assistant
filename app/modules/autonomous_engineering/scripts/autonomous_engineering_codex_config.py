"""Codex CLI model catalog, context validation, and bounded runtime construction."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

try:
    from .autonomous_engineering_codex_runner import capture_parent_chain
except ImportError:  # Direct execution from this module's scripts directory.
    from autonomous_engineering_codex_runner import capture_parent_chain


ROOT = Path(os.environ.get("GITHUB_WORKSPACE") or Path.cwd()).resolve()


def _is_windows_runtime() -> bool:
    """Isolate platform detection so tests do not mutate pathlib global state."""
    return os.name == "nt"
CODEX_SMOKE_TIMEOUT_SECONDS = 300
CODEX_TASK_TIMEOUT_SECONDS = 1800


def codex_command(
    executable: str,
    arguments: list[str],
    *,
    timeout_seconds: int | None = None,
    parent_job_managed: bool = False,
    parent_group_managed: bool = False,
) -> list[str]:
    """Run Codex through an owner-aware supervisor, preserving the native CLI contract."""
    if not isinstance(executable, str) or not executable:
        raise ValueError("Codex executable must be a non-empty string.")
    if not isinstance(arguments, list) or any(not isinstance(item, str) or not item for item in arguments):
        raise ValueError("Codex arguments must be a list of non-empty strings.")
    if not isinstance(parent_job_managed, bool) or not isinstance(parent_group_managed, bool):
        raise ValueError("Parent process ownership flags must be booleans.")
    if parent_job_managed and parent_group_managed:
        raise ValueError("Windows Job Object and POSIX process-group ownership are mutually exclusive.")
    if timeout_seconds is None:
        try:
            report_index = arguments.index("--output-last-message")
            report_name = Path(arguments[report_index + 1]).name
        except (ValueError, IndexError):
            report_name = ""
        timeout_seconds = CODEX_SMOKE_TIMEOUT_SECONDS if report_name.startswith("codex-sandbox-") else CODEX_TASK_TIMEOUT_SECONDS
    if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or timeout_seconds < 1:
        raise ValueError("Codex timeout must be a positive integer.")
    if Path(executable).suffix.casefold() in {".cmd", ".bat"}:
        native_command = [
            os.getenv("COMSPEC", "cmd.exe"), "/d", "/c", "call",
            executable, *arguments,
        ]
    else:
        native_command = [executable, *arguments]
    runner = Path(__file__).with_name("autonomous_engineering_codex_runner.py")
    command = [
        sys.executable, str(runner),
        "--timeout-seconds", str(timeout_seconds),
        "--parent-chain", json.dumps(capture_parent_chain(), separators=(",", ":")),
    ]
    if parent_job_managed:
        command.append("--parent-job-managed")
    if parent_group_managed:
        command.append("--parent-group-managed")
    return [*command, "--", *native_command]


def _verified_codex_context_window() -> int:
    raw_context = os.getenv("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH", "").strip()
    if not raw_context:
        raise ValueError(
            "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH is missing; configure the selected provider model context before Codex."
        )
    try:
        context_window = int(raw_context)
    except ValueError:
        raise ValueError("AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH must be an integer.") from None
    if context_window <= 0:
        raise ValueError("Codex context window must be a positive integer selected for the configured provider model.")
    return context_window


def write_codex_model_catalog(model: str, context_window: int | None = None) -> Path:
    """Provide Codex metadata using the exact context selected and verified for the configured provider."""
    if context_window is None:
        context_window = _verified_codex_context_window()
    if isinstance(context_window, bool) or not isinstance(context_window, int) or context_window <= 0:
        raise ValueError("Codex context window must be a positive integer selected by the verified Ollama preflight.")
    safe_model = re.sub(r"[^A-Za-z0-9_.-]", "_", model)
    catalog_path = Path(tempfile.gettempdir()) / f"codex-model-catalog-{os.getpid()}-{safe_model}.json"
    catalog = {
        "models": [
            {
                "slug": model,
                "display_name": model,
                "context_window": context_window,
                "shell_type": "default",
                "visibility": "list",
                "supported_in_api": True,
                "priority": 0,
                "truncation_policy": {"mode": "bytes", "limit": 10000},
                "input_modalities": ["text"],
                "base_instructions": "",
                "support_verbosity": True,
                "default_verbosity": "low",
                "supports_parallel_tool_calls": False,
                "supports_reasoning_summaries": False,
                "supported_reasoning_levels": [
                    {"effort": "low", "description": "Low reasoning effort"},
                    {"effort": "medium", "description": "Medium reasoning effort"},
                    {"effort": "high", "description": "High reasoning effort"},
                ],
                "experimental_supported_tools": [],
            }
        ]
    }
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    return catalog_path


def codex_arguments(model: str, report: str) -> list[str]:
    try:
        from .autonomous_engineering_provider_config import resolve_provider_environment
    except ImportError:
        from autonomous_engineering_provider_config import resolve_provider_environment
    provider_config = resolve_provider_environment()
    provider = str(provider_config["provider"])
    # Windows sandbox configuration is optional and is never required on Linux.
    backend = os.getenv("CODEX_WINDOWS_SANDBOX_BACKEND", "mxc").strip().casefold()
    if _is_windows_runtime() and backend not in {"mxc", "elevated", "unelevated"}:
        raise ValueError("CODEX_WINDOWS_SANDBOX_BACKEND must be 'mxc', 'elevated', or 'unelevated'.")
    reasoning_effort = os.getenv("CODEX_MODEL_REASONING_EFFORT", "").strip().casefold()
    if reasoning_effort and reasoning_effort not in {"low", "medium", "high"}:
        raise ValueError("CODEX_MODEL_REASONING_EFFORT must be 'low', 'medium', or 'high'.")
    context_window = _verified_codex_context_window()
    catalog_path = write_codex_model_catalog(model, context_window=context_window)
    print(f"Codex model catalog metadata: model={model}, context_window={context_window}")
    is_smoke = Path(report).name.startswith("codex-sandbox-")
    model_family = model.rsplit("/", 1)[-1].partition(":")[0].casefold()
    if is_smoke and not reasoning_effort and model_family == "qwen3":
        # Qwen3 enables thinking when the Ollama Responses request omits effort.
        # The short smoke checks one tool round trip, so send think=false via
        # Responses' effort=none without changing the engineering task profile.
        reasoning_effort = "none"
    arguments = [
        "exec", "-c", f'model_provider="{provider}"',
        "--sandbox", "workspace-write",
        "--model", model, "--cd", str(ROOT),
        "--output-last-message", report, "--json", "-",
    ]
    # On Windows, the legacy workspace-write policy can project the Unix
    # /tmp special root onto a drive-root path and create an unsupported split
    # writable-root set for exec_command. Exclude that unintended root while
    # preserving the workspace and the normal per-user temp directory.
    # Default local profile: model_provider="ollama-local" and
    # model_providers.ollama-local.base_url=http://127.0.0.1:11434/v1/.
    config_overrides = [
        f"model_catalog_json={json.dumps(str(catalog_path))}",
        f'model_providers.{provider}.name="{provider}"',
        f"model_providers.{provider}.base_url={json.dumps(str(provider_config['base_url']))}",
        f"model_providers.{provider}.wire_api={json.dumps(str(provider_config['wire_api']))}",
        f"model_providers.{provider}.requires_openai_auth={str(provider_config['requires_auth']).lower()}",
        # Keep the smoke probe strict and fast. Production task streams may need a
        # longer first-token window on a local 20B model; controller-level retries
        # already preserve the task/checkpoint, so avoid nested provider retries.
        f"model_providers.{provider}.stream_idle_timeout_ms=" + ("120000" if is_smoke else "900000"),
        f"model_providers.{provider}.stream_max_retries=0",
        f"model_providers.{provider}.request_max_retries=0",
    ]
    if _is_windows_runtime():
        config_overrides.extend([
            "sandbox_workspace_write.exclude_slash_tmp=true",
            f"windows.sandbox={json.dumps(backend)}",
        ])
    if provider_config["requires_auth"]:
        config_overrides.append(
            f"model_providers.{provider}.env_key={json.dumps(str(provider_config['api_key_env']))}"
        )
    if is_smoke:
        # The probe needs the workspace shell, not the large schemas for normal
        # collaboration, goals, image viewing or web search.
        config_overrides.extend([
            "features.multi_agent=false",
            "features.goals=false",
            "features.view_image=false",
            'web_search="disabled"',
        ])
    if reasoning_effort:
        config_overrides.insert(0, f'model_reasoning_effort="{reasoning_effort}"')
    arguments[5:5] = [part for override in config_overrides for part in ("-c", override)]
    return arguments

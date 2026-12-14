"""Environment-backed configuration owned by the Learning module."""
from __future__ import annotations

import json
import os
from copy import deepcopy
from typing import Any

_ENV_ALIASES = {
    "learning_ollama_model": ("LEARNING_OLLAMA_MODEL", "OLLAMA_MODEL"),
    "learning_ollama_num_ctx": ("LEARNING_OLLAMA_NUM_CTX", "OLLAMA_NUM_CTX"),
    "learning_ollama_num_thread": ("LEARNING_OLLAMA_NUM_THREAD", "OLLAMA_NUM_THREAD"),
    "learning_ollama_timeout_seconds": (
        "LEARNING_OLLAMA_TIMEOUT_SECONDS",
        "OLLAMA_TIMEOUT_SECONDS",
    ),
}

_DEFAULTS: dict[str, Any] = {
    "learning_source_max_chars": 12000,
    "ollama_model": "gpt-oss:20b",
    "ollama_num_ctx": 2048,
    "ollama_num_thread": 0,
    "ollama_timeout_seconds": 300,
    "learning_llm_provider": "ollama",
    "learning_model_cost_profiles": {},
    "learning_model_minimum_quality_score": 0.0,
    "learning_task_budget_microusd": None,
    "learning_ollama_model": "gpt-oss:20b",
    "learning_llm_base_url": "",
    "learning_llm_api_key_env": "",
    "learning_ollama_num_ctx": 2048,
    "learning_ollama_num_thread": 0,
    "learning_ollama_timeout_seconds": 300,
    "learning_model_pricing_json": "",
    "cpu_resource_limit_percent": 90,
    "ram_budget_max_gb": 25,
    "ram_safety_reserve_gb": 4,
}

SUPPORTED_SETTING_KEYS = frozenset(_DEFAULTS)


def _parse_value(key: str, raw: Any, default: Any) -> Any:
    if isinstance(default, dict):
        value = json.loads(raw) if isinstance(raw, str) else raw
        if not isinstance(value, dict):
            raise ValueError(f"{key} must be a JSON object.")
        return value
    if default is None:
        if raw is None or raw == "" or raw == "null":
            return None
        value = int(raw)
        if value < 0:
            raise ValueError(f"{key} must be a non-negative integer.")
        return value
    if isinstance(default, bool):
        if isinstance(raw, bool):
            return raw
        if str(raw).lower() not in {"true", "false"}:
            raise ValueError(f"{key} must be true or false.")
        return str(raw).lower() == "true"
    if isinstance(default, int):
        return int(raw)
    if isinstance(default, float):
        return float(raw)
    if isinstance(default, str):
        if not isinstance(raw, str):
            raise ValueError(f"{key} must be a string.")
        return raw
    raise TypeError(f"Unsupported Learning setting type for {key}.")


def get_settings() -> dict[str, Any]:
    """Return a fresh settings mapping; no Host settings database is consulted."""
    values = deepcopy(_DEFAULTS)
    raw_payload = os.getenv("LEARNING_SETTINGS_JSON")
    if raw_payload:
        payload = json.loads(raw_payload)
        if not isinstance(payload, dict):
            raise ValueError("LEARNING_SETTINGS_JSON must contain a JSON object.")
        unknown = set(payload) - set(_DEFAULTS)
        if unknown:
            raise ValueError(f"Unknown Learning settings: {', '.join(sorted(unknown))}")
        for key, raw in payload.items():
            values[key] = _parse_value(key, raw, _DEFAULTS[key])

    for key, default in _DEFAULTS.items():
        env_names = _ENV_ALIASES.get(key, (key.upper(),))
        for env_name in env_names:
            raw = os.getenv(env_name)
            if raw is not None:
                values[key] = _parse_value(key, raw, default)
                break
    return values


__all__ = ["get_settings", "SUPPORTED_SETTING_KEYS"]

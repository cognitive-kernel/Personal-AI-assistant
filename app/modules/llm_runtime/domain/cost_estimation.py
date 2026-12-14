"""Configurable model cost and energy estimation for LLM Runtime.

Unknown rates remain unknown; this module never invents provider pricing.
"""
from __future__ import annotations

import json
import math
from typing import Any


def model_cost_profiles(settings: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = settings.get("learning_model_cost_profiles", {})
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            return {}
    if not isinstance(raw, dict):
        return {}
    result: dict[str, dict[str, Any]] = {}
    for name, profile in raw.items():
        if not isinstance(name, str) or not name.strip() or not isinstance(profile, dict):
            continue
        input_rate = profile.get("input_cost_microusd_per_1k_tokens")
        output_rate = profile.get("output_cost_microusd_per_1k_tokens")
        quality = profile.get("quality_score")
        if any(
            isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value < 0
            for value in (input_rate, output_rate)
        ):
            continue
        if (
            isinstance(quality, bool) or not isinstance(quality, (int, float))
            or not math.isfinite(quality) or not 0 <= quality <= 1
        ):
            continue
        energy = profile.get("energy_wh_per_1k_tokens")
        if energy is not None and (
            isinstance(energy, bool) or not isinstance(energy, (int, float))
            or not math.isfinite(energy) or energy < 0
        ):
            continue
        result[name.strip()] = {
            "input_cost_microusd_per_1k_tokens": int(input_rate),
            "output_cost_microusd_per_1k_tokens": int(output_rate),
            "quality_score": float(quality),
            "energy_wh_per_1k_tokens": float(energy) if energy is not None else None,
            "provider": str(profile.get("provider", "unspecified"))[:80],
        }
    return result


def estimate_model_usage(
    settings: dict[str, Any], model_name: str, prompt_tokens: int, completion_tokens: int
) -> dict[str, Any]:
    """Estimate cost/energy only when explicit administrator rates are configured."""
    for value, field in ((prompt_tokens, "prompt_tokens"), (completion_tokens, "completion_tokens")):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise ValueError(f"{field} must be a non-negative integer.")
    profile = model_cost_profiles(settings).get(model_name)
    if profile is None:
        return {
            "estimated_cost_microusd": None,
            "estimated_energy_wh": None,
            "cost_status": "unknown_rate",
            "provider": None,
        }
    cost = round(
        prompt_tokens * profile["input_cost_microusd_per_1k_tokens"] / 1000
        + completion_tokens * profile["output_cost_microusd_per_1k_tokens"] / 1000
    )
    energy_rate = profile["energy_wh_per_1k_tokens"]
    energy = (
        (prompt_tokens + completion_tokens) * energy_rate / 1000
        if energy_rate is not None else None
    )
    return {
        "estimated_cost_microusd": max(0, int(cost)),
        "estimated_energy_wh": round(energy, 6) if energy is not None else None,
        "cost_status": "configured_estimate",
        "provider": profile["provider"],
    }

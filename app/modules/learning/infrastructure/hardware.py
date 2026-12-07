"""Learning-owned host resource detection and inference limits."""
from __future__ import annotations

import os
from typing import Any


def detect_hardware() -> dict[str, Any]:
    """Collect only the local CPU and memory facts required by Learning."""
    logical_cpu_count = max(1, int(os.cpu_count() or 1))
    total_ram_gb = None
    available_ram_gb = None
    cpu_utilization_percent = None
    try:
        import psutil

        memory = psutil.virtual_memory()
        total_ram_gb = round(float(memory.total) / (1024**3), 2)
        available_ram_gb = round(float(memory.available) / (1024**3), 2)
        cpu_utilization_percent = round(float(psutil.cpu_percent(interval=0.1)), 1)
    except (ImportError, OSError, RuntimeError, ValueError):
        pass
    return {
        "logical_cpu_count": logical_cpu_count,
        "cpu_count": logical_cpu_count,
        "total_ram_gb": total_ram_gb,
        "available_ram_gb": available_ram_gb,
        "cpu_utilization_percent": cpu_utilization_percent,
        "gpu_available": False,
        "gpu_devices": [],
        "provider": "learning-local-hardware",
    }


def runtime_limits(
    settings: dict[str, Any],
    hardware: dict[str, Any] | None = None,
    maximum_context_tokens: int | None = None,
) -> dict[str, Any]:
    """Calculate conservative Learning inference limits from local resources."""
    profile = hardware if isinstance(hardware, dict) else detect_hardware()
    logical_cpu_count = profile.get("logical_cpu_count") or profile.get("cpu_count") or os.cpu_count() or 1
    try:
        logical_cpu_count = max(1, int(logical_cpu_count))
    except (TypeError, ValueError, OverflowError):
        logical_cpu_count = max(1, int(os.cpu_count() or 1))
    try:
        cpu_limit_percent = int(settings.get("cpu_resource_limit_percent", 90))
    except (TypeError, ValueError, OverflowError):
        cpu_limit_percent = 90
    cpu_limit_percent = min(100, max(10, cpu_limit_percent))
    max_threads = max(1, min(logical_cpu_count, round(logical_cpu_count * cpu_limit_percent / 100)))
    try:
        requested_threads = int(settings.get("ollama_num_thread", settings.get("learning_ollama_num_thread", 0)))
    except (TypeError, ValueError, OverflowError):
        requested_threads = 0
    cpu_threads = max_threads if requested_threads <= 0 else min(max_threads, requested_threads)
    try:
        requested_context = int(
            settings.get("learning_ollama_num_ctx", settings.get("ollama_num_ctx", 2048))
        )
    except (TypeError, ValueError, OverflowError):
        requested_context = 2048
    requested_context = max(512, requested_context)
    if maximum_context_tokens is not None:
        try:
            requested_context = min(requested_context, max(512, int(maximum_context_tokens)))
        except (TypeError, ValueError, OverflowError):
            pass
    total_ram = profile.get("total_ram_gb")
    available_ram = profile.get("available_ram_gb")
    try:
        total_ram = float(total_ram) if total_ram is not None else None
    except (TypeError, ValueError, OverflowError):
        total_ram = None
    try:
        available_ram = float(available_ram) if available_ram is not None else None
    except (TypeError, ValueError, OverflowError):
        available_ram = None
    try:
        maximum_ram_budget = max(1.0, float(settings.get("ram_budget_max_gb", 25)))
    except (TypeError, ValueError, OverflowError):
        maximum_ram_budget = 25.0
    try:
        safety_reserve = max(0.0, float(settings.get("ram_safety_reserve_gb", 4)))
    except (TypeError, ValueError, OverflowError):
        safety_reserve = 4.0
    ram_budget = maximum_ram_budget
    if available_ram is not None:
        ram_budget = max(0.0, min(maximum_ram_budget, available_ram - safety_reserve))
    return {
        "max_threads": max_threads,
        "cpu_threads": cpu_threads,
        "num_ctx": requested_context,
        "maximum_context_tokens": maximum_context_tokens,
        "total_ram_gb": total_ram,
        "available_ram_gb": available_ram,
        "ram_budget_gb": round(ram_budget, 2),
        "cpu_limit_percent": cpu_limit_percent,
        "cpu_utilization_percent": profile.get("cpu_utilization_percent"),
        "gpu_available": bool(profile.get("gpu_available", False)),
    }


def dynamic_ram_budget_gb(settings: dict[str, Any], hardware: dict[str, Any] | None = None) -> float:
    return float(runtime_limits(settings, hardware).get("ram_budget_gb", 0.0))


__all__ = ["detect_hardware", "dynamic_ram_budget_gb", "runtime_limits"]

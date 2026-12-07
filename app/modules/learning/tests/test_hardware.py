from __future__ import annotations

import os
import sys
from types import SimpleNamespace

from learning_module.infrastructure import hardware


def test_detect_hardware_collects_cpu_and_memory(monkeypatch):
    fake_psutil = SimpleNamespace(
        virtual_memory=lambda: SimpleNamespace(total=16 * 1024**3, available=8 * 1024**3),
        cpu_percent=lambda interval: 23.5,
    )
    monkeypatch.setitem(sys.modules, "psutil", fake_psutil)
    monkeypatch.setattr(os, "cpu_count", lambda: 8)

    result = hardware.detect_hardware()

    assert result["logical_cpu_count"] == 8
    assert result["total_ram_gb"] == 16.0
    assert result["available_ram_gb"] == 8.0
    assert result["cpu_utilization_percent"] == 23.5


def test_runtime_limits_respect_cpu_memory_and_context_caps():
    result = hardware.runtime_limits(
        {
            "cpu_resource_limit_percent": 90,
            "learning_ollama_num_ctx": 8192,
            "ram_budget_max_gb": 20,
            "ram_safety_reserve_gb": 4,
        },
        {
            "logical_cpu_count": 8,
            "total_ram_gb": 16,
            "available_ram_gb": 12,
            "cpu_utilization_percent": 15,
        },
        maximum_context_tokens=4096,
    )

    assert result["max_threads"] == 7
    assert result["cpu_threads"] == 7
    assert result["num_ctx"] == 4096
    assert result["ram_budget_gb"] == 8.0
    assert result["gpu_available"] is False

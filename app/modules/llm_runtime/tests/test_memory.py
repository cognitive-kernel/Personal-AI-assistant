import pytest

from llm_runtime.memory import _dedicated_gpu_budget_gb, _model_memory_estimate


def test_integrated_gpu_shared_memory_is_not_counted_as_dedicated_vram():
    hardware = {"gpu_devices": [{"device_type": "integrated", "vendor": "intel", "name": "Iris Xe", "memory_free_mb": 8192}]}
    assert _dedicated_gpu_budget_gb(hardware) is None


def test_dedicated_gpu_memory_requires_one_measured_device():
    hardware = {"gpu_devices": [{"device_type": "discrete", "vendor": "nvidia", "name": "RTX", "memory_free_mb": 8192}]}
    assert _dedicated_gpu_budget_gb(hardware) == 8.0
    assert _dedicated_gpu_budget_gb({"gpu_devices": hardware["gpu_devices"] * 2}) is None


def test_model_memory_estimate_requires_verified_dimensions_and_weights():
    info = {
        "qwen.block_count": 28,
        "qwen.attention.head_count_kv": 4,
        "qwen.attention.key_length": 128,
        "qwen.attention.value_length": 128,
    }
    result = _model_memory_estimate("model", info, {"family": "qwen"}, 2 * 1024**3, 4096)
    assert result is not None
    assert result["weight_size_bytes"] == 2 * 1024**3
    assert result["context_tokens"] == 4096
    assert result["kv_cache_bytes_per_token_upper_bound"] >= result["kv_cache_bytes_per_token_fp16"]


def test_model_memory_estimate_fails_closed_when_metadata_is_missing():
    assert _model_memory_estimate("model", {}, {}, 1024**3, 4096) is None

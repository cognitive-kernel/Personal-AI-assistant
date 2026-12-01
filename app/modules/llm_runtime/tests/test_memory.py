import pytest

from llm_runtime.memory import _dedicated_gpu_budget_gb, _model_memory_estimate, recommended_context_tokens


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



def test_recommended_context_uses_injected_memory_budget():
    estimate = {
        "weights_gib": 2.0,
        "overhead_gib": 0.5,
        "kv_cache_bytes_per_token_upper_bound": 1024 * 1024,
    }
    selected = recommended_context_tokens(
        10000, estimate, {},
        settings={"gpu_enabled": False},
        memory_budget_provider=lambda _settings, _hardware: 8.0,
    )
    assert selected == 5632


def test_recommended_context_adds_existing_cache_only_for_loaded_models():
    estimate = {
        "weights_gib": 5.0,
        "overhead_gib": 0.5,
        "kv_cache_bytes_per_token_upper_bound": 1024 * 1024,
    }
    assert recommended_context_tokens(
        10000, estimate, {},
        settings={},
        memory_budget_provider=lambda _settings, _hardware: 1.0,
        model_is_loaded=True,
        running_context_tokens=512,
    ) == 1024
    assert recommended_context_tokens(
        10000, estimate, {},
        settings={},
        memory_budget_provider=lambda _settings, _hardware: 1.0,
        model_is_loaded=True,
    ) is None


def test_recommended_context_fails_closed_without_measured_budget():
    assert recommended_context_tokens(
        10000, {"weights_gib": 1, "overhead_gib": 0.5,
                "kv_cache_bytes_per_token_upper_bound": 1024},
        {}, settings={}, memory_budget_provider=lambda *_args: None,
    ) is None

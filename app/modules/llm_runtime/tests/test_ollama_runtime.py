import pytest

from llm_runtime import ollama


class FakeHardware:
    def detect_hardware(self):
        return {"cpu_count": 4, "ram_total_gb": 16}

    def ensure_resource_headroom(self, settings):
        return None

    def model_keep_alive(self, purpose, hardware, settings):
        return "0"

    def runtime_limits(self, settings, hardware, *, maximum_context_tokens=None):
        return {"num_ctx": min(2048, maximum_context_tokens or 2048), "cpu_threads": 2}

    def dynamic_ram_budget_gb(self, *args, **kwargs):
        return 4.0


@pytest.fixture(autouse=True)
def reset_runtime_ports(monkeypatch):
    monkeypatch.setattr(ollama, "_SETTINGS", None)
    monkeypatch.setattr(ollama, "_HARDWARE_PROVIDER", ollama._module_hardware)


def test_provider_service_has_module_owned_environment_defaults(monkeypatch):
    monkeypatch.setenv("LLM_RUNTIME_OLLAMA_BASE_URL", "http://localhost:11434")
    ollama.configure_runtime()

    assert ollama._base_url() == "http://127.0.0.1:11434"
    assert ollama._HARDWARE_PROVIDER is ollama._module_hardware


def test_provider_service_uses_plain_settings_data_and_module_hardware(monkeypatch):
    ollama.configure_runtime(settings={
        "ollama_base_url": "http://localhost:11434",
        "ollama_timeout_seconds": 30,
    })
    monkeypatch.setattr(ollama, "_HARDWARE_PROVIDER", FakeHardware())

    assert ollama._base_url() == "http://127.0.0.1:11434"
    assert ollama.detect_hardware()["cpu_count"] == 4
    assert ollama.runtime_limits({}, {}) == {"num_ctx": 2048, "cpu_threads": 2}
    assert ollama.dynamic_ram_budget_gb() == 4.0


def test_provider_service_rejects_non_data_configuration():
    with pytest.raises(TypeError, match="settings must be a dictionary"):
        ollama.configure_runtime(settings=object())

def test_chat_records_usage_through_module_owned_metrics(monkeypatch):
    recorded = []
    calls = []
    settings = {
        "chat_ollama_model": "llama:8b",
        "chat_ollama_num_ctx": 65536,
        "chat_ollama_num_thread": 0,
        "cpu_resource_limit_percent": 90,
        "ram_budget_max_gb": 25,
        "ram_safety_reserve_gb": 4,
        "gpu_enabled": False,
    }
    ollama.configure_runtime(settings=settings)
    monkeypatch.setattr(ollama, "_HARDWARE_PROVIDER", FakeHardware())
    monkeypatch.setattr(ollama, "detect_hardware", lambda: {
        "logical_cpu_count": 8,
        "total_ram_gb": 32,
        "available_ram_gb": 24,
        "gpu_devices": [],
        "gpu_available": False,
    })
    monkeypatch.setattr(
        ollama,
        "runtime_limits",
        lambda *_args, **_kwargs: {"num_ctx": 8192, "cpu_threads": 2},
    )
    monkeypatch.setattr(ollama, "model_keep_alive", lambda *_args: "5m")
    monkeypatch.setattr(ollama, "_recommended_context_tokens", lambda *_args: 8192)
    monkeypatch.setattr(
        ollama,
        "list_models",
        lambda: [{"name": "llama:8b", "size": 5_000_000_000}],
    )
    from llm_runtime.application import cost_estimation, usage_metrics
    monkeypatch.setattr(usage_metrics, "token_counts", lambda _response: (12, 3))
    monkeypatch.setattr(
        cost_estimation,
        "estimate_model_usage",
        lambda _settings, _model, _prompt_tokens, _completion_tokens: {
            "estimated_cost_microusd": 17
        },
    )
    monkeypatch.setattr(
        usage_metrics,
        "record_ollama_response",
        lambda **kwargs: recorded.append(kwargs),
    )

    def fake_request(path, payload=None, timeout=None):
        calls.append((path, payload))
        if path == "/api/show":
            return {
                "details": {"family": "llama"},
                "model_info": {
                    "llama.context_length": 8192,
                    "llama.block_count": 32,
                    "llama.attention.head_count_kv": 8,
                    "llama.attention.key_length": 128,
                    "llama.attention.value_length": 128,
                },
            }
        if path == "/api/chat":
            return {"message": {"content": "ok"}, "prompt_eval_count": 12, "eval_count": 3}
        raise AssertionError(path)

    monkeypatch.setattr(ollama, "_request", fake_request)

    assert ollama.chat("hello") == "ok"
    assert recorded and recorded[0]["purpose"] == "chat"
    assert recorded[0]["model"] == "llama:8b"
    assert recorded[0]["estimated_cost_microusd"] == 17
    assert any(path == "/api/chat" for path, _payload in calls)


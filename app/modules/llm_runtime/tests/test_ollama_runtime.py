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
    monkeypatch.setattr(ollama, "_SETTINGS_PROVIDER", None)
    monkeypatch.setattr(ollama, "_HARDWARE_PROVIDER", None)
    monkeypatch.setattr(ollama, "_USAGE_RECORDER", None)


def test_provider_service_fails_closed_without_host_settings():
    with pytest.raises(ollama.OllamaError, match="settings provider is not configured"):
        ollama._base_url()


def test_provider_service_uses_only_injected_settings_and_hardware_ports():
    ollama.configure_runtime(
        settings_provider=lambda: {
            "ollama_base_url": "http://localhost:11434",
            "ollama_timeout_seconds": 30,
        },
        hardware_provider=FakeHardware(),
    )

    assert ollama._base_url() == "http://127.0.0.1:11434"
    assert ollama.detect_hardware()["cpu_count"] == 4
    assert ollama.runtime_limits({}, {}) == {"num_ctx": 2048, "cpu_threads": 2}
    assert ollama.dynamic_ram_budget_gb() == 4.0


def test_provider_service_rejects_incomplete_hardware_adapter():
    with pytest.raises(TypeError, match="hardware_provider is incomplete"):
        ollama.configure_runtime(
            settings_provider=lambda: {},
            hardware_provider=object(),
        )

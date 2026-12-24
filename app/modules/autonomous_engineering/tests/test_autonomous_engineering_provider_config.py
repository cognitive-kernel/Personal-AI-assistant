from __future__ import annotations

import pytest

from engineering_module.scripts.autonomous_engineering_provider_config import resolve_provider_environment


def test_defaults_to_loopback_ollama_without_auth():
    assert resolve_provider_environment({}) == {
        "provider": "ollama-local",
        "base_url": "http://127.0.0.1:11434/v1/",
        "wire_api": "responses",
        "requires_auth": False,
        "api_key_env": None,
    }


def test_remote_openai_compatible_provider_is_configurable_without_secret_value():
    config = resolve_provider_environment({
        "AUTONOMOUS_ENGINEERING_PROVIDER": "openai-compatible",
        "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": "https://api.example.test/v1",
        "AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API": "chat",
        "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV": "ENGINEERING_LLM_KEY",
    })
    assert config["provider"] == "openai-compatible"
    assert config["base_url"] == "https://api.example.test/v1/"
    assert config["wire_api"] == "chat"
    assert config["requires_auth"] is True
    assert config["api_key_env"] == "ENGINEERING_LLM_KEY"


def test_credential_isolating_local_proxy_does_not_require_api_key_in_codex_environment():
    config = resolve_provider_environment({
        "AUTONOMOUS_ENGINEERING_PROVIDER": "cloud-proxy",
        "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": "http://127.0.0.1:43210/v1",
        "AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY": "true",
    })
    assert config["provider"] == "cloud-proxy"
    assert config["base_url"] == "http://127.0.0.1:43210/v1/"
    assert config["requires_auth"] is False
    assert config["api_key_env"] is None


@pytest.mark.parametrize("base_url", [
    "https://api.example.test/v1",
    "http://192.0.2.10:43210/v1",
    "http://user:pass@127.0.0.1:43210/v1",
])
def test_local_proxy_requires_plain_loopback_without_credentials(base_url):
    with pytest.raises(ValueError):
        resolve_provider_environment({
            "AUTONOMOUS_ENGINEERING_PROVIDER": "cloud-proxy",
            "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": base_url,
            "AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY": "true",
        })


@pytest.mark.parametrize("base_url", [
    "http://api.example.test/v1",
    "https://user:password@api.example.test/v1",
    "https://api.example.test/v1?token=secret",
    "https://api.example.test/v1#fragment",
])
def test_remote_provider_rejects_insecure_or_credential_bearing_urls(base_url):
    with pytest.raises(ValueError):
        resolve_provider_environment({
            "AUTONOMOUS_ENGINEERING_PROVIDER": "remote",
            "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": base_url,
        })


def test_ollama_is_loopback_only():
    with pytest.raises(ValueError, match="loopback"):
        resolve_provider_environment({
            "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": "http://192.0.2.10:11434/v1",
        })


def test_provider_identifier_and_wire_protocol_are_validated():
    with pytest.raises(ValueError, match="identifier"):
        resolve_provider_environment({"AUTONOMOUS_ENGINEERING_PROVIDER": "../provider"})
    with pytest.raises(ValueError, match="WIRE_API"):
        resolve_provider_environment({"AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API": "arbitrary"})

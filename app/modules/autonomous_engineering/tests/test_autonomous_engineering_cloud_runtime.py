from __future__ import annotations

import pytest

from engineering_module.scripts.autonomous_engineering_cloud_runtime import (
    build_codex_environment,
    create_proxy_server,
    upstream_request_url,
)


def test_codex_child_environment_never_receives_provider_or_github_credentials():
    child, key = build_codex_environment({
        "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY": "provider-secret",
        "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV": "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY",
        "AUTONOMOUS_ENGINEERING_PROVIDER": "openai-compatible",
        "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": "https://api.example.test/v1",
        "GH_TOKEN": "github-secret",
        "GITHUB_TOKEN": "github-token-secret",
        "OPENAI_API_KEY": "another-secret",
        "ACTIONS_RUNTIME_TOKEN": "runtime-secret",
        "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH": "32768",
    }, "http://127.0.0.1:43123")
    assert key == "provider-secret"
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY" not in child
    assert "OPENAI_API_KEY" not in child
    assert "GH_TOKEN" not in child
    assert "GITHUB_TOKEN" not in child
    assert "ACTIONS_RUNTIME_TOKEN" not in child
    assert child["AUTONOMOUS_ENGINEERING_PROVIDER"] == "cloud-proxy"
    assert child["AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL"] == "http://127.0.0.1:43123/v1"
    assert child["AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY"] == "true"


def test_proxy_maps_standard_openai_paths_to_configured_upstream_prefix():
    assert upstream_request_url(
        "https://api.openai.com/v1/",
        "/v1/responses?stream=true",
    ) == "https://api.openai.com/v1/responses?stream=true"
    assert upstream_request_url(
        "https://openrouter.ai/api/v1",
        "/v1/chat/completions",
    ) == "https://openrouter.ai/api/v1/chat/completions"


@pytest.mark.parametrize("path", ["/v1/files", "/v1/keys", "https://evil.example/v1/responses", "/"])
def test_proxy_rejects_non_inference_api_paths(path):
    with pytest.raises(ValueError):
        upstream_request_url("https://api.openai.com/v1", path)


def test_proxy_binds_only_to_loopback():
    server = create_proxy_server("https://api.openai.com/v1", "test-key")
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()

from __future__ import annotations

import pytest

from engineering_module.scripts.autonomous_engineering_cloud_runtime import (
    build_codex_environment,
    build_local_codex_environment,
    build_isolated_agent_command,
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
        "ACTIONS_ID_TOKEN_REQUEST_URL": "https://token-endpoint.example",
        "CUSTOM_SERVICE_SECRET": "custom-secret",
        "CUSTOM_SERVICE_TOKEN": "custom-token",
        "RUNNER_TEMP": "/runner/temp",
        "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH": "32768",
    }, "http://127.0.0.1:43123")
    assert key == "provider-secret"
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY" not in child
    assert "OPENAI_API_KEY" not in child
    assert "GH_TOKEN" not in child
    assert "GITHUB_TOKEN" not in child
    assert "ACTIONS_RUNTIME_TOKEN" not in child
    assert "ACTIONS_ID_TOKEN_REQUEST_URL" not in child
    assert "CUSTOM_SERVICE_SECRET" not in child
    assert "CUSTOM_SERVICE_TOKEN" not in child
    assert "RUNNER_TEMP" not in child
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


def test_loopback_proxy_injects_provider_secret_and_streams_response(monkeypatch):
    import http.client
    import threading

    from engineering_module.scripts import autonomous_engineering_cloud_runtime as runtime

    captured = {}

    class FakeResponse:
        status = 200
        headers = {"Content-Type": "text/event-stream", "Cache-Control": "no-cache"}

        def __init__(self):
            self._chunks = [b"data: {", b'"ok":true}\n\n', b""]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _size=-1):
            return self._chunks.pop(0)

    class FakeOpener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["authorization"] = request.get_header("Authorization")
            captured["headers"] = dict(request.header_items())
            captured["body"] = request.data
            captured["timeout"] = timeout
            return FakeResponse()

    monkeypatch.setattr(runtime.urllib.request, "build_opener", lambda *_args: FakeOpener())
    server = runtime.create_proxy_server("https://provider.example.test/v1", "provider-secret")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        connection = http.client.HTTPConnection(*server.server_address, timeout=5)
        connection.request(
            "POST",
            "/v1/responses",
            body=b'{"stream":true}',
            headers={
                "Content-Type": "application/json",
                "X-Api-Key": "caller-key-must-not-forward",
                "X-Auth-Token": "caller-token-must-not-forward",
            },
        )
        response = connection.getresponse()
        body = response.read()
        assert response.status == 200
        connection.request("DELETE", "/v1/responses")
        rejected = connection.getresponse()
        assert rejected.status == 405
        rejected.read()
        connection.close()
        assert body == b'data: {"ok":true}\n\n'
        assert captured["url"] == "https://provider.example.test/v1/responses"
        assert captured["authorization"] == "Bearer provider-secret"
        assert captured["body"] == b'{"stream":true}'
        assert "X-api-key" not in captured["headers"]
        assert "X-auth-token" not in captured["headers"]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)



def test_local_codex_environment_uses_runner_ollama_without_any_credentials():
    child = build_local_codex_environment({
        "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY": "must-not-leak",
        "AUTONOMOUS_ENGINEERING_PROVIDER_API_KEY_ENV": "OPENAI_API_KEY",
        "AUTONOMOUS_ENGINEERING_PROVIDER": "openai-compatible",
        "AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL": "https://provider.example.test/v1",
        "GITHUB_TOKEN": "github-secret",
        "GH_TOKEN": "github-secret",
        "ACTIONS_RUNTIME_TOKEN": "runtime-secret",
        "OPENAI_API_KEY": "other-secret",
        "OLLAMA_HOST": "127.0.0.1:11434",
        "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH": "32768",
    }, "http://127.0.0.1:11434/v1/", "chat")

    assert child["AUTONOMOUS_ENGINEERING_PROVIDER"] == "ollama-local"
    assert child["AUTONOMOUS_ENGINEERING_PROVIDER_BASE_URL"] == "http://127.0.0.1:11434/v1/"
    assert child["AUTONOMOUS_ENGINEERING_PROVIDER_WIRE_API"] == "chat"
    assert child["OLLAMA_HOST"] == "127.0.0.1:11434"
    assert child["AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH"] == "32768"
    assert not any("TOKEN" in key or "API_KEY" in key for key in child)
    assert "AUTONOMOUS_ENGINEERING_PROVIDER_LOCAL_PROXY" not in child


def test_local_ollama_model_verification_rejects_non_loopback_endpoint():
    from engineering_module.scripts.autonomous_engineering_cloud_runtime import verify_local_ollama_model

    with pytest.raises(SystemExit, match="loopback"):
        verify_local_ollama_model("https://provider.example.test/v1", "qwen2.5-coder:7b")



def test_isolated_agent_command_uses_sudo_and_an_explicit_clean_environment(monkeypatch):
    from engineering_module.scripts import autonomous_engineering_cloud_runtime as runtime

    monkeypatch.setattr(
        runtime.shutil,
        "which",
        lambda name: { "sudo": "/usr/bin/sudo", "env": "/usr/bin/env" }.get(name),
    )
    command = runtime.build_isolated_agent_command(
        "autonomous-agent",
        ["/usr/bin/python3", "agent.py", "--task", "repair"],
        {
            "HOME": "/tmp/agent-home",
            "PATH": "/usr/bin:/bin",
            "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH": "32768",
        },
    )

    assert command[:6] == [
        "/usr/bin/sudo", "--user", "autonomous-agent", "--",
        "/usr/bin/env", "-i",
    ]
    assert "HOME=/tmp/agent-home" in command
    assert "PATH=/usr/bin:/bin" in command
    assert "AUTONOMOUS_ENGINEERING_CONTEXT_LENGTH=32768" in command
    assert command[-5:] == [
        "/usr/bin/python3", "agent.py", "--task", "repair",
    ][-5:]


def test_isolated_agent_command_rejects_missing_sudo(monkeypatch):
    from engineering_module.scripts import autonomous_engineering_cloud_runtime as runtime

    monkeypatch.setattr(runtime.shutil, "which", lambda _name: None)
    with pytest.raises(SystemExit, match="sudo and env"):
        runtime.build_isolated_agent_command("autonomous-agent", ["python"], {})

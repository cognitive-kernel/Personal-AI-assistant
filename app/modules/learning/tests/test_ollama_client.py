from __future__ import annotations

import json

import pytest

from learning_module.infrastructure import ollama_client


def test_ollama_chat_builds_non_streaming_request_and_returns_content(monkeypatch):
    captured = {}

    def fake_open(request, timeout):
        captured["url"] = request.full_url
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return {"message": {"content": "generated lesson"}}

    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setattr(ollama_client, "_open", fake_open)

    result = ollama_client.chat(
        "Explain the topic",
        system_prompt="Be accurate",
        purpose="learning",
        num_predict=256,
        num_ctx_override=8192,
    )

    assert result == "generated lesson"
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["body"]["stream"] is False
    assert captured["body"]["messages"] == [
        {"role": "system", "content": "Be accurate"},
        {"role": "user", "content": "Explain the topic"},
    ]
    assert captured["body"]["options"] == {"num_predict": 256, "num_ctx": 8192}


def test_openai_compatible_chat_uses_versioned_endpoint_and_configured_api_key(monkeypatch):
    captured = {}

    def fake_open(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return {"choices": [{"message": {"content": "compatible response"}}], "usage": {"total_tokens": 12}}

    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("LEARNING_LLM_BASE_URL", "https://api.example.test/v1")
    monkeypatch.setenv("LEARNING_LLM_API_KEY_ENV", "LEARNING_TEST_API_KEY")
    monkeypatch.setenv("LEARNING_TEST_API_KEY", "secret-token")
    monkeypatch.setattr(ollama_client, "_open", fake_open)

    result = ollama_client.chat("Explain the topic", purpose="learning", num_predict=128)

    assert result == "compatible response"
    assert captured["url"] == "https://api.example.test/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer secret-token"
    assert captured["body"]["max_tokens"] == 128


def test_http_ollama_endpoint_rejects_non_loopback_hosts(monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://192.0.2.10:11434")
    assert ollama_client._ollama_origin() is None


def test_list_models_degrades_to_empty_when_ollama_is_unavailable(monkeypatch):
    def unavailable(*args, **kwargs):
        raise ollama_client.OllamaError("offline", retryable=True)

    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "ollama")
    monkeypatch.setattr(ollama_client, "_ollama_request", unavailable)
    assert ollama_client.list_models() == []


def test_openai_compatible_provider_rejects_remote_plain_http(monkeypatch):
    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("LEARNING_LLM_BASE_URL", "http://api.example.test/v1")
    with pytest.raises(ollama_client.OllamaError):
        ollama_client.chat("Explain the topic", purpose="learning")



def test_openai_compatible_request_maps_json_mode_and_usage(monkeypatch):
    from learning_module.infrastructure import ollama_client

    captured = {}

    def fake_open(request, timeout):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return {
            "choices": [{"message": {"content": '{"lesson":"ok"}'}}],
            "usage": {"prompt_tokens": 25, "completion_tokens": 17},
        }

    monkeypatch.setenv("LEARNING_LLM_PROVIDER", "openai_compatible")
    monkeypatch.setenv("LEARNING_LLM_BASE_URL", "https://api.example.test/v1")
    monkeypatch.setattr(ollama_client, "_open", fake_open)

    response = ollama_client.request(
        "/api/chat",
        {
            "model": "test-model",
            "messages": [{"role": "user", "content": "test"}],
            "format": "json",
        },
        purpose="learning",
    )

    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert response["prompt_eval_count"] == 25
    assert response["eval_count"] == 17

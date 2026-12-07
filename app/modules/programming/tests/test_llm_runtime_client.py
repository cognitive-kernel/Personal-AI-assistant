from __future__ import annotations

import json
import urllib.error

import pytest

from programming.adapters.llm_runtime import LLMRuntimeClient, ProgrammingLLMRuntimeError


class _Response:
    status = 200

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self, _limit):
        return json.dumps(self.value).encode("utf-8")


class _Opener:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.request = None
        self.timeout = None

    def open(self, request, timeout):
        self.request = request
        self.timeout = timeout
        if self.error is not None:
            raise self.error
        return self.response


def test_llm_runtime_client_uses_versioned_programming_http_contract(monkeypatch):
    opener = _Opener(_Response({"response": "suggested code"}))
    monkeypatch.setattr(
        "programming.adapters.llm_runtime.urllib.request.build_opener",
        lambda *_args: opener,
    )
    client = LLMRuntimeClient(
        base_url="http://127.0.0.1:8014",
        timeout_seconds=3,
        token="test-token",
    )
    assert client.chat("bounded prompt", system_prompt="do not execute") == "suggested code"
    assert opener.request.full_url == "http://127.0.0.1:8014/api/llm/v1/chat"
    assert opener.request.get_header("X-contract-version") == "1"
    assert opener.request.get_header("Authorization") == "Bearer test-token"
    payload = json.loads(opener.request.data.decode("utf-8"))
    assert payload == {
        "message": "bounded prompt",
        "purpose": "programming",
        "system_prompt": "do not execute",
    }
    assert opener.timeout == 3


def test_llm_runtime_unavailable_is_a_bounded_retryable_error(monkeypatch):
    opener = _Opener(error=urllib.error.URLError("offline"))
    monkeypatch.setattr(
        "programming.adapters.llm_runtime.urllib.request.build_opener",
        lambda *_args: opener,
    )
    client = LLMRuntimeClient(base_url="http://127.0.0.1:8014", timeout_seconds=1)
    with pytest.raises(ProgrammingLLMRuntimeError) as error:
        client.chat("bounded prompt", system_prompt="do not execute")
    assert error.value.retryable is True
    assert "unavailable" in str(error.value).lower()


def test_llm_runtime_rejects_malformed_response_without_retry(monkeypatch):
    opener = _Opener(_Response({"unexpected": "shape"}))
    monkeypatch.setattr(
        "programming.adapters.llm_runtime.urllib.request.build_opener",
        lambda *_args: opener,
    )
    client = LLMRuntimeClient(base_url="http://127.0.0.1:8014", timeout_seconds=1)
    with pytest.raises(ProgrammingLLMRuntimeError) as error:
        client.chat("bounded prompt", system_prompt="do not execute")
    assert error.value.retryable is False

import json
import threading
from unittest.mock import patch

import pytest

from llm_runtime.transport import ProviderTransportError, request_json


class _Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return self.body[:limit]


def test_request_json_uses_injected_transport_and_returns_object():
    body = json.dumps({"models": []}).encode()
    with patch("llm_runtime.transport.urllib.request.build_opener") as build:
        build.return_value.open.return_value = _Response(body)
        result = request_json("http://127.0.0.1:11434", "/api/tags", timeout=2)
    assert result == {"models": []}
    build.assert_called_once()


def test_request_json_rejects_non_object_response():
    body = json.dumps(["not", "an", "object"]).encode()
    with patch("llm_runtime.transport.urllib.request.build_opener") as build:
        build.return_value.open.return_value = _Response(body)
        with pytest.raises(ProviderTransportError, match="response shape"):
            request_json("http://127.0.0.1:11434", "/api/tags")


def test_request_json_enforces_response_limit():
    with patch("llm_runtime.transport.urllib.request.build_opener") as build:
        build.return_value.open.return_value = _Response(b'{"long":"value"}')
        with pytest.raises(ProviderTransportError, match="size limit"):
            request_json("http://127.0.0.1:11434", "/api/tags", max_response_bytes=4)


def test_inference_transport_requires_lock():
    with pytest.raises(ProviderTransportError, match="explicit lock"):
        request_json("http://127.0.0.1:11434", "/api/chat", {}, inference_paths={"/api/chat"})


def test_inference_transport_calls_guard_inside_lock():
    lock = threading.Lock()
    called = []
    body = b'{"ok":true}'
    with patch("llm_runtime.transport.urllib.request.build_opener") as build:
        build.return_value.open.return_value = _Response(body)
        result = request_json(
            "http://127.0.0.1:11434", "/api/chat", {}, inference_paths={"/api/chat"},
            inference_lock=lock, before_inference=lambda: called.append(lock.locked()),
        )
    assert result == {"ok": True}
    assert called == [True]
    assert not lock.locked()


@pytest.mark.parametrize(("base", "path"), [("", "/api/tags"), ("file:///tmp", "/api/tags"), ("http://localhost", "//evil")])
def test_request_json_rejects_invalid_endpoint_parts(base, path):
    with pytest.raises(ProviderTransportError):
        request_json(base, path)

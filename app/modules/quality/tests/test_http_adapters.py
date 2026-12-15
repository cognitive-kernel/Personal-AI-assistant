import json
from unittest.mock import patch

import pytest

from answer_quality.adapters.http_json import (
    HttpAnswerGenerator, HttpAuditLookup, HttpModelInventory, IntegrationError, JsonHttpClient, _RejectRedirects,
)


class _Response:
    def __init__(self, value):
        self.data = json.dumps(value).encode("utf-8")
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, _limit=-1): return self.data


class _Opener:
    def __init__(self, response):
        self.response = response
        self.request = None
    def open(self, request, timeout):
        self.request = request
        return self.response


def test_answer_adapter_uses_versioned_contract_and_validates_response():
    opener = _Opener(_Response({"answer": "ok"}))
    with patch("answer_quality.adapters.http_json.build_opener", return_value=opener) as call:
        assert HttpAnswerGenerator("http://127.0.0.1:1/answer")("prompt") == "ok"
    assert isinstance(call.call_args.args[0], _RejectRedirects)
    assert json.loads(opener.request.data) == {"contract": "quality.answer.v1", "prompt": "prompt"}


def test_audit_adapter_accepts_null_and_object():
    with patch("answer_quality.adapters.http_json.build_opener", return_value=_Opener(_Response(None))):
        assert HttpAuditLookup("http://127.0.0.1:1/audit")("question") is None
    with patch("answer_quality.adapters.http_json.build_opener", return_value=_Opener(_Response({"source_count": 0}))):
        assert HttpAuditLookup("http://127.0.0.1:1/audit")("question") == {"source_count": 0}


def test_inventory_adapter_accepts_wrapped_or_bare_list_and_sends_contract_header():
    opener = _Opener(_Response({"models": [{"name": "m"}]}))
    with patch("answer_quality.adapters.http_json.build_opener", return_value=opener):
        assert HttpModelInventory("http://127.0.0.1:1/models")() == [{"name": "m"}]
    assert opener.request.get_header("X-quality-contract") == "quality.models.v1"


@pytest.mark.parametrize("endpoint", [
    "file:///tmp/x",
    "http://example.com/answer",
    "http://user:secret@127.0.0.1/answer",
    "http://127.0.0.1/answer?token=secret",
    "http://127.0.0.1/answer#fragment",
    "http://127.0.0.1:99999/answer",
])
def test_unsafe_or_invalid_endpoint_is_rejected(endpoint):
    with pytest.raises(ValueError):
        JsonHttpClient(endpoint)


def test_https_remote_endpoint_is_allowed():
    assert JsonHttpClient("https://quality.example.com/v1/answer").endpoint.startswith("https://")


def test_unbounded_timeout_and_unsupported_method_are_rejected():
    with pytest.raises(ValueError):
        JsonHttpClient("http://127.0.0.1/x", timeout=500)
    with pytest.raises(ValueError):
        JsonHttpClient("http://127.0.0.1/x").request(method="DELETE")


def test_redirects_are_never_followed():
    handler = _RejectRedirects()
    assert handler.redirect_request(None, None, 302, "Found", {}, "https://evil.example/") is None


def test_invalid_contract_response_does_not_leak_body():
    with patch("answer_quality.adapters.http_json.build_opener", return_value=_Opener(_Response({"answer": ""}))):
        with pytest.raises(IntegrationError, match="non-empty string"):
            HttpAnswerGenerator("http://127.0.0.1:1/answer")("prompt")


def test_response_body_limit_is_enforced():
    class _OversizedResponse(_Response):
        def read(self, _limit=-1):
            return b" " * 2_000_001

    with patch("answer_quality.adapters.http_json.build_opener", return_value=_Opener(_OversizedResponse(None))):
        with pytest.raises(IntegrationError, match="exceeded 2 MB"):
            JsonHttpClient("http://127.0.0.1:1/models").request(method="GET")

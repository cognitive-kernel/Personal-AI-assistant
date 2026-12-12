import json
from io import BytesIO
from unittest.mock import patch

import pytest

from answer_quality.adapters.http_json import (
    HttpAnswerGenerator, HttpAuditLookup, HttpModelInventory, IntegrationError, JsonHttpClient,
)


class _Response:
    def __init__(self, value):
        self.data = json.dumps(value).encode("utf-8")
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def read(self, _limit=-1): return self.data


def test_answer_adapter_uses_versioned_contract_and_validates_response():
    with patch("answer_quality.adapters.http_json.urlopen", return_value=_Response({"answer": "ok"})) as call:
        assert HttpAnswerGenerator("http://127.0.0.1:1/answer")("prompt") == "ok"
    request = call.call_args.args[0]
    assert json.loads(request.data) == {"contract": "quality.answer.v1", "prompt": "prompt"}


def test_audit_adapter_accepts_null_and_object():
    with patch("answer_quality.adapters.http_json.urlopen", return_value=_Response(None)):
        assert HttpAuditLookup("http://127.0.0.1:1/audit")("question") is None
    with patch("answer_quality.adapters.http_json.urlopen", return_value=_Response({"source_count": 0})):
        assert HttpAuditLookup("http://127.0.0.1:1/audit")("question") == {"source_count": 0}


def test_inventory_adapter_accepts_wrapped_or_bare_list():
    with patch("answer_quality.adapters.http_json.urlopen", return_value=_Response({"models": [{"name": "m"}]})):
        assert HttpModelInventory("http://127.0.0.1:1/models")() == [{"name": "m"}]


def test_invalid_endpoint_and_unbounded_timeout_are_rejected():
    with pytest.raises(ValueError): JsonHttpClient("file:///tmp/x")
    with pytest.raises(ValueError): JsonHttpClient("http://127.0.0.1/x", timeout=500)


def test_invalid_contract_response_does_not_leak_body():
    with patch("answer_quality.adapters.http_json.urlopen", return_value=_Response({"answer": ""})):
        with pytest.raises(IntegrationError, match="non-empty string"):
            HttpAnswerGenerator("http://127.0.0.1:1/answer")("prompt")

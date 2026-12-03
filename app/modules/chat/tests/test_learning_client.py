from __future__ import annotations

import json

from chat.adapters import learning
from chat.domain.hooks import CandidateStagingEvent


def _event():
    return CandidateStagingEvent(
        version=1, conversation_id=1, message_id=2, user_message_id=1,
        task_id=None, user_query="Explain module isolation",
        answer="Each module owns its implementation.", created_at="2026-12-03T10:00:00Z",
    )


def test_learning_client_disabled_is_safe_noop(monkeypatch):
    learning.configure_learning_client(base_url=None)
    monkeypatch.delenv("CHAT_LEARNING_API_BASE_URL", raising=False)
    assert learning.stage_candidate(_event()) is False


def test_learning_client_sends_versioned_http_contract(monkeypatch):
    captured = {}

    class Response:
        status = 201
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return b'{"contract_version":1,"stored":true,"candidate_id":9}'

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = request.headers
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(learning.urllib.request, "urlopen", fake_urlopen)
    learning.configure_learning_client(
        base_url="http://127.0.0.1:8000", timeout_seconds=1.5, token="test-token"
    )
    assert learning.stage_candidate(_event()) is True
    assert captured["url"].endswith("/api/learning/v1/chat-candidates")
    assert captured["payload"]["version"] == 1
    assert captured["payload"]["answer"] == "Each module owns its implementation."
    assert captured["headers"]["X-contract-version"] == "1"
    assert captured["headers"]["Authorization"] == "Bearer test-token"
    assert captured["timeout"] == 1.5


def test_learning_client_unavailable_falls_back_without_exception(monkeypatch):
    def fail(*_args, **_kwargs):
        raise OSError("offline")
    monkeypatch.setattr(learning.urllib.request, "urlopen", fail)
    learning.configure_learning_client(base_url="http://127.0.0.1:8000")
    assert learning.stage_candidate(_event()) is False



def test_learning_client_does_not_transmit_credential_bearing_exchange(monkeypatch):
    def should_not_send(*_args, **_kwargs):
        raise AssertionError("credential-bearing content must be filtered before HTTP")
    monkeypatch.setattr(learning.urllib.request, "urlopen", should_not_send)
    learning.configure_learning_client(base_url="http://127.0.0.1:8000")
    event = CandidateStagingEvent(
        version=1, conversation_id=1, message_id=3, user_message_id=2,
        task_id=None, user_query="Store API key: abcdefghijklmnop",
        answer="This is a credential-bearing exchange.", created_at="2026-12-03T10:00:00Z",
    )
    assert learning.stage_candidate(event) is False

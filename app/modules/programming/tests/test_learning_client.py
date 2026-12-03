from __future__ import annotations

import hashlib
import json

from programming.adapters import learning


def test_learning_client_returns_empty_when_disabled(monkeypatch):
    learning.configure_learning_client(base_url=None)
    monkeypatch.delenv("PROGRAMMING_LEARNING_API_BASE_URL", raising=False)
    assert learning.retrieve_candidate_context("SQL Server") == []


def test_learning_client_accepts_only_unverified_integrity_checked_context(monkeypatch):
    content = "SQL Server transaction isolation is unverified."
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    captured = {}

    class Response:
        status = 200
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit):
            return json.dumps({
                "contract_version": 1, "trust": "unverified",
                "items": [
                    {"candidate_id": 3, "topic_hint": "SQL Server", "content": content,
                     "content_sha256": digest, "status": "unverified"},
                    {"candidate_id": 4, "topic_hint": "bad", "content": "tampered",
                     "content_sha256": "0" * 64, "status": "unverified"},
                    {"candidate_id": 5, "topic_hint": "trusted", "content": content,
                     "content_sha256": digest, "status": "promoted"},
                ],
            }).encode()

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        return Response()

    monkeypatch.setattr(learning.urllib.request, "urlopen", fake_urlopen)
    learning.configure_learning_client(base_url="http://127.0.0.1:8000", timeout_seconds=1.25)
    result = learning.retrieve_candidate_context("SQL Server", max_candidates=3, max_chars=2000)
    assert len(result) == 1
    assert result[0]["content"] == content
    assert result[0]["status"] == "unverified"
    assert captured["url"].endswith("/api/learning/v1/chat-candidate-context")
    assert captured["payload"]["version"] == 1


def test_learning_client_unavailable_returns_empty(monkeypatch):
    def fail(*_args, **_kwargs):
        raise OSError("Learning unavailable")
    monkeypatch.setattr(learning.urllib.request, "urlopen", fail)
    learning.configure_learning_client(base_url="http://127.0.0.1:8000")
    assert learning.retrieve_candidate_context("SQL Server") == []



def test_learning_client_does_not_send_secret_bearing_topic(monkeypatch):
    def should_not_send(*_args, **_kwargs):
        raise AssertionError("secret-bearing topics must not cross the HTTP boundary")
    monkeypatch.setattr(learning.urllib.request, "urlopen", should_not_send)
    learning.configure_learning_client(base_url="http://127.0.0.1:8000")
    assert learning.retrieve_candidate_context("API_KEY=sk_test_1234567890") == []

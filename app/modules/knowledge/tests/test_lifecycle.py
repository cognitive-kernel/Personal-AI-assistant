import json

import pytest

from knowledge.application import lifecycle
from knowledge.infrastructure import maintenance_client


def test_maintenance_client_posts_versioned_bounded_contract(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("KNOWLEDGE_API_TOKEN", "test-token")
    captured = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return b'{"contract_version":1,"source_checks":2,"deadline_reviews":3,"source_revalidation_enabled":true}'

    class Opener:
        def open(self, request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["authorization"] = request.get_header("Authorization")
            captured["timeout"] = timeout
            return Response()

    monkeypatch.setattr(maintenance_client, "build_opener", lambda *_args: Opener())
    assert maintenance_client.maintain_factual_knowledge(
        source_check_limit=2, extension_days=30, deadline_limit=50
    ) == 5
    assert captured == {
        "url": "http://127.0.0.1:8123/api/factual-knowledge/v1/maintenance",
        "payload": {
            "contract_version": 1,
            "source_check_limit": 2,
            "extension_days": 30,
            "deadline_limit": 50,
        },
        "authorization": "Bearer test-token",
        "timeout": 4.0,
    }


@pytest.mark.parametrize("endpoint", ["https://example.com", "http://127.0.0.1:8123/path"])
def test_maintenance_client_rejects_non_loopback_or_path_endpoint(monkeypatch, endpoint):
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", endpoint)
    monkeypatch.setattr(
        maintenance_client,
        "build_opener",
        lambda *_args: (_ for _ in ()).throw(AssertionError("network must not be used")),
    )
    assert maintenance_client.maintain_factual_knowledge() == 0


def test_maintenance_client_fails_closed_on_invalid_response(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_API_BASE_URL", "http://127.0.0.1:8123")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _limit):
            return b'{"contract_version":1,"source_checks":true,"deadline_reviews":2}'

    class Opener:
        def open(self, *_args, **_kwargs):
            return Response()

    monkeypatch.setattr(maintenance_client, "build_opener", lambda *_args: Opener())
    assert maintenance_client.maintain_factual_knowledge() == 0


def test_knowledge_maintenance_runs_one_bounded_pass(monkeypatch):
    calls = []
    monkeypatch.setattr(
        lifecycle,
        "_maintain_factual_knowledge",
        lambda **kwargs: calls.append(kwargs) or 4,
    )
    assert lifecycle.maintain_once() == 4
    assert calls == [{"source_check_limit": 2, "extension_days": 30, "deadline_limit": 100}]


def test_knowledge_maintenance_isolates_failure(monkeypatch):
    monkeypatch.setattr(
        lifecycle,
        "_maintain_factual_knowledge",
        lambda **_kwargs: (_ for _ in ()).throw(RuntimeError("unavailable")),
    )
    assert lifecycle.maintain_once() == 0


def test_knowledge_maintenance_scheduler_is_idempotent_and_stoppable():
    lifecycle.stop_maintenance(timeout=1)
    lifecycle.start_maintenance(interval_seconds=60)
    lifecycle.start_maintenance(interval_seconds=60)
    assert lifecycle.maintenance_running()
    assert lifecycle.stop_maintenance(timeout=1)
    assert not lifecycle.maintenance_running()


def test_knowledge_maintenance_rejects_invalid_interval():
    with pytest.raises(ValueError):
        lifecycle.start_maintenance(interval_seconds=0)

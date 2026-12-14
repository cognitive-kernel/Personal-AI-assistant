import json

import pytest

from learning_module.infrastructure import research_client


def test_research_client_discovery_uses_versioned_contract(monkeypatch):
    monkeypatch.setenv("RESEARCH_API_BASE_URL", "http://127.0.0.1:8127")
    calls = []

    class Response:
        def __init__(self, value): self.value = value
        def __enter__(self): return self
        def __exit__(self, *_args): return False
        def read(self, _limit): return json.dumps(self.value).encode("utf-8")

    class Opener:
        def open(self, request, timeout):
            calls.append((request.get_method(), request.full_url, timeout))
            return Response({"contract_version": 1, "sources": [{
                "url": "https://docs.example.org/a", "title": "A",
                "text": "source text", "publication_date": None, "last_updated": None,
            }]})

    monkeypatch.setattr(research_client, "build_opener", lambda *_args: Opener())
    sources = research_client.discover_sources("topic", limit=1)
    assert sources[0].text == "source text"
    assert calls[0][1].endswith("/api/research/v1/sources/discover")


def test_research_client_degrades_when_disabled(monkeypatch):
    monkeypatch.delenv("RESEARCH_API_BASE_URL", raising=False)
    assert research_client.discover_sources("topic") == []
    with pytest.raises(research_client.ResearchUnavailable):
        research_client.fetch_public_document("https://docs.example.org/a")

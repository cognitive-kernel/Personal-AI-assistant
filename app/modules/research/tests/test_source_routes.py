from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.research.api.source_routes import create_source_router


def _document(url="https://docs.example.org/source"):
    return SimpleNamespace(
        url=url,
        title="Reference",
        text="A verified source excerpt.",
        publication_date="2026-12-01",
        last_updated=None,
    )


def test_research_source_routes_expose_versioned_discovery_and_fetch_contract():
    captured = {}
    app = FastAPI()
    app.include_router(create_source_router(
        discover_sources=lambda query, *, limit: (
            captured.update(query=query, limit=limit) or [_document()]
        ),
        fetch_public_document=lambda url, title_hint, *, max_chars: (
            captured.update(fetch=(url, title_hint, max_chars)) or _document(url)
        ),
        require_client=lambda: None,
    ))
    client = TestClient(app)

    discovered = client.post(
        "/api/research/v1/sources/discover",
        json={"contract_version": 1, "query": "topic", "limit": 1},
    )
    fetched = client.post(
        "/api/research/v1/sources/fetch",
        json={
            "contract_version": 1,
            "url": "https://docs.example.org/source",
            "title_hint": "Reference",
            "max_chars": 1000,
        },
    )

    assert discovered.status_code == 200
    assert discovered.json()["contract_version"] == 1
    assert discovered.json()["sources"][0]["text"] == "A verified source excerpt."
    assert captured["query"] == "topic"
    assert captured["limit"] == 1
    assert fetched.status_code == 200
    assert fetched.json()["source"]["url"] == "https://docs.example.org/source"
    assert captured["fetch"] == ("https://docs.example.org/source", "Reference", 1000)


def test_research_source_routes_reject_unknown_contract_versions():
    app = FastAPI()
    app.include_router(create_source_router(
        discover_sources=lambda *_args, **_kwargs: [],
        fetch_public_document=lambda *_args, **_kwargs: _document(),
        require_client=lambda: None,
    ))
    response = TestClient(app).post(
        "/api/research/v1/sources/discover",
        json={"contract_version": 2, "query": "topic", "limit": 1},
    )
    assert response.status_code == 422

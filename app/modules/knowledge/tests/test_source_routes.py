import sqlite3

from fastapi import FastAPI
from fastapi.testclient import TestClient

from knowledge.api.source_routes import create_source_router


def test_knowledge_source_routes_use_injected_index_ports():
    captured = {}
    app = FastAPI()
    app.include_router(create_source_router(
        ingest_url=lambda url, *, title: {"url": url, "title": title},
        list_sources=lambda: [{"id": 1, "url": "https://example.com"}],
        search_sources=lambda query, *, limit: [{"query": query, "limit": limit}],
        require_client=lambda: None,
    ))
    client = TestClient(app)

    ingested = client.post(
        "/api/knowledge/sources",
        json={"url": "https://example.com/docs", "title": "Docs"},
    )
    listed = client.get("/api/knowledge/sources")
    searched = client.post(
        "/api/knowledge/sources/search", json={"query": "docs", "limit": 3}
    )
    searched_v1 = client.post(
        "/api/knowledge/v1/sources/search",
        json={"contract_version": 1, "query": "docs", "limit": 3},
    )

    assert ingested.status_code == 200
    assert listed.json()["sources"][0]["id"] == 1
    assert searched.json()["results"][0]["limit"] == 3
    assert searched_v1.json()["contract_version"] == 1
    assert searched_v1.json()["results"][0]["limit"] == 3


def test_knowledge_source_routes_map_validation_and_storage_errors():
    app = FastAPI()
    app.include_router(create_source_router(
        ingest_url=lambda *_args, **_kwargs: (_ for _ in ()).throw(ValueError("invalid URL")),
        list_sources=lambda: (_ for _ in ()).throw(sqlite3.OperationalError("locked")),
        search_sources=lambda *_args, **_kwargs: [],
        require_client=lambda: None,
    ))
    client = TestClient(app)
    assert client.post(
        "/api/knowledge/sources", json={"url": "not a URL"}
    ).status_code == 422
    assert client.get("/api/knowledge/sources").status_code == 503
    assert client.post("/api/knowledge/v1/sources/search", json={"contract_version": 2, "query": "docs"}).status_code == 422

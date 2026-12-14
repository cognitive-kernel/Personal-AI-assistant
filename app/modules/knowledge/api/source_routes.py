"""FastAPI routes for the private Knowledge source index with injected service ports."""
from __future__ import annotations

import sqlite3
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class SourceIngestRequest(BaseModel):
    contract_version: StrictInt = Field(default=1, ge=1, le=1)
    url: str = Field(min_length=1, max_length=2048)
    title: str | None = Field(default=None, max_length=300)
    model_config = ConfigDict(extra="forbid")


class SourceSearchRequest(BaseModel):
    contract_version: StrictInt = Field(default=1, ge=1, le=1)
    query: str = Field(min_length=1, max_length=500)
    limit: StrictInt = Field(default=5, ge=1, le=20)
    model_config = ConfigDict(extra="forbid")


def create_source_router(
    *,
    ingest_url: Callable[..., dict[str, Any]],
    list_sources: Callable[[], list[dict[str, Any]]],
    search_sources: Callable[..., list[dict[str, Any]]],
    require_client: Callable[..., Any],
) -> APIRouter:
    if not callable(require_client):
        raise ValueError("require_client must be callable.")
    if any(not callable(port) for port in (ingest_url, list_sources, search_sources)):
        raise ValueError("Knowledge source-index ports must be callable.")
    router = APIRouter(
        prefix="/api/knowledge",
        tags=["knowledge-source-index"],
        dependencies=[Depends(require_client)],
    )

    @router.post("/sources")
    def ingest_source(request: SourceIngestRequest) -> dict[str, Any]:
        try:
            return ingest_url(request.url, title=request.title)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, TimeoutError) as exc:
            raise HTTPException(
                status_code=502, detail="The approved source could not be fetched."
            ) from exc
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    @router.get("/sources")
    def read_sources() -> dict[str, Any]:
        try:
            return {"sources": list_sources()}
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    @router.post("/sources/search")
    def search_source_index(request: SourceSearchRequest) -> dict[str, Any]:
        try:
            return {
                "query": request.query,
                "results": search_sources(request.query, limit=request.limit),
            }
        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=422, detail="The source search request is invalid."
            ) from exc
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    @router.post("/v1/sources")
    def ingest_source_v1(request: SourceIngestRequest) -> dict[str, Any]:
        try:
            result = ingest_url(request.url, title=request.title)
            return {"contract_version": 1, **result}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, TimeoutError) as exc:
            raise HTTPException(
                status_code=502, detail="The approved source could not be fetched."
            ) from exc
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    @router.get("/v1/sources")
    def read_sources_v1() -> dict[str, Any]:
        try:
            return {"contract_version": 1, "sources": list_sources()}
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    @router.post("/v1/sources/search")
    def search_source_index_v1(request: SourceSearchRequest) -> dict[str, Any]:
        try:
            return {
                "contract_version": 1,
                "query": request.query,
                "results": search_sources(request.query, limit=request.limit),
            }
        except (ValueError, TypeError) as exc:
            raise HTTPException(
                status_code=422, detail="The source search request is invalid."
            ) from exc
        except sqlite3.Error as exc:
            raise HTTPException(
                status_code=503, detail="The local source index is unavailable."
            ) from exc

    return router

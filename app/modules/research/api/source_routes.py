"""Versioned HTTP contract for Research public-source discovery and retrieval."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt


class DiscoverSourcesRequest(BaseModel):
    contract_version: StrictInt = 1
    query: str = Field(min_length=1, max_length=1000)
    limit: StrictInt = Field(default=3, ge=1, le=5)

    model_config = ConfigDict(extra="forbid")


class FetchSourceRequest(BaseModel):
    contract_version: StrictInt = 1
    url: str = Field(min_length=8, max_length=2048)
    title_hint: str = Field(default="", max_length=200)
    max_chars: StrictInt = Field(default=4000, ge=500, le=100000)

    model_config = ConfigDict(extra="forbid")


def create_source_router(
    *,
    discover_sources: Callable[..., Any],
    fetch_public_document: Callable[..., Any],
    require_client: Callable[..., Any],
) -> APIRouter:
    if any(not callable(value) for value in (discover_sources, fetch_public_document, require_client)):
        raise ValueError("Research source API requires discovery, fetch and authentication ports.")

    router = APIRouter(
        prefix="/api/research/v1",
        tags=["research-sources"],
        dependencies=[Depends(require_client)],
    )

    @router.post("/sources/discover")
    def discover(request: DiscoverSourcesRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Research source contract version.")
        try:
            documents = discover_sources(request.query, limit=request.limit)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research source discovery is unavailable.") from exc
        if not isinstance(documents, (list, tuple)) or len(documents) > request.limit:
            raise HTTPException(status_code=502, detail="Research source discovery returned an invalid result.")
        sources: list[dict[str, Any]] = []
        for document in documents:
            values = {
                "url": getattr(document, "url", None),
                "title": getattr(document, "title", None),
                "text": getattr(document, "text", None),
                "publication_date": getattr(document, "publication_date", None),
                "last_updated": getattr(document, "last_updated", None),
            }
            if (
                not isinstance(values["url"], str) or not values["url"].strip()
                or not isinstance(values["title"], str)
                or not isinstance(values["text"], str) or len(values["text"]) > 6000
                or values["publication_date"] is not None and not isinstance(values["publication_date"], str)
                or values["last_updated"] is not None and not isinstance(values["last_updated"], str)
            ):
                raise HTTPException(status_code=502, detail="Research source document is malformed.")
            sources.append(values)
        return {
            "contract_version": 1,
            "sources": sources,
            "diagnostics": {
                "search_provider_diagnostics": getattr(documents, "search_provider_diagnostics", [])[:8],
                "fetch_diagnostics": getattr(documents, "fetch_diagnostics", {}),
            },
        }

    @router.post("/sources/fetch")
    def fetch(request: FetchSourceRequest) -> dict[str, Any]:
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported Research source contract version.")
        try:
            document = fetch_public_document(
                request.url, request.title_hint, max_chars=request.max_chars
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Research source retrieval is unavailable.") from exc
        values = {
            "url": getattr(document, "url", None),
            "title": getattr(document, "title", None),
            "text": getattr(document, "text", None),
            "publication_date": getattr(document, "publication_date", None),
            "last_updated": getattr(document, "last_updated", None),
        }
        if (
            not isinstance(values["url"], str) or not values["url"].strip()
            or not isinstance(values["title"], str)
            or not isinstance(values["text"], str) or len(values["text"]) > request.max_chars
        ):
            raise HTTPException(status_code=502, detail="Research source document is malformed.")
        return {"contract_version": 1, "source": values}

    return router

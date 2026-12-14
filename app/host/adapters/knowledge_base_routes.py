"""Host composition adapter for the portable Knowledge source-index API."""
from ... import knowledge_base
from ...task_routes import require_loopback_client
from ...modules.knowledge.api.source_routes import (
    SourceIngestRequest,
    SourceSearchRequest,
    create_source_router,
)


router = create_source_router(
    ingest_url=lambda url, *, title=None: knowledge_base.ingest_url(url, title=title),
    list_sources=lambda: knowledge_base.list_sources(),
    search_sources=lambda query, *, limit=5: knowledge_base.search(query, limit=limit),
    require_client=require_loopback_client,
)

__all__ = ["SourceIngestRequest", "SourceSearchRequest", "router"]

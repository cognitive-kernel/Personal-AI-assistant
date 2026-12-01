"""Host composition adapter for the portable Knowledge source-index API."""
from . import knowledge_base
from .task_routes import require_loopback_client
from .modules.knowledge.api.source_routes import (
    SourceIngestRequest,
    SourceSearchRequest,
    create_source_router,
)


router = create_source_router(
    ingest_url=knowledge_base.ingest_url,
    list_sources=knowledge_base.list_sources,
    search_sources=knowledge_base.search,
    require_client=require_loopback_client,
)

__all__ = ["SourceIngestRequest", "SourceSearchRequest", "router"]

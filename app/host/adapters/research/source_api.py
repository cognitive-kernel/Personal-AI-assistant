"""Host composition adapter exposing Research's versioned public-source API."""
from app.modules.research.adapters import web_sources
from app.modules.research.api.source_routes import create_source_router
from app.task_routes import require_loopback_client

router = create_source_router(
    discover_sources=web_sources.discover_sources,
    fetch_public_document=web_sources.fetch_public_document,
    require_client=require_loopback_client,
)

__all__ = ["router"]

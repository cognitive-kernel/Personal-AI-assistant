"""Host composition adapter exposing Research's versioned public-source API."""
from app.modules.research.api import (
    create_source_router,
    discover_sources,
    fetch_public_document,
)
from app.task_routes import require_loopback_client

router = create_source_router(
    discover_sources=discover_sources,
    fetch_public_document=fetch_public_document,
    require_client=require_loopback_client,
)

__all__ = ["router"]

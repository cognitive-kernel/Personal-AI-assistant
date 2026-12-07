"""Knowledge HTTP API exports loaded only when a route symbol is requested."""

__all__ = [
    "SourceIngestRequest",
    "SourceSearchRequest",
    "create_source_router",
    "FactualClaimTestRequest",
    "FactualSourceRefreshRequest",
    "FactualSourceReviewRequest",
    "create_factual_router",
]


def __getattr__(name: str):
    if name in {
        "SourceIngestRequest",
        "SourceSearchRequest",
        "create_source_router",
    }:
        from . import source_routes

        return getattr(source_routes, name)
    if name in {
        "FactualClaimTestRequest",
        "FactualSourceRefreshRequest",
        "FactualSourceReviewRequest",
        "create_factual_router",
    }:
        from . import factual_routes

        return getattr(factual_routes, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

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
        from .source_routes import (
            SourceIngestRequest,
            SourceSearchRequest,
            create_source_router,
        )

        return {
            "SourceIngestRequest": SourceIngestRequest,
            "SourceSearchRequest": SourceSearchRequest,
            "create_source_router": create_source_router,
        }[name]
    if name in {
        "FactualClaimTestRequest",
        "FactualSourceRefreshRequest",
        "FactualSourceReviewRequest",
        "create_factual_router",
    }:
        from .factual_routes import (
            FactualClaimTestRequest,
            FactualSourceRefreshRequest,
            FactualSourceReviewRequest,
            create_factual_router,
        )

        return {
            "FactualClaimTestRequest": FactualClaimTestRequest,
            "FactualSourceRefreshRequest": FactualSourceRefreshRequest,
            "FactualSourceReviewRequest": FactualSourceReviewRequest,
            "create_factual_router": create_factual_router,
        }[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

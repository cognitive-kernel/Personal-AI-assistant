"""Public Cloud Resources HTTP API entrypoints."""
from .routes import (
    CandidateReviewRequest,
    ClaimReviewRequest,
    ManualCandidateRequest,
    ModuleTaskExecutionRequest,
    ResourcePlanningRequest,
    create_cloud_resources_router,
    create_router,
)


def get_storage_contract():
    """Return read-only path and migration metadata for Host backup/health services."""
    from ..infrastructure.database import database_path
    from ..infrastructure.schema import MIGRATIONS

    return {
        "database_path": str(database_path()),
        "migration_table": "module_schema_migrations",
        "migrations": MIGRATIONS,
    }


__all__ = [
    "CandidateReviewRequest",
    "ClaimReviewRequest",
    "ManualCandidateRequest",
    "ModuleTaskExecutionRequest",
    "ResourcePlanningRequest",
    "create_cloud_resources_router",
    "create_router",
    "get_storage_contract",
]

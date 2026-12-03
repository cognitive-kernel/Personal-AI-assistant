"""Host composition for the versioned Learning HTTP boundary."""
from __future__ import annotations

import os

from ....config import defaults
from ....modules.learning.api.candidates import create_router
from ....modules.learning.infrastructure.legacy_candidates_migration import (
    migrate_legacy_chat_candidates,
)
from ....task_routes import require_loopback_client


router = create_router(
    require_client=require_loopback_client,
    token_provider=lambda: os.getenv("LEARNING_API_TOKEN"),
)


def migrate_legacy_candidates():
    """Run the module-owned, verified, non-destructive data cutover."""
    return migrate_legacy_chat_candidates(defaults.learning_db_path)


__all__ = ["router", "migrate_legacy_candidates"]

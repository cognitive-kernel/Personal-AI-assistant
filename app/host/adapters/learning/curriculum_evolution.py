"""Host composition for the Learning curriculum-evolution service."""
from app import db
from app.host.adapters.learning import source_sync as _source_sync_adapter
from app.modules.learning.application.ports import configure_port

configure_port("db", db)

from app.modules.learning.application.curriculum_evolution import (
    generate_proposals,
    list_proposals,
    review_proposal,
)

__all__ = ["generate_proposals", "list_proposals", "review_proposal"]

"""Backward-compatible host adapter for portable Chat audit persistence."""
from __future__ import annotations

from . import db
from .modules.chat import configure
from .modules.chat import audit as _implementation
from .modules.chat.audit import get_research_run_metadata, record_research_run

configure(
    settings_connection_factory=db.settings_connection,
    learning_connection_factory=db.learning_connection,
    learning_database_path=lambda: db.defaults.learning_db_path,
)

# Preserve the tested private helper surface during the compatibility window.
_review_summary = _implementation._review_summary
_source_metadata = _implementation._source_metadata
_source_discovery_summary = _implementation._source_discovery_summary
_review_model_provenance = _implementation._review_model_provenance
_memory_references = _implementation._memory_references
_sha256 = _implementation._sha256

__all__ = ["get_research_run_metadata", "record_research_run"]

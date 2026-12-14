"""Backward-compatible Host facade for public Chat audit operations."""
from __future__ import annotations

from .modules.chat import (
    get_research_run_metadata,
    memory_references as _memory_references,
    record_research_run,
    review_model_provenance as _review_model_provenance,
    review_summary as _review_summary,
    sha256 as _sha256,
    source_discovery_summary as _source_discovery_summary,
    source_metadata as _source_metadata,
)

__all__ = ["get_research_run_metadata", "record_research_run"]

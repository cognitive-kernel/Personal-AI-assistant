"""Backward-compatible Host facade for public Chat audit operations."""
from __future__ import annotations

from .modules.chat import get_research_run_metadata, record_research_run

__all__ = ["get_research_run_metadata", "record_research_run"]

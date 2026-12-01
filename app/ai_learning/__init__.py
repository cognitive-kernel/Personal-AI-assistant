"""Isolated AI knowledge capture and retrieval module."""
from .config import is_enabled, retrieval_is_enabled

# Import the Host service adapter once so settings and embedding ports are wired
# before routes, browser workers, or chat integration use the portable service.
from . import service as _service
__all__ = ["is_enabled", "retrieval_is_enabled"]

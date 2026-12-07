"""Backward-compatible Host facade for public Chat feedback operations."""
from __future__ import annotations

from .modules.chat import set_message_feedback

__all__ = ["set_message_feedback"]

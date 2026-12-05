"""Backward-compatible host adapter for portable Chat feedback persistence."""
from __future__ import annotations

from .modules.chat.feedback import set_message_feedback


__all__ = ["set_message_feedback"]

"""Portable contracts for queued programming-assistance requests."""
from __future__ import annotations

from typing import Any

PROGRAMMING_TASK_TYPE = "programming.assist"
_ALLOWED_KEYS = {"instruction", "context"}


def validate_payload(payload: dict[str, Any], *, max_context_chars: int = 12000) -> tuple[str, str]:
    """Validate untrusted programming input without consulting host settings."""
    if not isinstance(payload, dict) or set(payload) - _ALLOWED_KEYS:
        raise ValueError("Programming task payload contains unsupported fields.")
    instruction = payload.get("instruction")
    context = payload.get("context", "")
    if not isinstance(instruction, str) or not instruction.strip() or len(instruction) > 6000:
        raise ValueError("instruction must contain 1–6000 characters.")
    if not isinstance(context, str):
        raise ValueError("context must be text.")
    if isinstance(max_context_chars, bool) or not isinstance(max_context_chars, int):
        raise ValueError("max_context_chars must be an integer.")
    if len(context) > max_context_chars:
        raise ValueError(f"context exceeds the configured programming source limit of {max_context_chars} characters.")
    return instruction.strip(), context
"""Compatibility facade for the Host-owned Programming task adapter."""
from .host.adapters.programming_tasks import (
    PROGRAMMING_TASK_TYPE,
    handle_programming_task,
    validate_payload,
)

__all__ = ["PROGRAMMING_TASK_TYPE", "validate_payload", "handle_programming_task"]

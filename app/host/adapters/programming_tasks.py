"""Compatibility facade for Programming's module-owned task contract."""
from app.modules.programming.api import (
    PROGRAMMING_TASK_TYPE,
    ProgrammingLLMRuntimeError,
    ProgrammingTaskInterrupted,
    assert_task_owner,
    handle_programming_task,
)
from app.modules.programming.domain.contracts import validate_payload

__all__ = [
    "PROGRAMMING_TASK_TYPE",
    "ProgrammingLLMRuntimeError",
    "ProgrammingTaskInterrupted",
    "assert_task_owner",
    "handle_programming_task",
    "validate_payload",
]

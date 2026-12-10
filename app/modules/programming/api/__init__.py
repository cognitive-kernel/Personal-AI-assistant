"""Public Programming API and stable application contracts."""
from .routes import ProgrammingExecutionRequest, ProgrammingTaskRequest, create_router
from .security import require_loopback_client
from ..application.orchestration import execute_assistance
from ..application.tasks import (
    ProgrammingTaskInterrupted,
    assert_task_owner,
    handle_programming_task,
)
from ..domain.contracts import PROGRAMMING_TASK_TYPE, validate_payload
from ..adapters.llm_runtime import ProgrammingLLMRuntimeError

__all__ = [
    "ProgrammingExecutionRequest",
    "ProgrammingTaskRequest",
    "create_router",
    "require_loopback_client",
    "ProgrammingTaskInterrupted",
    "assert_task_owner",
    "handle_programming_task",
    "execute_assistance",
    "PROGRAMMING_TASK_TYPE",
    "validate_payload",
    "ProgrammingLLMRuntimeError",
]

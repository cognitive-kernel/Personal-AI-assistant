"""Host adapter that mounts Programming's public standalone API."""
from app.modules.programming.api import ProgrammingTaskRequest, create_router

router = create_router()

__all__ = ["ProgrammingTaskRequest", "router"]

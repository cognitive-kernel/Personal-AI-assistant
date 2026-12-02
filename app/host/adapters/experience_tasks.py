"""Host adapter wiring Experience task handlers to Task Runtime and sandbox services."""
import sys

from app import experience as _host_experience
from app import sandbox_tasks as _host_sandbox_tasks
from app import web_sources as _host_web_sources
from app.modules.experience import task_handlers as _implementation

_implementation.configure_task_runtime(
    sandbox_tasks_provider=_host_sandbox_tasks,
    web_sources_provider=_host_web_sources,
    experience_provider=_host_experience,
)

sys.modules[__name__] = _implementation


# Preserve the legacy import path while composition resides under app.host.adapters.
import sys as _sys
_sys.modules["app.experience_tasks"] = _implementation

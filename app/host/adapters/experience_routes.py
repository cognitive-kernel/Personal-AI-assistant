"""Host adapter that wires Experience routes and the loopback security boundary."""
import sys

from fastapi import Depends
from app import experience_tasks as _host_experience_tasks
from app import sandbox_consent as _host_sandbox_consent
from app import task_manager as _host_task_manager
from app.task_routes import require_loopback_client
from app.modules.experience import routes as _implementation

_implementation.configure_routes(
    task_manager_provider=_host_task_manager,
    sandbox_consent_provider=_host_sandbox_consent,
    experience_tasks_provider=_host_experience_tasks,
)

if not any(
    getattr(dependency, "dependency", None) is require_loopback_client
    for dependency in _implementation.router.dependencies
):
    _implementation.router.dependencies.append(Depends(require_loopback_client))

sys.modules[__name__] = _implementation


# Preserve the legacy import path while composition resides under app.host.adapters.
import sys as _sys
_sys.modules["app.experience_routes"] = _implementation

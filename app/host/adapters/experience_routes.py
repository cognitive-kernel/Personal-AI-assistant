"""Host adapter that wires Experience routes and the loopback security boundary."""
import sys

from fastapi import Depends
from app import experience_tasks as _host_experience_tasks
from app import sandbox_consent as _host_sandbox_consent
from app import task_manager as _host_task_manager
from app.task_worker import TaskContext as _TaskContext
from app.task_routes import require_loopback_client
from app.modules.experience import routes as _implementation
from . import experience_source_checks as _host_experience_source_checks

def _task_context_factory(task_id: int, worker_id: str, lease_epoch: int) -> _TaskContext:
    return _TaskContext(
        task_id=task_id, worker_id=worker_id, lease_epoch=lease_epoch,
        queue_api=_host_task_manager,
    )


_implementation.configure_routes(
    task_manager_provider=_host_task_manager,
    sandbox_consent_provider=_host_sandbox_consent,
    experience_tasks_provider=_host_experience_tasks,
    source_checks_provider=_host_experience_source_checks,
    task_context_factory_provider=_task_context_factory,
)

if not any(
    getattr(dependency, "dependency", None) is require_loopback_client
    for dependency in _implementation.router.dependencies
):
    _implementation.router.dependencies.append(Depends(require_loopback_client))

sys.modules["app.experience_routes"] = _implementation

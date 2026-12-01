"""Host adapter that applies the application's loopback-only API boundary."""
import sys

# Ensure the module's settings and embedding ports are wired before use.
from . import service as _service_adapter

from fastapi import Depends
from app.task_routes import require_loopback_client
from app.modules.ai_learning import routes as _implementation

if not any(
    getattr(dependency, "dependency", None) is require_loopback_client
    for dependency in _implementation.router.dependencies
):
    _implementation.router.dependencies.append(Depends(require_loopback_client))

sys.modules[__name__] = _implementation

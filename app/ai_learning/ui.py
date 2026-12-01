"""Host adapter that applies the application's loopback-only UI boundary."""
import sys

from fastapi import Depends
from app.task_routes import require_loopback_client
from app.modules.ai_learning import ui as _implementation

if not any(
    getattr(dependency, "dependency", None) is require_loopback_client
    for dependency in _implementation.router.dependencies
):
    _implementation.router.dependencies.append(Depends(require_loopback_client))

sys.modules[__name__] = _implementation

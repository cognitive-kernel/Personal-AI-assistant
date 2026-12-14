"""Host configuration adapter for Learning's public capability API."""
import os

from app.config import defaults

os.environ.setdefault("TASK_RUNTIME_API_BASE_URL", f"http://127.0.0.1:{defaults.port}")

from app.modules.learning.api.capabilities import get_capability_map

__all__ = ["get_capability_map"]

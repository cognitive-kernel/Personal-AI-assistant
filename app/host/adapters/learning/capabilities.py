"""Host adapter configuring Learning ports and loopback module endpoints."""
import os
from types import SimpleNamespace

from app.config import defaults

os.environ.setdefault("TASK_RUNTIME_API_BASE_URL", f"http://127.0.0.1:{defaults.port}")

from app import db, learning_cost_manager
from app.modules.learning.api.ports import configure_port
from app.modules.learning.api.experience_client import list_experiences

configure_port("db", db)
configure_port("experience_read", SimpleNamespace(list_experiences=list_experiences))
configure_port("learning_cost_manager", learning_cost_manager)

from app.modules.learning.api.capabilities import get_capability_map

__all__ = ["get_capability_map"]

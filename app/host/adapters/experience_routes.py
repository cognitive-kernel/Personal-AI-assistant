"""Host adapter that mounts Experience's module-owned public HTTP routers."""
import sys

# Configure the Host service ports before importing the public routers.
from . import experience as _host_experience
from ...modules.experience.api import router, experience_v1_router

__all__ = ["router", "experience_v1_router"]
sys.modules["app.experience_routes"] = sys.modules[__name__]

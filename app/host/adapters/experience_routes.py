"""Host adapter that mounts Experience's module-owned public HTTP routers."""
import sys

from ...modules.experience.api import router, experience_v1_router

__all__ = ["router", "experience_v1_router"]
sys.modules["app.experience_routes"] = sys.modules[__name__]

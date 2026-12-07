"""Host bootstrap for the Sandbox module HTTP API."""
from app.modules.sandbox.api import (
    ConsentGrantRequest,
    SandboxRunRequest,
    create_router,
)

router = create_router()

__all__ = ["ConsentGrantRequest", "SandboxRunRequest", "router"]

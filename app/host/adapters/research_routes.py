"""Host bootstrap for the Research module HTTP API."""
from app.modules.research.api import create_router

router = create_router()

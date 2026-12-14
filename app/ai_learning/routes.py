"""Host composition facade for the AI Learning-owned API router."""
import sys

# Configure optional Host settings/embedding ports before the module router is used.
from . import service as _service_adapter
from app.modules.ai_learning import routes as _implementation

sys.modules[__name__] = _implementation

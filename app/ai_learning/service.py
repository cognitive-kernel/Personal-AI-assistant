"""Host adapter for the portable AI Learning service implementation."""
import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app.modules.ai_learning import service as _implementation

_implementation.configure_runtime(
    settings_provider=_host_db.get_settings,
    embedding_provider=_host_ollama.embed,
)

sys.modules[__name__] = _implementation

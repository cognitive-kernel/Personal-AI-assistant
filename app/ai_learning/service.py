"""Host configuration adapter for the portable AI Learning service.

Only serializable settings cross this boundary. Embedding calls are made by the
module-owned HTTP client, never by an injected in-process Host callable.
"""
import os
import sys

from app import db as _host_db
from app.config import defaults
from app.modules.ai_learning import service as _implementation

_settings = _host_db.get_settings()
os.environ.setdefault(
    "AI_LEARNING_OLLAMA_BASE_URL",
    str(_settings.get("ollama_base_url") or defaults.ollama_base_url),
)
os.environ.setdefault(
    "AI_LEARNING_OLLAMA_EMBEDDING_MODEL",
    str(_settings.get("ollama_embedding_model") or defaults.ollama_embedding_model),
)
os.environ.setdefault(
    "AI_LEARNING_OLLAMA_TIMEOUT_SECONDS",
    str(_settings.get("ollama_timeout_seconds") or defaults.ollama_timeout_seconds),
)

sys.modules[__name__] = _implementation

"""Host adapter for Experience settings and embedding-provider ports."""
import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app.modules.experience import retrieval as _implementation

_implementation.configure_runtime(
    settings_provider=_host_db.get_settings,
    ollama_provider=_host_ollama,
)

sys.modules[__name__] = _implementation


# Preserve the legacy import path while composition resides under app.host.adapters.
import sys as _sys
_sys.modules["app.experience_retrieval"] = _implementation

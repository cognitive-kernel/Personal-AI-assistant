"""Host composition adapter for Learning's public application service."""
from __future__ import annotations

import sys
from types import SimpleNamespace

from app import db as _host_db
from app import ollama as _host_ollama
from app import usage_metrics as _host_usage_metrics
from app import web_sources as _host_web_sources
from app.modules.learning.api import learning_service as _implementation
from app.modules.learning.application import candidate_lifecycle as _candidate_lifecycle
from app.modules.learning.infrastructure.database import (
    ensure_initialized as _ensure_learning_initialized,
    learning_connection as _module_learning_connection,
)

# Research and inference are local Host services in the composed application.
# The distributable Learning package retains its independent HTTP clients.
_implementation.web_sources = _host_web_sources
_implementation.ollama = _host_ollama


def _initialize_learning_store() -> None:
    _ensure_learning_initialized()


# Candidate lifecycle operates on the same private Learning database as the
# public Learning service. Host settings remain a separate injected capability.
_learning_db_port = SimpleNamespace(
    get_settings=_host_db.get_settings,
    init_databases=_initialize_learning_store,
    learning_connection=_module_learning_connection,
)
_candidate_lifecycle.configure_ports(
    db=_learning_db_port,
    web_sources=_host_web_sources,
    usage_metrics=_host_usage_metrics,
    ollama=_host_ollama,
)

sys.modules[__name__] = _implementation

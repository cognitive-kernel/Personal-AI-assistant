"""Host composition adapter for Learning's public application service."""
from __future__ import annotations

import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app import usage_metrics as _host_usage_metrics
from app import web_sources as _host_web_sources
from app.modules.learning.api import learning_service as _implementation
from app.modules.learning.application import candidate_lifecycle as _candidate_lifecycle

# Research and inference are local Host services in the composed application.
# The distributable Learning package retains its independent HTTP clients.
_implementation.web_sources = _host_web_sources
_implementation.ollama = _host_ollama

# Candidate lifecycle is a module application service with explicit Host ports.
# Bind every required capability here; leaving one unset makes all candidate
# review/readiness operations fail closed with PortUnavailable.
_candidate_lifecycle.configure_ports(
    db=_host_db,
    web_sources=_host_web_sources,
    usage_metrics=_host_usage_metrics,
    ollama=_host_ollama,
)

sys.modules[__name__] = _implementation

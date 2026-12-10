"""Host composition adapter for Learning's public application service."""
from __future__ import annotations

import sys

from app import ollama as _host_ollama
from app import web_sources as _host_web_sources
from app.modules.learning.api import learning_service as _implementation

# Research and inference are local Host services in the composed application.
# The distributable Learning package retains its independent HTTP clients.
_implementation.web_sources = _host_web_sources
_implementation.ollama = _host_ollama

sys.modules[__name__] = _implementation

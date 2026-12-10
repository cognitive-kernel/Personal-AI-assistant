"""Host adapter that composes Learning with application capabilities.

The Learning domain keeps its candidate-lifecycle ports explicit so the
portable module never imports the Host. Bind those ports at the Host boundary
before route/task adapters use the shared module implementation.
"""
from __future__ import annotations

from app import db, ollama, web_sources
from app.host.adapters import usage_metrics
from app.modules.learning.application import candidate_lifecycle

candidate_lifecycle.configure_ports(
    db=db,
    web_sources=web_sources,
    usage_metrics=usage_metrics,
    ollama=ollama,
)

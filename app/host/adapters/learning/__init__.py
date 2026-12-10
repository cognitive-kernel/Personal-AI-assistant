"""Host composition for the portable Learning candidate-lifecycle ports."""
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

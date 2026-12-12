"""Host composition for the portable Learning candidate-lifecycle ports."""
from __future__ import annotations

from types import SimpleNamespace

from app import db, ollama, web_sources
from app.host.adapters import usage_metrics
from app.modules.learning import (
    configure_candidate_lifecycle_ports,
    get_settings as get_learning_settings,
    learning_connection,
)


_learning_database_port = SimpleNamespace(
    get_settings=get_learning_settings,
    init_databases=db.init_databases,
    learning_connection=learning_connection,
)

configure_candidate_lifecycle_ports(
    db=_learning_database_port,
    web_sources=web_sources,
    usage_metrics=usage_metrics,
    ollama=ollama,
)

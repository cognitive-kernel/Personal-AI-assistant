"""Host composition for the portable Learning candidate-lifecycle ports."""
from __future__ import annotations

from types import SimpleNamespace

from app import db, ollama, web_sources
from app.host.adapters import usage_metrics
from app.modules.learning.application import candidate_lifecycle
from app.modules.learning.infrastructure import database as learning_database
from app.modules.learning.infrastructure import settings as learning_settings


def _learning_module_connection():
    learning_database.ensure_initialized()
    return learning_database.connect()


_learning_database_port = SimpleNamespace(
    get_settings=learning_settings.get_settings,
    init_databases=db.init_databases,
    learning_connection=_learning_module_connection,
)

candidate_lifecycle.configure_ports(
    db=_learning_database_port,
    web_sources=web_sources,
    usage_metrics=usage_metrics,
    ollama=ollama,
)

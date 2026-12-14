"""Host composition adapter for Learning's public application service."""
from __future__ import annotations

import sqlite3
import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app import usage_metrics as _host_usage_metrics
from app import web_sources as _host_web_sources
from app import task_manager as _host_task_manager
from app.modules.learning.api import (
    configure_host_ports,
    get_module_settings,
    learning_service as _implementation,
)


def _get_host_settings():
    try:
        return _host_db.get_settings()
    except sqlite3.OperationalError:
        # Module-level tests may initialize Learning without Host settings.
        return get_module_settings()


# All cross-boundary wiring is declared through the module's public composition
# contract. The Host does not patch Learning's private implementation attributes.
configure_host_ports(
    get_settings=_get_host_settings,
    web_sources=_host_web_sources,
    usage_metrics=_host_usage_metrics,
    ollama=_host_ollama,
    task_runtime=_host_task_manager,
)

sys.modules[__name__] = _implementation

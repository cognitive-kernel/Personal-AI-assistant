"""Host composition adapter for Learning's public application service."""
from __future__ import annotations

import sqlite3
import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app import usage_metrics as _host_usage_metrics
from app import web_sources as _host_web_sources
from app.modules.learning.api import (
    configure_host_ports,
    learning_service as _implementation,
    task_lifecycle as _learning_task_lifecycle,
)
from app import task_manager as _host_task_manager

# Research and inference are local Host services in the composed application.
# The distributable Learning package retains its independent HTTP clients.
_implementation.web_sources = _host_web_sources
_implementation.ollama = _host_ollama
def _get_host_settings():
    try:
        return _host_db.get_settings()
    except sqlite3.OperationalError:
        # Standalone module tests may initialize Learning without Host settings.
        return _implementation._module_get_settings()


_implementation.get_settings = _get_host_settings


def _enqueue_host_learning_job(
    job_id,
    *,
    priority=0,
    task_context=None,
    expected_task_type=None,
    expected_payload=None,
):
    return _learning_task_lifecycle.enqueue_learning_task(
        int(job_id),
        priority=priority,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
        task_runtime=_host_task_manager,
        learning_connection=_implementation.learning_connection,
    )


def _cancel_host_learning_job_task(job_id):
    return _learning_task_lifecycle.cancel_learning_job(
        int(job_id),
        task_manager=_host_task_manager,
        learning_connection=_implementation.learning_connection,
    )


# Host composition uses the local Task Runtime module API; the standalone
# Learning package retains its HTTP Task Runtime client by default.
_implementation._enqueue_learning_job = _enqueue_host_learning_job
_implementation._cancel_learning_job_task = _cancel_host_learning_job_task

configure_host_ports(
    get_settings=_get_host_settings,
    web_sources=_host_web_sources,
    usage_metrics=_host_usage_metrics,
    ollama=_host_ollama,
)

sys.modules[__name__] = _implementation

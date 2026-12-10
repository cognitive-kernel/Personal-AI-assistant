"""Host composition adapter for the portable Experience module.

Standalone Experience uses bounded HTTP contracts. When composed into the
Host process, inject the local Task Runtime, Research, LLM Runtime, and the
existing hardened Sandbox task adapter instead of requiring a second set of
loopback services. The module-owned persistence and validation stay unchanged.
"""
from __future__ import annotations

import os
import sys
from typing import Any

from ... import ollama as _host_ollama
from ... import task_manager as _host_task_manager
from ... import web_sources as _host_web_sources
from ...host.adapters import sandbox_tasks as _host_sandbox_tasks
from ...modules.sandbox import consent as _host_sandbox_consent
from ...task_worker import TaskContext as _HostTaskContext
from ...modules.experience import service as _implementation
from ...modules.experience import retrieval as _retrieval
from ...modules.experience.application import source_checks as _source_checks
from ...modules.experience.application import task_handlers as _task_handlers
from ...modules.experience.api import routes as _routes
from ...modules.experience.infrastructure import http_clients as _http_clients


class _HostSandboxUnavailable(RuntimeError):
    """The explicitly configured Host Sandbox cannot safely execute a test."""


class _HostExperienceSandboxClient:
    """Adapt Experience's harness contract to the existing Host Sandbox handler."""

    def is_enabled(self) -> bool:
        return _host_sandbox_consent.is_enabled() is True

    def _handler(self):
        return _host_sandbox_tasks.handler_from_environment()

    def is_configured(self) -> bool:
        return self._handler() is not None

    def run_test_harness(
        self,
        source_code: str,
        *,
        timeout_seconds: int = 10,
        max_output_bytes: int = 32768,
        task_context: Any | None = None,
    ) -> dict[str, Any]:
        handler = self._handler()
        if handler is None:
            raise _HostSandboxUnavailable("The controlled Sandbox runner is not configured.")
        if not self.is_enabled():
            raise _HostSandboxUnavailable("Explicit Sandbox consent is disabled.")
        payload = {
            "source_code": source_code,
            "timeout_seconds": timeout_seconds,
            "max_output_bytes": max_output_bytes,
        }
        result = handler(payload, None, task_context)
        if not isinstance(result, dict):
            raise _HostSandboxUnavailable("Sandbox returned an invalid execution result.")
        return {
            **result,
            "execution_status": result.get("execution_status", "unknown"),
            "image": os.environ.get("SANDBOX_PYTHON_IMAGE", ""),
        }


# These are service ports, not duplicate implementations or shared databases.
_http_clients.task_runtime = _host_task_manager
_http_clients.research = _host_web_sources
_http_clients.llm_runtime = _host_ollama
_implementation.ollama = _host_ollama
_retrieval.ollama = _host_ollama
_source_checks.web_sources = _host_web_sources
_task_handlers.web_sources = _host_web_sources
_task_handlers.sandbox_client = _HostExperienceSandboxClient()
_routes.task_manager = _host_task_manager
_routes.sandbox_consent = _host_sandbox_consent
_routes.task_context_factory = lambda task_id, worker_id, lease_epoch: _HostTaskContext(
    task_id=task_id, worker_id=worker_id, lease_epoch=lease_epoch
)

sys.modules["app.experience"] = _implementation
sys.modules[__name__] = _implementation

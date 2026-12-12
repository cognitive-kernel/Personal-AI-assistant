"""Stable public entrypoints for the independently installable Research module.

Host composition may depend on this package, but must not import Research
application, adapter, or infrastructure implementation modules directly.
"""
from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS = {
    "chat": ("..application.chat", None),
    "discover_sources": ("..adapters.web_sources", "discover_sources"),
    "fetch_public_document": ("..adapters.web_sources", "fetch_public_document"),
    "create_source_router": (".source_routes", "create_source_router"),
    "create_router": (".routes", "create_router"),
    "handle_research_task": ("..application.tasks", "handle_research_task"),
    "handle_research_plan_task": ("..application.plan_tasks", "handle_research_plan_task"),
    "assert_task_owner": ("..application.tasks", "assert_task_owner"),
    "ResearchTaskInterrupted": ("..application.tasks", "ResearchTaskInterrupted"),
    "ResearchTaskValidationError": ("..domain.task_contracts", "ResearchTaskValidationError"),
    "validate_payload": ("..domain.task_contracts", "validate_payload"),
    "run_research_task": ("..domain.task_contracts", "run_research_task"),
    "TaskRuntimeUnavailable": ("..infrastructure.task_runtime_client", "TaskRuntimeUnavailable"),
    "ChatUnavailable": ("..infrastructure.chat_client", "ChatUnavailable"),
    "ChatConversationNotFound": ("..infrastructure.chat_client", "ChatConversationNotFound"),
    "OllamaUnavailable": ("..infrastructure.ollama_client", "OllamaUnavailable"),
    "run_plan_task": (".plan_tasks", "run_plan_task"),
}

__all__ = list(_EXPORTS)


def __getattr__(name: str) -> Any:
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    module_name, attribute = target
    module = import_module(module_name, __name__)
    value = module if attribute is None else getattr(module, attribute)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))

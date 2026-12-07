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
    "run_plan_task": (".plan_tasks", "run_plan_task"),
    "configure_chat_audit_http_transport": (
        "..infrastructure.chat_audit_client",
        "configure_http_transport",
    ),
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

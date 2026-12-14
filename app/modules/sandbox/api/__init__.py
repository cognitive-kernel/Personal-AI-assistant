"""Sandbox HTTP API factory with lazy route exports.

Importing schema or contract submodules must not require the optional HTTP stack.
"""
from importlib import import_module

__all__ = ["ConsentGrantRequest", "SandboxRunRequest", "create_router"]


def __getattr__(name: str):
    if name not in __all__:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    routes = import_module(".routes", __name__)
    return getattr(routes, name)

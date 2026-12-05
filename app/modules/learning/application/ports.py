"""Explicit dependency-injection ports for the Learning application service."""
from __future__ import annotations

from typing import Any


class LearningPortUnavailable(RuntimeError):
    """Raised when an optional Host capability has not been injected."""


_PORTS: dict[str, Any] = {}


def configure_ports(**ports: Any) -> None:
    """Replace the configured port set; intended for Host composition or standalone adapters."""
    _PORTS.clear()
    _PORTS.update(ports)


def configure_port(name: str, value: Any) -> None:
    """Register one optional adapter without replacing other module ports."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("port name must be non-empty.")
    if value is None:
        _PORTS.pop(name, None)
    else:
        _PORTS[name] = value


def clear_ports() -> None:
    """Clear configured ports, primarily for isolated package tests."""
    _PORTS.clear()


def get_port(name: str) -> Any:
    try:
        return _PORTS[name]
    except KeyError as exc:
        raise LearningPortUnavailable(
            f"Learning port '{name}' is not configured; inject it through configure_ports()."
        ) from exc


class PortProxy:
    """Module-like lazy proxy that forwards attribute access to an injected port."""

    __slots__ = ("_name",)

    def __init__(self, name: str) -> None:
        object.__setattr__(self, "_name", name)

    def __getattr__(self, name: str) -> Any:
        return getattr(get_port(self._name), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_name":
            object.__setattr__(self, name, value)
            return
        setattr(get_port(self._name), name, value)


def port_proxy(name: str) -> PortProxy:
    return PortProxy(name)

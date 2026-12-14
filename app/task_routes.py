"""Compatibility shim for Host Task Runtime route composition."""
import sys

from .host.adapters import task_routes as _implementation

sys.modules[__name__] = _implementation

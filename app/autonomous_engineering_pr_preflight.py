"""Compatibility alias for the Host-composed Autonomous Engineering preflight adapter."""
from importlib import import_module as _import_module
import sys as _sys

_implementation = _import_module("app.host.adapters.autonomous_engineering.pr_preflight")
_sys.modules[__name__] = _implementation

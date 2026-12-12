"""Compatibility facade for Host Research plan-task composition."""
from importlib import import_module
import sys

_implementation = import_module("app.host.adapters.research.plan_tasks")
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "research_planner", _implementation)
sys.modules[__name__] = _implementation

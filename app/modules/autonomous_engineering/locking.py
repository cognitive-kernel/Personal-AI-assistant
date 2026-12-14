"""Compatibility alias for Autonomous Engineering locking."""
from importlib import import_module as _import_module
import sys as _sys

_target = "infrastructure.locking"
_full_name = f"{__package__}.{_target}" if __package__ else _target
_implementation = _import_module(_full_name)
_parent_name, _, _child_name = __name__.rpartition(".")
_parent = _sys.modules.get(_parent_name)
if _parent is not None:
    setattr(_parent, _child_name, _implementation)
_sys.modules[__name__] = _implementation

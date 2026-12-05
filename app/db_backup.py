"""Compatibility alias for the Host-configured Storage backup engine."""
import sys
from .host.adapters import db_backup as _implementation
_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "db_backup", _implementation)
sys.modules[__name__] = _implementation

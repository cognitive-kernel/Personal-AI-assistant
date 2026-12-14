"""Compatibility alias for the independently installable Knowledge source index."""
import sys
from app.modules.knowledge import source_index as _implementation

_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "knowledge_base", _implementation)
sys.modules[__name__] = _implementation

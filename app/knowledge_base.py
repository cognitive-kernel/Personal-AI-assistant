"""Compatibility alias for the independently installable Knowledge source index."""
import sys
from app.modules.knowledge import source_index as _implementation

sys.modules[__name__] = _implementation

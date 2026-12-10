"""Compatibility alias to Learning's public knowledge-graph task API."""
import sys as _sys
from .modules.learning.api import knowledge_graph as _implementation
_sys.modules[__name__] = _implementation

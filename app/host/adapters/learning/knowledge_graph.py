"""Host compatibility alias for Learning's public knowledge_graph API."""
import sys as _sys

from app.modules.learning.api import knowledge_graph as _implementation

_sys.modules[__name__] = _implementation

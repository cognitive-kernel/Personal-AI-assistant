"""Public API entrypoint for Learning's application.knowledge_graph implementation."""
import sys as _sys

from ..application import knowledge_graph as _target

_sys.modules[__name__] = _target

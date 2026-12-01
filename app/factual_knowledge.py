"""Compatibility alias for the Knowledge module's factual-claim policy API.

The implementation and policy ownership live in app.modules.knowledge.
The host remains responsible for supplying a database connection until the
factual-knowledge schema and repositories complete their separate migration.
"""
import sys
from app.modules.knowledge import factual_knowledge as _implementation

sys.modules[__name__] = _implementation

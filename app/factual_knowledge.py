"""Compatibility alias for the Knowledge module's factual-claim policy API.

The schema, checksummed migrations, repository and policy implementation are
owned by app.modules.knowledge. Host callers must obtain connections from
app.modules.knowledge.repository.connection; this alias does not expose or
open the legacy Learning database.
"""
import sys
from app.modules.knowledge import factual_knowledge as _implementation

_parent = sys.modules.get("app")
if _parent is not None:
    setattr(_parent, "factual_knowledge", _implementation)
sys.modules[__name__] = _implementation

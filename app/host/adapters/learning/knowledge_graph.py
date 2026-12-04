"""Host adapter configuring Learning storage for module-owned knowledge-graph services."""
import sys

from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)

from app.modules.learning.application import knowledge_graph as _implementation

sys.modules[__name__] = _implementation

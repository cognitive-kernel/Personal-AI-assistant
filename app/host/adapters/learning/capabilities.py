"""Host adapter configuring the optional ports for Learning capability reporting."""
from app import db, experience, learning_cost_manager
from app.modules.learning.application.ports import configure_port

configure_port("db", db)
configure_port("experience", experience)
configure_port("learning_cost_manager", learning_cost_manager)

from app.modules.learning.application.capabilities import get_capability_map

__all__ = ["get_capability_map"]

"""Host composition for Learning recommendations."""
from app import db
from app.modules.learning.api.ports import configure_port

configure_port("db", db)

from app.modules.learning.api.recommendations import get_learning_recommendations

__all__ = ["get_learning_recommendations"]

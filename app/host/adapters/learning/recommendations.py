"""Host composition for Learning recommendations."""
from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)

from app.modules.learning.application.recommendations import get_learning_recommendations

__all__ = ["get_learning_recommendations"]

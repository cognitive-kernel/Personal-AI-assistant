"""Compatibility imports for CLI scripts; app owns shared state and lock implementations."""

from app.modules.autonomous_engineering.infrastructure.execution_lock import repository_execution_lock
from app.modules.autonomous_engineering.infrastructure.state import execution_state_directory

__all__ = ["repository_execution_lock", "execution_state_directory"]

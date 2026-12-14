"""Host compatibility adapter for Learning's public prerequisite API."""
from ....modules.learning.api.prerequisites import (
    blocked_prerequisites,
    get_topic_prerequisites,
    set_path_mode,
    set_topic_prerequisites,
)

__all__ = [
    "blocked_prerequisites",
    "get_topic_prerequisites",
    "set_path_mode",
    "set_topic_prerequisites",
]

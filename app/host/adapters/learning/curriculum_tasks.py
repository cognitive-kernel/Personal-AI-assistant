"""Host composition adapter for the Learning curriculum task service."""
from __future__ import annotations

import sys

from .... import learning, ollama, task_manager, web_sources
from ....db import get_settings, learning_connection
from ....task_worker import PermanentTaskError, RetryableTaskError
from ....modules.learning.application import curriculum_tasks as _implementation

# Preserve the legacy module's patchable dependency attributes while the
# implementation itself remains inside the Learning package.
_implementation.learning = learning
_implementation.ollama = ollama
_implementation.task_manager = task_manager
_implementation.web_sources = web_sources
_implementation.get_settings = get_settings
_implementation.learning_connection = learning_connection
_implementation.PermanentTaskError = PermanentTaskError
_implementation.RetryableTaskError = RetryableTaskError

sys.modules[__name__] = _implementation

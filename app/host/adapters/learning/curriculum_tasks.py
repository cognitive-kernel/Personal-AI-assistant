"""Host boundary adapter for Learning curriculum task error translation."""
from __future__ import annotations

import sys

from ....modules.learning.api import curriculum_tasks as _implementation
from ....modules.learning.application.task_lifecycle import (
    PermanentLearningTaskError,
    RetryableLearningTaskError,
)
from ....task_worker import PermanentTaskError, RetryableTaskError

_handle_curriculum_task = _implementation.handle_curriculum_task


def handle_curriculum_task(payload, checkpoint, context):
    try:
        return _handle_curriculum_task(payload, checkpoint, context)
    except PermanentLearningTaskError as exc:
        raise PermanentTaskError(str(exc)) from exc
    except RetryableLearningTaskError as exc:
        raise RetryableTaskError(str(exc)) from exc


_implementation.handle_curriculum_task = handle_curriculum_task
sys.modules[__name__] = _implementation

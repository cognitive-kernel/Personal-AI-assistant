"""Host adapter composing Sandbox's portable task handler with Learning and Task Runtime ports."""
from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

from ... import learning_practical, task_manager
from ...modules.sandbox import consent as sandbox_consent
from ...modules.sandbox import runner as sandbox
from ...modules.sandbox.tasks import (
    SANDBOX_LANGUAGE_TASK_TYPE,
    SANDBOX_TASK_TYPE,
    cleanup_terminal_containers as _cleanup_terminal_containers,
    handler_from_environment as _handler_from_environment,
)

_practical_adapter = SimpleNamespace(
    build_grader_source=lambda *args, **kwargs: learning_practical.build_grader_source(*args, **kwargs),
    get_test_cases=lambda *args, **kwargs: learning_practical.get_test_cases(*args, **kwargs),
    grade_case_output=lambda *args, **kwargs: learning_practical.grade_case_output(*args, **kwargs),
    build_grade_report=lambda *args, **kwargs: learning_practical.build_grade_report(*args, **kwargs),
    record_practical_attempt=lambda *args, **kwargs: learning_practical.record_practical_attempt(*args, **kwargs),
)


def handler_from_environment(
    *,
    allow_language_runners: bool = False,
    expected_task_type: str | None = None,
):
    return _handler_from_environment(
        allow_language_runners=allow_language_runners,
        expected_task_type=expected_task_type,
        practical_adapter=_practical_adapter,
    )


def cleanup_terminal_containers() -> None:
    _cleanup_terminal_containers(
        terminal_task_ids=lambda: task_manager.list_terminal_task_ids(
            limit=1000, min_terminal_age_seconds=60
        )
    )


__all__ = [
    "SANDBOX_TASK_TYPE",
    "SANDBOX_LANGUAGE_TASK_TYPE",
    "handler_from_environment",
    "cleanup_terminal_containers",
    "sandbox",
    "sandbox_consent",
    "task_manager",
    "time",
]

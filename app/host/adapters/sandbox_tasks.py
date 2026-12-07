"""Host adapter composing Sandbox's portable task handler with Learning and Task Runtime ports."""
from __future__ import annotations

import time
from typing import Any

from ... import task_manager
from ...modules.sandbox import consent as sandbox_consent
from ...modules.sandbox import runner as sandbox
from ...modules.sandbox import (
    SANDBOX_LANGUAGE_TASK_TYPE,
    SANDBOX_TASK_TYPE,
    cleanup_terminal_containers as _cleanup_terminal_containers,
    handler_from_environment as _handler_from_environment,
)



def handler_from_environment(
    *,
    allow_language_runners: bool = False,
    expected_task_type: str | None = None,
):
    return _handler_from_environment(
        allow_language_runners=allow_language_runners,
        expected_task_type=expected_task_type,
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

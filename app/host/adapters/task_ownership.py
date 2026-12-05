"""Host compatibility adapter for task-type and payload ownership checks.

The Task Runtime package owns the queue database. The legacy connection argument
is accepted for call compatibility but deliberately ignored; ownership is always
verified through the private Task Runtime API.
"""

from __future__ import annotations

from typing import Any

from app import task_manager

LEARNING_JOB_TASK_TYPE = "learning.run_job"
TOPIC_QUALITY_TASK_TYPE = "learning.evaluate_topic_quality"


def assert_task_contract(
    _connection: Any = None,
    *,
    task_id: int,
    worker_id: str,
    lease_epoch: int,
    task_type: str,
    payload_fields: dict[str, Any],
):
    """Validate the live Task Runtime lease and exact domain payload authority."""
    if not isinstance(task_type, str) or not task_type.strip():
        raise ValueError("task_type must be non-empty text.")
    if not isinstance(payload_fields, dict) or not payload_fields:
        raise ValueError("payload_fields must be a non-empty mapping.")

    row = task_manager.get_owned_task(
        task_id, worker_id, lease_epoch=lease_epoch
    )
    if row["task_type"] != task_type:
        raise task_manager.TaskManagerError(
            "Task ownership contract mismatch: task type does not authorize this operation."
        )
    payload = row.get("payload")
    if not isinstance(payload, dict) or any(
        key not in payload or payload[key] != expected
        for key, expected in payload_fields.items()
    ):
        raise task_manager.TaskManagerError(
            "Task ownership contract mismatch: payload does not authorize this domain operation."
        )
    return row


__all__ = ["LEARNING_JOB_TASK_TYPE", "TOPIC_QUALITY_TASK_TYPE", "assert_task_contract"]

from datetime import datetime, timezone

import pytest

from task_runtime import (
    MAX_TASK_PAYLOAD_BYTES,
    TaskManagerError,
    TaskNotFoundError,
    _json,
    _task,
    _timestamp,
)


def test_timestamp_requires_timezone_and_normalizes_to_utc():
    with pytest.raises(ValueError, match="timezone"):
        _timestamp(datetime(2026, 1, 1))
    value = _timestamp(datetime(2026, 1, 1, tzinfo=timezone.utc))
    assert value == "2026-01-01T00:00:00.000000+00:00"


def test_json_is_utf8_safe_and_rejects_non_finite_values():
    assert _json({"عنوان": "آزمون"}) == '{"عنوان": "آزمون"}'
    with pytest.raises(ValueError, match="NaN/Infinity"):
        _json({"value": float("nan")})
    with pytest.raises(ValueError, match="exceeds"):
        _json({"value": "x" * 100}, max_bytes=10)


def test_task_row_deserialization_preserves_nullable_fields():
    row = {
        "id": 7,
        "payload_json": '{"x": 1}',
        "checkpoint_json": None,
        "result_json": '{"ok": true}',
        "status": "succeeded",
    }
    task = _task(row)
    assert task == {
        "id": 7,
        "status": "succeeded",
        "payload": {"x": 1},
        "checkpoint": None,
        "result": {"ok": True},
    }
    assert _task(None) is None


def test_public_error_types_keep_task_manager_hierarchy():
    assert issubclass(TaskNotFoundError, TaskManagerError)
    assert MAX_TASK_PAYLOAD_BYTES == 1024 * 1024

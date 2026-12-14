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


from task_runtime import decode_page_cursor, encode_page_cursor


def test_page_cursor_round_trip_and_none():
    token = encode_page_cursor(-12, 42)
    assert decode_page_cursor(token) == (-12, 42)
    assert decode_page_cursor(None) is None


@pytest.mark.parametrize("value", ["", "not-a-cursor", "e30", "eyJ2IjoyLCJwIjoxLCJpIjoxfQ"])
def test_page_cursor_rejects_invalid_or_unsupported_payloads(value):
    with pytest.raises(ValueError, match="cursor is invalid"):
        decode_page_cursor(value)


@pytest.mark.parametrize(("priority", "item_id"), [(True, 1), (1, True), (1, 0), ("1", 1)])
def test_page_cursor_encoder_rejects_invalid_values(priority, item_id):
    with pytest.raises(ValueError):
        encode_page_cursor(priority, item_id)

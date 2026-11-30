import pytest

from app.modules.programming import PROGRAMMING_TASK_TYPE, validate_payload


def test_valid_payload_is_normalized_without_mutating_input():
    payload = {"instruction": "  fix this  ", "context": "source"}
    assert validate_payload(payload, max_context_chars=10) == ("fix this", "source")
    assert payload["instruction"] == "  fix this  "
    assert PROGRAMMING_TASK_TYPE == "programming.assist"


def test_payload_rejects_unknown_fields_and_oversized_context():
    with pytest.raises(ValueError, match="unsupported fields"):
        validate_payload({"instruction": "x", "extra": True})
    with pytest.raises(ValueError, match="configured programming source limit"):
        validate_payload({"instruction": "x", "context": "123"}, max_context_chars=2)


def test_payload_rejects_invalid_instruction_and_context():
    with pytest.raises(ValueError, match="instruction"):
        validate_payload({"instruction": " "})
    with pytest.raises(ValueError, match="context must be text"):
        validate_payload({"instruction": "x", "context": []})

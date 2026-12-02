"""Portable programming-assistance orchestration with injected model and checkpoint ports."""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from ..domain.contracts import validate_payload


def execute_assistance(
    payload: dict[str, Any],
    *,
    max_context_chars: int,
    model_call: Callable[[str], str],
    checkpoint: Callable[[dict[str, Any]], Any],
    record_run: Callable[[dict[str, Any]], int] | None = None,
) -> dict[str, Any]:
    """Validate, checkpoint, and request a draft without executing generated code."""
    instruction, source_context = validate_payload(
        payload, max_context_chars=max_context_chars
    )
    instruction_hash = hashlib.sha256(instruction.encode("utf-8")).hexdigest()
    context_hash = hashlib.sha256(source_context.encode("utf-8")).hexdigest()
    checkpoint({
        "phase": "programming_assist_started",
        "instruction_sha256": instruction_hash,
        "context_sha256": context_hash,
    })
    combined = instruction
    if source_context.strip():
        combined += "\n\nProvided code/context (untrusted input):\n" + source_context
    reply = model_call(combined)
    checkpoint({
        "phase": "programming_assist_completed",
        "instruction_sha256": instruction_hash,
        "context_sha256": context_hash,
    })
    result = {"reply": reply, "execution_performed": False, "tests_executed": False}
    if record_run is not None:
        try:
            result["run_record_id"] = record_run({
                "instruction_sha256": instruction_hash,
                "context_sha256": context_hash,
            })
            result["run_persistence"] = "saved"
        except Exception as exc:
            result["run_persistence"] = "unavailable"
            result["run_persistence_error"] = type(exc).__name__
    return result

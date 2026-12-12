"""Standalone JSON stdin/stdout entrypoint for Programming assistance."""
from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .adapters.llm_runtime import ProgrammingLLMRuntimeError
from .application.orchestration import execute_assistance


def _write(value: dict) -> None:
    sys.stdout.write(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False))
    sys.stdout.write("\n")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="programming-assist",
        description="Run one bounded Programming assistance request from JSON stdin.",
    )
    parser.add_argument("--max-context-chars", type=int, default=None)
    args = parser.parse_args(argv)

    try:
        payload = json.load(sys.stdin)
    except (OSError, UnicodeError, json.JSONDecodeError):
        _write({"error": {"type": "InvalidInput", "message": "stdin must contain one valid JSON object.", "retryable": False}})
        return 2
    if not isinstance(payload, dict):
        _write({"error": {"type": "InvalidInput", "message": "The request must be a JSON object.", "retryable": False}})
        return 2

    try:
        result = execute_assistance(payload, max_context_chars=args.max_context_chars)
    except (ValueError, TypeError) as exc:
        _write({"error": {"type": "ValidationError", "message": str(exc), "retryable": False}})
        return 2
    except ProgrammingLLMRuntimeError as exc:
        _write({
            "error": {
                "type": "LLMRuntimeUnavailable" if exc.retryable else "LLMRuntimeError",
                "message": str(exc),
                "retryable": exc.retryable,
            }
        })
        return 75 if exc.retryable else 2

    _write(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

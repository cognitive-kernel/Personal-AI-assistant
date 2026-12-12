"""Pure, bounded factual-verification harness contracts owned by Knowledge."""
from __future__ import annotations

import ast
import json
import re
import secrets
from typing import Any


FACTUAL_VERIFY_TASK_TYPE = "factual.verify_claim"

_RUNTIME_MARKER = re.compile(r"^__PAI_PYTHON_VERSION__:(\d+\.\d+\.\d+)$")
_SQLITE_RUNTIME_MARKER = re.compile(r"^__PAI_SQLITE_VERSION__:(\d+\.\d+\.\d+)$")
_NODE_RUNTIME_MARKER = re.compile(r"^__PAI_NODE_VERSION__:(\d+\.\d+\.\d+)$")
_RUST_RUNTIME_MARKER = re.compile(r"^__PAI_RUST_VERSION__:(\d+\.\d+\.\d+)$")


def validate_test_harness(source_code: str) -> None:
    """Accept bounded Python assertions only as an explicitly submitted test harness."""
    if not isinstance(source_code, str) or not source_code.strip():
        raise ValueError("source_code must be non-empty text.")
    if "\x00" in source_code or len(source_code.encode("utf-8")) > 64 * 1024:
        raise ValueError("source_code exceeds the 64 KiB limit or contains NUL characters.")
    try:
        tree = ast.parse(source_code)
    except SyntaxError as exc:
        raise ValueError("source_code must be valid Python.") from exc
    if not any(isinstance(node, ast.Assert) for node in ast.walk(tree)):
        raise ValueError("Test harness must contain at least one Python assert statement.")


def validate_domain_test_harness(source_code: str, runner_language: str) -> None:
    if runner_language in {"python", "sqlite"}:
        validate_test_harness(source_code)
        return
    if not isinstance(source_code, str) or not source_code.strip() or len(source_code.encode("utf-8")) > 64 * 1024 or "\x00" in source_code:
        raise ValueError("Test harness must be non-empty text no larger than 64 KiB.")
    if runner_language == "javascript":
        if not re.search(r"(?:\bassert(?:\.|\s*\()|throw\s+new\s+Error\s*\()", source_code):
            raise ValueError("JavaScript factual tests must contain an explicit assertion or throw new Error.")
        return
    if runner_language == "rust":
        if not re.search(r"\bassert(?:_eq|_ne)?!\s*\(", source_code):
            raise ValueError("Rust factual tests must contain assert!, assert_eq!, or assert_ne!.")
        if "fn main" in source_code:
            raise ValueError("Rust test input must be statements for the isolated main wrapper, not a custom program.")
        return
    raise ValueError("Unsupported factual test runner language.")


def wrapped_harness(source_code: str, runner_language: str = "python") -> tuple[str, str]:
    completion_marker = "__PAI_TEST_COMPLETED__:" + secrets.token_hex(16)
    if runner_language in {"python", "sqlite"}:
        encoded = json.dumps(source_code, ensure_ascii=False)
        wrapper = (
            "import json as __pai_json, platform as __pai_platform\n"
            "print('__PAI_PYTHON_VERSION__:' + __pai_platform.python_version(), flush=True)\n"
            "import sqlite3 as __pai_sqlite\n"
            "print('__PAI_SQLITE_VERSION__:' + __pai_sqlite.sqlite_version, flush=True)\n"
            f"__pai_source = __pai_json.loads({json.dumps(encoded)})\n"
            "exec(compile(__pai_source, '<factual-claim-test>', 'exec'), {'__name__': '__main__'})\n"
            f"print({json.dumps(completion_marker)}, flush=True)\n"
        )
        return wrapper, completion_marker
    if runner_language == "javascript":
        wrapper = (
            "console.log('__PAI_NODE_VERSION__:' + process.versions.node);\n"
            "const assert = require('node:assert/strict');\n"
            "(async () => {\n"
            + source_code + "\n"
            + f"console.log({json.dumps(completion_marker)});\n"
            + "})().catch((error) => { console.error(error); process.exitCode = 1; });\n"
        )
        return wrapper, completion_marker
    if runner_language == "rust":
        wrapper = (
            "fn main() {\n"
            + source_code + "\n"
            + f"println!({json.dumps(completion_marker)});\n"
            + "}\n"
        )
        return wrapper, completion_marker
    raise ValueError("Unsupported factual test runner language.")


def runtime_version(
    stdout: str, completion_marker: str, runner_language: str = "python"
) -> tuple[str | None, bool, str]:
    lines = stdout.splitlines()
    if not lines:
        return None, False, ""
    if runner_language == "javascript":
        runtime_match = _NODE_RUNTIME_MARKER.fullmatch(lines[0].strip())
    elif runner_language == "rust":
        runtime_match = _RUST_RUNTIME_MARKER.fullmatch(lines[0].strip())
    else:
        python_match = _RUNTIME_MARKER.fullmatch(lines[0].strip())
        sqlite_match = next(
            (
                match for line in lines[1:3]
                if (match := _SQLITE_RUNTIME_MARKER.fullmatch(line.strip())) is not None
            ),
            None,
        )
        runtime_match = sqlite_match if runner_language == "sqlite" else python_match
    if runtime_match is None:
        return None, False, stdout[:2000]
    completed = lines[-1].strip() == completion_marker
    output_lines = [
        line for line in (lines[1:-1] if completed else lines[1:])
        if _RUNTIME_MARKER.fullmatch(line.strip()) is None
        and _SQLITE_RUNTIME_MARKER.fullmatch(line.strip()) is None
        and _NODE_RUNTIME_MARKER.fullmatch(line.strip()) is None
        and _RUST_RUNTIME_MARKER.fullmatch(line.strip()) is None
    ]
    return runtime_match.group(1), completed, "\n".join(output_lines)[:2000]


def bounded_summary_json(summary: dict[str, Any]) -> str:
    """Serialize a valid JSON audit summary within the database's 2 KiB field limit."""
    bounded = dict(summary)
    for key, limit in (
        ("configured_image", 120),
        ("semantic_evaluator_model", 80),
        ("semantic_review_rationale", 180),
        ("semantic_source_url", 180),
        ("oracle_source_url", 180),
        ("oracle_review_note", 120),
    ):
        value = bounded.get(key)
        if isinstance(value, str):
            bounded[key] = value[:limit]
    encoded = json.dumps(bounded, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if len(encoded) <= 2000:
        return encoded
    essential_keys = (
        "runner", "execution_status", "exit_code", "runtime_version",
        "claim_hash_at_start", "test_source_sha256", "oracle_review_id",
        "semantic_rubric_version", "semantic_review_score", "semantic_review_verdict",
        "semantic_review_confidence", "semantic_evaluator_model", "semantic_evaluator_digest",
        "semantic_source_excerpt_sha256", "live_source_verified", "live_source_hashes", "output_hash",
    )
    essential = {key: bounded[key] for key in essential_keys if key in bounded}
    return json.dumps(essential, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

from __future__ import annotations

import json
import re

import pytest

from knowledge.domain.verification import (
    bounded_summary_json,
    runtime_version,
    validate_domain_test_harness,
    validate_test_harness,
    wrapped_harness,
)


@pytest.mark.parametrize("source", ["assert 1 == 1", "def test_value():\n    assert True"])
def test_python_harness_requires_assertion(source):
    validate_test_harness(source)


@pytest.mark.parametrize("source", ["", "print('not a test')", "assert 1\n" + "#" * 65540, "assert 1\x00"])
def test_python_harness_rejects_empty_oversized_or_assertion_free_source(source):
    with pytest.raises(ValueError):
        validate_test_harness(source)


def test_python_harness_rejects_invalid_syntax():
    with pytest.raises(ValueError, match="valid Python"):
        validate_test_harness("assert (")


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("javascript", "assert.equal(1, 1);"),
        ("javascript", "throw new Error('failure');"),
        ("rust", "assert_eq!(1, 1);"),
    ],
)
def test_domain_harness_accepts_explicit_assertions(language, source):
    validate_domain_test_harness(source, language)


@pytest.mark.parametrize(
    ("language", "source"),
    [
        ("javascript", "console.log('no assertion')"),
        ("rust", "println!(\"not a test\");"),
        ("rust", "assert!(true); fn main() {}"),
        ("unsupported", "assert true"),
    ],
)
def test_domain_harness_rejects_unsafe_or_unsupported_test_shapes(language, source):
    with pytest.raises(ValueError):
        validate_domain_test_harness(source, language)


@pytest.mark.parametrize("language", ["python", "sqlite", "javascript", "rust"])
def test_wrapped_harness_has_unpredictable_completion_marker(language):
    wrapper, marker = wrapped_harness("assert True" if language in {"python", "sqlite"} else "assert(true)" if language == "javascript" else "assert!(true);", language)
    assert marker.startswith("__PAI_TEST_COMPLETED__:")
    assert len(marker.rsplit(":", 1)[1]) == 32
    assert marker in wrapper


def test_runtime_version_requires_marker_and_completion():
    stdout = "__PAI_PYTHON_VERSION__:3.12.1\n__PAI_SQLITE_VERSION__:3.45.0\nhello\nDONE"
    assert runtime_version(stdout, "DONE", "python") == ("3.12.1", True, "hello")
    assert runtime_version(stdout, "DONE", "sqlite") == ("3.45.0", True, "hello")
    assert runtime_version("untrusted output", "DONE", "python") == (None, False, "untrusted output")


def test_bounded_summary_keeps_valid_json_within_database_limit():
    encoded = bounded_summary_json({"runner": "docker-sandbox", "semantic_review_rationale": "x" * 1000})
    assert len(encoded) <= 2000
    assert json.loads(encoded)["semantic_review_rationale"] == "x" * 180

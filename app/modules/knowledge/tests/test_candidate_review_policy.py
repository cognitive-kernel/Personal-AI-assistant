from __future__ import annotations

from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

import pytest

from knowledge.domain.candidate_review_policy import (
    registrable_source_domain,
    validate_digest,
)


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("example.com", "example.com"),
        ("WWW.Example.COM.", "example.com"),
        ("docs.example.co.uk", "example.co.uk"),
        ("a.b.example.com.au", "example.com.au"),
        ("localhost", "localhost"),
    ],
)
def test_registrable_source_domain_normalizes_hosts(host, expected):
    assert registrable_source_domain(host) == expected


def test_registrable_source_domain_rejects_non_string_hosts():
    with pytest.raises(TypeError, match="host must be a string"):
        registrable_source_domain(None)


def test_validate_digest_accepts_only_lowercase_sha256():
    digest = "a" * 64
    assert validate_digest(digest, "candidate_sha256") == digest
    for value in (None, "A" * 64, "a" * 63, "g" * 64):
        with pytest.raises(ValueError, match="candidate_sha256"):
            validate_digest(value, "candidate_sha256")


def test_validate_digest_requires_field_name():
    with pytest.raises(ValueError, match="field"):
        validate_digest("a" * 64, "")

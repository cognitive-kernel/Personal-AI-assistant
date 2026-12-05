from __future__ import annotations

from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

import pytest

from learning.domain.curriculum_tasks import (
    DEFAULT_TOPICS_PER_BATCH,
    MAX_TOPICS_PER_BATCH,
    MIN_TOPICS_PER_BATCH,
    normalized_source_url,
    valid_checkpoint,
    validate_curriculum_payload,
)


def test_curriculum_payload_defaults_and_trims_values():
    assert validate_curriculum_payload({"topic": "  SQLite  ", "source_text": "  notes  "}) == (
        "SQLite", DEFAULT_TOPICS_PER_BATCH, "notes"
    )


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {"topic": "SQLite"},
        {"topic": "SQLite", "source_text": "", "unexpected": True},
        {"topic": "SQLite", "source_text": "", "batch_size": 8, "max_topics": 8},
        {"topic": "", "source_text": ""},
        {"topic": "x" * 301, "source_text": ""},
        {"topic": "SQLite", "source_text": "", "batch_size": True},
        {"topic": "SQLite", "source_text": "", "batch_size": MIN_TOPICS_PER_BATCH - 1},
        {"topic": "SQLite", "source_text": "", "batch_size": MAX_TOPICS_PER_BATCH + 1},
        {"topic": "SQLite", "source_text": "x" * 501},
    ],
)
def test_curriculum_payload_rejects_invalid_contracts(payload):
    with pytest.raises(ValueError):
        validate_curriculum_payload(payload)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("https://EXAMPLE.com", "https://example.com/"),
        ("https://example.com/a?q=1#fragment", "https://example.com/a?q=1"),
        ("http://example.com", None),
        ("https://user:pass@example.com/path", None),
        ("not a url", None),
    ],
)
def test_normalized_source_url_enforces_https_and_removes_fragment(value, expected):
    assert normalized_source_url(value) == expected


def test_checkpoint_rejects_mismatched_topic_or_query_contract():
    assert valid_checkpoint({}, topic_sha256="a" * 64, queries=["q"]) == ([], [])
    payload = {
        "topic_sha256": "b" * 64,
        "queries": ["q"],
        "completed_queries": ["q"],
        "sources": [],
    }
    assert valid_checkpoint(payload, topic_sha256="a" * 64, queries=["q"]) == ([], [])
    assert valid_checkpoint(payload, topic_sha256="b" * 64, queries=["different"]) == ([], [])


def test_checkpoint_keeps_only_unique_verified_shape_sources():
    url = "https://example.com/guide#top"
    digest = "c" * 64
    payload = {
        "topic_sha256": "a" * 64,
        "queries": ["q"],
        "completed_queries": ["q", "untrusted"],
        "sources": [
            {"query": "q", "title": "Guide", "url": url, "excerpt": "Useful excerpt",
             "sha256": digest, "publication_date": "2026-01-01"},
            {"query": "q", "title": "Duplicate", "url": "https://example.com/guide",
             "excerpt": "Duplicate", "sha256": digest},
            {"query": "q", "title": "Bad digest", "url": "https://other.example/guide",
             "excerpt": "Bad", "sha256": "Z" * 64},
        ],
    }
    completed, sources = valid_checkpoint(payload, topic_sha256="a" * 64, queries=["q"])
    assert completed == ["q"]
    assert len(sources) == 1
    assert sources[0]["url"] == "https://example.com/guide"
    assert sources[0]["publication_date"] == "2026-01-01"

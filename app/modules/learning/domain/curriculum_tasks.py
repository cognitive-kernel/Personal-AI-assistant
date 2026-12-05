"""Pure curriculum task contracts and checkpoint validation owned by Learning."""
from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlsplit, urlunsplit

MIN_TOPICS_PER_BATCH = 8
DEFAULT_TOPICS_PER_BATCH = 24
MAX_TOPICS_PER_BATCH = 40
MAX_SOURCE_EXCERPT_CHARS = 1000


def validate_curriculum_payload(payload: Any) -> tuple[str, int, str]:
    if not isinstance(payload, dict):
        raise ValueError("Curriculum task payload must be an object.")
    allowed = {"topic", "source_text", "batch_size", "max_topics"}
    if set(payload) - allowed or not {"topic", "source_text"}.issubset(payload):
        raise ValueError("Curriculum task payload contains unsupported or missing fields.")
    if "batch_size" in payload and "max_topics" in payload:
        raise ValueError("Specify batch_size only; max_topics is a legacy alias.")
    topic = payload.get("topic")
    batch_size = payload.get("batch_size", payload.get("max_topics", DEFAULT_TOPICS_PER_BATCH))
    source_text = payload.get("source_text")
    if not isinstance(topic, str) or not topic.strip() or len(topic.strip()) > 300:
        raise ValueError("topic must contain 1–300 characters.")
    if isinstance(batch_size, bool) or not isinstance(batch_size, int) or not MIN_TOPICS_PER_BATCH <= batch_size <= MAX_TOPICS_PER_BATCH:
        raise ValueError(f"batch_size must be between {MIN_TOPICS_PER_BATCH} and {MAX_TOPICS_PER_BATCH}; this is per-request only, not a total curriculum limit.")
    if source_text is None:
        source_text = ""
    if not isinstance(source_text, str) or len(source_text) > 500:
        raise ValueError("source_text must contain at most 500 characters.")
    return topic.strip(), batch_size, source_text.strip()


def normalized_source_url(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            return None
        return urlunsplit(("https", parsed.netloc.lower(), parsed.path or "/", parsed.query, ""))
    except (TypeError, ValueError):
        return None


def valid_checkpoint(
    checkpoint: Any, *, topic_sha256: str, queries: list[str]
) -> tuple[list[str], list[dict[str, str]]]:
    if not isinstance(checkpoint, dict) or checkpoint.get("topic_sha256") != topic_sha256:
        return [], []
    if checkpoint.get("queries") != queries:
        return [], []
    completed = checkpoint.get("completed_queries")
    raw_sources = checkpoint.get("sources")
    if not isinstance(completed, list) or not isinstance(raw_sources, list):
        return [], []
    # Checkpoints created before query-to-source provenance was recorded cannot
    # guarantee coverage of release-history and patch-update research angles.
    if any(
        not isinstance(item, dict) or item.get("query") not in queries
        for item in raw_sources
    ):
        return [], []
    completed_queries = [
        item for item in completed
        if isinstance(item, str) and item in queries
    ]
    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw_sources:
        if not isinstance(item, dict):
            continue
        title, url, excerpt, digest = (
            item.get("title"), item.get("url"), item.get("excerpt"), item.get("sha256")
        )
        query = item.get("query")
        normalized_url = normalized_source_url(url) if isinstance(url, str) else None
        if (
            not isinstance(title, str) or not title.strip() or len(title) > 150
            or normalized_url is None or len(normalized_url) > 250
            or not isinstance(excerpt, str) or not excerpt.strip() or len(excerpt) > MAX_SOURCE_EXCERPT_CHARS
            or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or normalized_url in seen
        ):
            continue
        seen.add(normalized_url)
        sources.append({
            "title": title.strip(),
            "url": normalized_url,
            "excerpt": excerpt.strip(),
            "sha256": digest,
            "publication_date": item.get("publication_date") if isinstance(item.get("publication_date"), str) else None,
            "last_updated": item.get("last_updated") if isinstance(item.get("last_updated"), str) else None,
            "retrieved_at": item.get("retrieved_at") if isinstance(item.get("retrieved_at"), str) else None,
            "query": query if isinstance(query, str) and query in queries else "",
        })
    return completed_queries, sources

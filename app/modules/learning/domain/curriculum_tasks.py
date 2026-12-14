"""Pure curriculum task contracts and checkpoint validation owned by Learning."""
from __future__ import annotations

import json
import re
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit

MIN_TOPICS_PER_BATCH = 8
DEFAULT_TOPICS_PER_BATCH = 24
MAX_TOPICS_PER_BATCH = 40
MAX_SOURCE_EXCERPT_CHARS = 1000
MAX_PROMPT_SOURCE_EXCERPTS = 8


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


def _version_order_key(value: str) -> tuple[Any, ...] | None:
    prerelease = re.search(r"(alpha|beta|preview|pre|rc|dev)[.-]?(\d*)", value, re.IGNORECASE)
    numeric_part = value[:prerelease.start()] if prerelease else value
    numbers = re.findall(r"\d+", numeric_part)
    if not numbers:
        return None
    if prerelease:
        stage = {
            "dev": 0, "alpha": 1, "a": 1, "beta": 2, "b": 2,
            "pre": 3, "preview": 3, "rc": 4,
        }.get(prerelease.group(1).casefold(), 1)
        return tuple(int(item) for item in numbers), 0, stage, int(prerelease.group(2) or 0)
    return tuple(int(item) for item in numbers), 1, 0, 0


def _validate_chronological_topics(
    topics: list[str], topic_metadata: dict[str, Any]
) -> None:
    """Validate release chronology using dates first and product-specific version order as fallback."""
    dated_by_product: dict[str, list[tuple[str, tuple[Any, ...]]]] = {}
    version_only_by_product: dict[str, list[tuple[Any, ...]]] = {}
    for topic_value in topics:
        metadata = topic_metadata.get(topic_value, {})
        applicability = metadata.get("applicability", {}) if isinstance(metadata, dict) else {}
        if not isinstance(applicability, dict):
            continue
        product = str(applicability.get("product", "")).strip().casefold()
        versions = applicability.get("versions", [])
        version_keys = [
            _version_order_key(value)
            for value in versions
            if isinstance(value, str)
        ]
        if version_keys and all(key is not None for key in version_keys):
            normalized_versions = [key for key in version_keys if key is not None]
            if normalized_versions != sorted(normalized_versions):
                raise ValueError("Topic versions must be ordered from earliest to latest.")
        first_version = next((key for key in version_keys if key is not None), None)
        release_dates = applicability.get("release_dates", [])
        release_years = applicability.get("release_years", [])
        release_date = release_dates[0] if release_dates else None
        release_year = release_years[0] if release_years else None
        if isinstance(release_date, str) and release_date:
            dated_by_product.setdefault(product, []).append((release_date, first_version or ()))
        elif isinstance(release_year, str) and release_year:
            dated_by_product.setdefault(product, []).append((f"{release_year}-00-00", first_version or ()))
        elif first_version is not None:
            version_only_by_product.setdefault(product, []).append(first_version)

    for entries in dated_by_product.values():
        if entries != sorted(entries):
            raise ValueError(
                "Version-scoped curriculum topics must be ordered oldest-to-newest by release date/year and version."
            )
    for entries in version_only_by_product.values():
        if entries != sorted(entries):
            raise ValueError(
                "Version-scoped curriculum topics without release dates must be ordered oldest-to-newest by version."
            )


def _merge_release_ledger(
    existing: list[dict[str, Any]], incoming: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Merge duplicate release observations without discarding conflicts or provenance."""
    merged: dict[tuple[str, ...], dict[str, Any]] = {}
    for raw in [*existing, *incoming]:
        if not isinstance(raw, dict):
            continue
        item = dict(raw)
        key = (
            str(item.get("product", "")).casefold(),
            str(item.get("version", "")).casefold(),
            str(item.get("release_date") or ""),
            str(item.get("release_year") or ""),
            str(item.get("release_type") or "unknown"),
            str(item.get("platform") or "").casefold(),
            str(item.get("edition") or "").casefold(),
        )
        previous = merged.get(key)
        if previous is None:
            merged[key] = item
            continue
        previous_urls = previous.get("source_urls", [])
        incoming_urls = item.get("source_urls", [])
        previous["source_urls"] = list(dict.fromkeys(
            [*previous_urls, *incoming_urls]
        ))
        previous_status = str(previous.get("status", "unverified"))
        incoming_status = str(item.get("status", "unverified"))
        if "conflicting" in {previous_status, incoming_status}:
            previous["status"] = "conflicting"
        elif previous_status == "documented" and incoming_status == "documented":
            previous["status"] = "documented"
        elif previous_status == "unverified" and incoming_status == "unverified":
            previous["status"] = "unverified"
        else:
            previous["status"] = "partially_documented"
        notes = list(dict.fromkeys(
            value for value in (str(previous.get("notes", "")).strip(), str(item.get("notes", "")).strip())
            if value
        ))
        previous["notes"] = " | ".join(notes)[:1000]

    def sort_key(item: dict[str, Any]) -> tuple[Any, ...]:
        release_date = item.get("release_date")
        release_year = item.get("release_year")
        if isinstance(release_date, str) and release_date:
            if len(release_date) == 4:
                normalized_date = f"{release_date}-00-00"
            elif len(release_date) == 7:
                normalized_date = f"{release_date}-00"
            else:
                normalized_date = release_date
            chronology = (0, normalized_date)
        elif isinstance(release_year, str) and release_year:
            chronology = (0, f"{release_year}-00-00")
        else:
            chronology = (1, "")
        version = _version_order_key(str(item.get("version", ""))) or ()
        return (
            str(item.get("product", "")).casefold(),
            chronology,
            version,
            str(item.get("release_type", "")),
            str(item.get("platform", "")).casefold(),
            str(item.get("edition", "")).casefold(),
        )

    return sorted(merged.values(), key=sort_key)


def _parse_outline(response: str, batch_size: int) -> dict[str, Any]:
    if not isinstance(response, str) or not response.strip() or len(response) > 48000:
        raise ValueError("Curriculum model response is empty or exceeds the output limit.")
    raw = response.strip()
    try:
        value = json.loads(raw)
    except json.JSONDecodeError:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("Curriculum model did not return valid JSON.")
        try:
            value = json.loads(raw[start:end + 1])
        except json.JSONDecodeError as exc:
            raise ValueError("Curriculum model did not return valid JSON.") from exc
    if not isinstance(value, dict):
        raise ValueError("Curriculum response must be a JSON object.")
    title, raw_topics = value.get("title"), value.get("topics")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 300:
        raise ValueError("Curriculum title must contain 1–300 characters.")
    if not isinstance(raw_topics, list):
        raise ValueError("Curriculum topics must be an array.")
    has_more = value.get("has_more")
    next_focus = value.get("next_focus", "")
    if not isinstance(has_more, bool):
        raise ValueError("has_more must be a boolean.")
    if not isinstance(next_focus, str) or len(next_focus) > 1000 or (has_more and not next_focus.strip()):
        raise ValueError("next_focus is required and bounded when more batches remain.")
    topics, seen = [], set()
    for item in raw_topics:
        if not isinstance(item, str) or not item.strip() or len(item.strip()) > 300:
            raise ValueError("Every curriculum topic must contain 1–300 characters.")
        topic_value = re.sub(r"\s+", " ", item).strip()
        identity = topic_value.casefold()
        if identity in seen:
            raise ValueError("Curriculum contains duplicate topics.")
        seen.add(identity)
        topics.append(topic_value)
    minimum = MIN_TOPICS_PER_BATCH if has_more else 1
    if not minimum <= len(topics) <= batch_size:
        raise ValueError(f"A curriculum batch must contain {minimum} to {batch_size} topics.")
    notes = value.get("notes", "")
    if not isinstance(notes, str):
        raise ValueError("Curriculum notes must be a string.")
    coverage = value.get("coverage_areas", [])
    if not isinstance(coverage, list) or any(not isinstance(item, str) or not item.strip() or len(item) > 160 for item in coverage):
        raise ValueError("coverage_areas must be a list of short strings.")
    raw_metadata = value.get("topic_metadata", {})
    if not isinstance(raw_metadata, dict):
        raise ValueError("topic_metadata must be an object keyed by exact topic title.")
    topic_metadata = {}
    for topic_value in topics:
        item = raw_metadata.get(topic_value, {})
        if not isinstance(item, dict):
            raise ValueError("Each topic metadata entry must be an object.")
        applicability = item.get("applicability", {})
        source_urls = item.get("source_urls", [])
        hierarchy_path = item.get("hierarchy_path", topic_value)
        depth = item.get("depth", 0)
        if not isinstance(applicability, dict) or not isinstance(source_urls, list):
            raise ValueError("Topic applicability and source_urls have invalid types.")
        if not isinstance(hierarchy_path, str) or len(hierarchy_path) > 500:
            raise ValueError("hierarchy_path must be a string of at most 500 characters.")
        if isinstance(depth, bool) or not isinstance(depth, int) or not 0 <= depth <= 32:
            raise ValueError("Topic depth must be an integer between 0 and 32.")
        if any(not isinstance(url, str) or normalized_source_url(url) is None for url in source_urls):
            raise ValueError("Topic source_urls must contain valid HTTPS URLs.")
        allowed_applicability = {
            "status", "product", "versions", "builds", "editions", "compatibility_levels",
            "platforms", "execution_modes", "prerequisites", "permissions", "limitations", "notes",
            "release_years", "release_dates",
        }
        if set(applicability) - allowed_applicability:
            raise ValueError("Topic applicability contains unsupported fields.")
        if applicability.get("status", "unverified") not in {"documented", "partially_documented", "unverified", "conflicting"}:
            raise ValueError("Topic applicability status is invalid.")
        normalized_applicability = {}
        for key, val in applicability.items():
            if key == "status":
                normalized_applicability[key] = val
            elif key == "product":
                if not isinstance(val, str) or len(val) > 200:
                    raise ValueError("Applicability product must be a short string.")
                normalized_applicability[key] = val.strip()
            elif key == "notes":
                if not isinstance(val, str) or len(val) > 1000:
                    raise ValueError("Applicability notes must be a short string.")
                normalized_applicability[key] = val.strip()
            elif key in {"release_years", "release_dates"}:
                if not isinstance(val, list) or any(not isinstance(x, str) for x in val):
                    raise ValueError(f"Applicability field {key} must be a bounded string array.")
                values = [x.strip() for x in val if x.strip()]
                pattern = r"^\d{4}$" if key == "release_years" else r"^\d{4}(?:-\d{2}-\d{2})?$"
                if any(not re.fullmatch(pattern, item) for item in values):
                    raise ValueError(f"Applicability field {key} contains an invalid year/date.")
                if key == "release_dates":
                    for item in values:
                        if len(item) > 4:
                            try:
                                datetime.strptime(item, "%Y-%m-%d")
                            except ValueError as exc:
                                raise ValueError("Applicability release_dates contains an invalid calendar date.") from exc
                if values != sorted(values):
                    raise ValueError(f"Applicability field {key} must be in ascending chronological order.")
                normalized_applicability[key] = list(dict.fromkeys(values))
            else:
                if not isinstance(val, list) or any(not isinstance(x, str) or len(x) > 200 for x in val):
                    raise ValueError(f"Applicability field {key} must be a bounded string array.")
                normalized_applicability[key] = [x.strip() for x in val if x.strip()]
        normalized_applicability.setdefault("status", "unverified")
        topic_metadata[topic_value] = {
            "applicability": normalized_applicability,
            "source_urls": list(dict.fromkeys(normalized_source_url(url) for url in source_urls)),
            "hierarchy_path": hierarchy_path.strip() or topic_value,
            "depth": depth,
        }
    subject_map = value.get("subject_map", [])
    if not isinstance(subject_map, list) or any(
        not isinstance(item, str) or not item.strip() or len(item) > 500
        for item in subject_map
    ):
        raise ValueError("subject_map must contain non-empty taxonomy paths.")
    subject_map = list(dict.fromkeys(item.strip() for item in subject_map))
    unresolved_gaps = value.get("unresolved_gaps", [])
    if not isinstance(unresolved_gaps, list) or any(
        not isinstance(item, str) or not item.strip() or len(item) > 1000
        for item in unresolved_gaps
    ):
        raise ValueError("unresolved_gaps must contain non-empty gap descriptions.")
    unresolved_gaps = list(dict.fromkeys(item.strip() for item in unresolved_gaps))

    raw_ledger = value.get("release_ledger", [])
    if not isinstance(raw_ledger, list):
        raise ValueError("release_ledger must be an array.")
    release_ledger: list[dict[str, Any]] = []
    allowed_release_types = {
        "major", "minor", "patch", "security", "hotfix", "cumulative_update",
        "service_pack", "errata", "documentation", "deprecation", "eol", "unknown",
    }
    for raw_release in raw_ledger:
        if not isinstance(raw_release, dict):
            raise ValueError("Every release ledger entry must be an object.")
        product = raw_release.get("product", "")
        version = raw_release.get("version", "")
        release_date = raw_release.get("release_date")
        release_year = raw_release.get("release_year")
        release_type = raw_release.get("release_type", "unknown")
        platform = raw_release.get("platform", "")
        edition = raw_release.get("edition", "")
        status = raw_release.get("status", "unverified")
        notes_value = raw_release.get("notes", "")
        urls = raw_release.get("source_urls", [])
        if not isinstance(product, str) or not product.strip() or len(product) > 200:
            raise ValueError("Release ledger product must contain 1–200 characters.")
        if not isinstance(version, str) or len(version) > 120:
            raise ValueError("Release ledger version must be a string of at most 120 characters.")
        if release_date is not None:
            if not isinstance(release_date, str) or not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?", release_date):
                raise ValueError("Release ledger release_date must be an ISO date or year-month.")
            try:
                if len(release_date) == 7:
                    datetime.strptime(release_date, "%Y-%m")
                elif len(release_date) == 10:
                    datetime.strptime(release_date, "%Y-%m-%d")
            except ValueError as exc:
                raise ValueError("Release ledger contains an invalid calendar date.") from exc
        if release_year is not None and (
            not isinstance(release_year, str) or not re.fullmatch(r"\d{4}", release_year)
        ):
            raise ValueError("Release ledger release_year must be a four-digit year or null.")
        if release_type not in allowed_release_types:
            raise ValueError("Release ledger release_type is unsupported.")
        if status not in {"documented", "partially_documented", "unverified", "conflicting"}:
            raise ValueError("Release ledger status is invalid.")
        if not isinstance(platform, str) or len(platform) > 200 or not isinstance(edition, str) or len(edition) > 200:
            raise ValueError("Release ledger platform and edition must be short strings.")
        if not isinstance(notes_value, str) or len(notes_value) > 1000:
            raise ValueError("Release ledger notes must be at most 1000 characters.")
        if not isinstance(urls, list) or any(
            not isinstance(url, str) or normalized_source_url(url) is None for url in urls
        ):
            raise ValueError("Release ledger source_urls must contain valid HTTPS URLs.")
        release_ledger.append({
            "product": product.strip(),
            "version": version.strip(),
            "release_date": release_date,
            "release_year": release_year,
            "release_type": release_type,
            "platform": platform.strip(),
            "edition": edition.strip(),
            "source_urls": list(dict.fromkeys(normalized_source_url(url) for url in urls)),
            "status": status,
            "notes": notes_value.strip(),
        })
    release_ledger = _merge_release_ledger([], release_ledger)

    raw_audit = value.get("coverage_audit", {})
    if not isinstance(raw_audit, dict):
        raise ValueError("coverage_audit must be an object.")
    audit_status = raw_audit.get("status", "unknown")
    if audit_status not in {"complete", "partial", "unknown"}:
        raise ValueError("coverage_audit status must be complete, partial, or unknown.")
    coverage_audit: dict[str, Any] = {"status": audit_status}
    for key in ("earliest_release", "latest_release", "notes"):
        item = raw_audit.get(key, "")
        if not isinstance(item, str) or len(item) > 1000:
            raise ValueError(f"coverage_audit {key} must be a short string.")
        coverage_audit[key] = item.strip()
    for key in ("missing_coverage_areas", "missing_release_lines", "prerequisite_gaps"):
        items = raw_audit.get(key, [])
        if not isinstance(items, list) or any(
            not isinstance(item, str) or not item.strip() or len(item) > 500
            for item in items
        ):
            raise ValueError(f"coverage_audit {key} must be a list of short strings.")
        coverage_audit[key] = list(dict.fromkeys(item.strip() for item in items))
    if any(coverage_audit[key] for key in ("missing_coverage_areas", "missing_release_lines", "prerequisite_gaps")):
        coverage_audit["status"] = "partial"

    _validate_chronological_topics(topics, topic_metadata)
    return {
        "title": title.strip(), "topics": topics, "notes": notes.strip()[:2000],
        "coverage_areas": list(dict.fromkeys(item.strip() for item in coverage)),
        "topic_metadata": topic_metadata, "subject_map": subject_map,
        "release_ledger": release_ledger, "unresolved_gaps": unresolved_gaps,
        "coverage_audit": coverage_audit,
        "has_more": has_more, "next_focus": next_focus.strip(),
    }


def _ordered_source_evidence(sources: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Interleave every chunk of every full source body across research angles."""
    grouped: dict[str, list[list[dict[str, Any]]]] = {}
    for item in sources:
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            continue
        query = str(item.get("query", "")).strip() or "__unclassified__"
        body = item.get("content")
        if not isinstance(body, str) or not body.strip():
            body = str(item.get("excerpt", ""))
        if not body.strip():
            continue
        chunks = [
            body[offset:offset + MAX_SOURCE_EXCERPT_CHARS]
            for offset in range(0, len(body), MAX_SOURCE_EXCERPT_CHARS)
        ]
        if not chunks:
            continue
        grouped.setdefault(query, []).append([
            {
                **item,
                "excerpt": chunk,
                "content_chunk_index": index + 1,
                "content_chunk_count": len(chunks),
            }
            for index, chunk in enumerate(chunks)
        ])
    ordered: list[dict[str, Any]] = []
    groups = list(grouped.values())
    max_source_index = max((len(group) for group in groups), default=0)
    max_chunk_index = max(
        (len(chunks) for group in groups for chunks in group),
        default=0,
    )
    for chunk_index in range(max_chunk_index):
        for source_index in range(max_source_index):
            for group in groups:
                if source_index < len(group) and chunk_index < len(group[source_index]):
                    ordered.append(group[source_index][chunk_index])
    return ordered


def _source_evidence_batch_count(sources: list[dict[str, Any]]) -> int:
    count = len(_ordered_source_evidence(sources))
    return (count + MAX_PROMPT_SOURCE_EXCERPTS - 1) // MAX_PROMPT_SOURCE_EXCERPTS


def _source_evidence_batch(
    sources: list[dict[str, Any]], batch_index: int
) -> list[dict[str, Any]]:
    if isinstance(batch_index, bool) or not isinstance(batch_index, int) or batch_index < 0:
        raise ValueError("Source evidence batch index must be a non-negative integer.")
    ordered = _ordered_source_evidence(sources)
    start = batch_index * MAX_PROMPT_SOURCE_EXCERPTS
    return ordered[start:start + MAX_PROMPT_SOURCE_EXCERPTS]

# Public names for the pure policy functions are part of the module API.
version_order_key = _version_order_key
validate_chronological_topics = _validate_chronological_topics
merge_release_ledger = _merge_release_ledger
parse_outline = _parse_outline
ordered_source_evidence = _ordered_source_evidence
source_evidence_batch_count = _source_evidence_batch_count
source_evidence_batch = _source_evidence_batch

"""Portable Experience record repository with an injected task-mutation guard.

The package owns all Experience records and snapshots in its private database.
Task ownership is a host-provided context-manager port; it is held for the full
module transaction so lease reclaim/cancel cannot race a domain commit.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from contextlib import nullcontext
from pathlib import Path
from typing import Any, Callable

from ..infrastructure import database, schema

STATUSES = {
    "identified", "researching", "ready_to_test", "testing",
    "verified", "failed", "needs_review",
}
_JSON_FIELDS = (
    ("source_evidence_json", "source_evidence"),
    ("test_plan_json", "test_plan"),
    ("test_results_json", "test_results"),
)
_RECORD_COLUMNS = (
    "id", "topic", "problem", "hypothesis", "status",
    "source_evidence_json", "test_plan_json", "test_results_json",
    "takeaway", "version", "created_at", "updated_at",
    "related_knowledge_id", "related_consensus_id", "originating_knowledge_id",
)
_VERSION_COLUMNS = (
    "id", "experience_id", "version", "topic", "problem", "hypothesis",
    "status", "source_evidence_json", "test_plan_json", "test_results_json",
    "takeaway", "created_at",
)


def _initialize() -> None:
    schema.initialize_store()


def _positive_id(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{field} must be a positive integer.")
    return value


def _json_list(value: Any, field: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError(f"{field} must be a list.")
    if len(value) > 50 or any(not isinstance(item, dict) for item in value):
        raise ValueError(f"{field} must contain at most 50 objects.")
    return value


def _decode_record(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    result = dict(row)
    for column, key in _JSON_FIELDS:
        value = result.pop(column, "[]")
        try:
            decoded = json.loads(value)
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Experience record contains invalid structured JSON.") from exc
        if not isinstance(decoded, list):
            raise ValueError("Experience record contains invalid structured JSON.")
        result[key] = decoded
    return result


def _mutation_guard(task_guard: Callable[[], Any] | None):
    guard = task_guard() if task_guard is not None else nullcontext(lambda: None)
    if not hasattr(guard, "__enter__") or not hasattr(guard, "__exit__"):
        raise TypeError("task_guard must return a context manager.")
    return guard


def create_experience(
    topic: str,
    problem: str,
    hypothesis: str = "",
    *,
    status: str = "identified",
    source_evidence: list[dict[str, Any]] | None = None,
    test_plan: list[dict[str, Any]] | None = None,
    test_results: list[dict[str, Any]] | None = None,
    takeaway: str = "",
    related_knowledge_id: int | None = None,
    related_consensus_id: int | None = None,
    originating_knowledge_id: int | None = None,
    task_guard: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    topic = topic.strip() if isinstance(topic, str) else ""
    problem = problem.strip() if isinstance(problem, str) else ""
    hypothesis = hypothesis.strip() if isinstance(hypothesis, str) else ""
    if not topic or len(topic) > 300:
        raise ValueError("topic must contain 1–300 characters.")
    if not problem or len(problem) > 10000:
        raise ValueError("problem must contain 1–10000 characters.")
    if len(hypothesis) > 5000:
        raise ValueError("hypothesis must be at most 5000 characters.")
    if status not in STATUSES:
        raise ValueError("Unsupported experience status.")
    if not isinstance(takeaway, str) or len(takeaway) > 10000:
        raise ValueError("takeaway must be at most 10000 characters.")
    evidence = _json_list(source_evidence if source_evidence is not None else [], "source_evidence")
    plan = _json_list(test_plan if test_plan is not None else [], "test_plan")
    results = _json_list(test_results if test_results is not None else [], "test_results")
    for value, field in (
        (related_knowledge_id, "related_knowledge_id"),
        (related_consensus_id, "related_consensus_id"),
        (originating_knowledge_id, "originating_knowledge_id"),
    ):
        if value is not None:
            _positive_id(value, field)
    if status == "verified":
        if not evidence or not plan or not any(item.get("passed") is True for item in results):
            raise ValueError("Cannot create a verified experience without source evidence, a test plan, and a passing test result.")
    _initialize()
    with _mutation_guard(task_guard) as assert_current:
        if not callable(assert_current):
            raise TypeError("task_guard must yield a callable ownership assertion.")
        with database.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            assert_current()
            cursor = conn.execute(
                """INSERT INTO experience_records(
                       topic,problem,hypothesis,status,source_evidence_json,test_plan_json,
                       test_results_json,takeaway,related_knowledge_id,related_consensus_id,
                       originating_knowledge_id
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    topic, problem, hypothesis, status,
                    json.dumps(evidence, ensure_ascii=False, allow_nan=False),
                    json.dumps(plan, ensure_ascii=False, allow_nan=False),
                    json.dumps(results, ensure_ascii=False, allow_nan=False),
                    takeaway.strip(), related_knowledge_id, related_consensus_id,
                    originating_knowledge_id,
                ),
            )
            experience_id = int(cursor.lastrowid)
            assert_current()
            row = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
    return _decode_record(row)


def create_experience_if_missing(
    topic: str,
    problem: str,
    hypothesis: str,
    *,
    status: str,
    test_plan: list[dict[str, Any]],
    test_results: list[dict[str, Any]],
    takeaway: str,
    related_knowledge_id: int | None = None,
    related_consensus_id: int | None = None,
    task_guard: Callable[[], Any] | None = None,
) -> tuple[dict[str, Any], bool]:
    """Atomically deduplicate warning records by their complete identity."""
    topic = topic.strip() if isinstance(topic, str) else ""
    problem = problem.strip() if isinstance(problem, str) else ""
    hypothesis = hypothesis.strip() if isinstance(hypothesis, str) else ""
    if not topic or len(topic) > 300 or not problem or len(problem) > 10000 or len(hypothesis) > 5000:
        raise ValueError("Experience identity fields are invalid.")
    if status not in STATUSES:
        raise ValueError("Unsupported experience status.")
    plan = _json_list(test_plan, "test_plan")
    results = _json_list(test_results, "test_results")
    if related_knowledge_id is not None:
        _positive_id(related_knowledge_id, "related_knowledge_id")
    if related_consensus_id is not None:
        _positive_id(related_consensus_id, "related_consensus_id")
    _initialize()
    with _mutation_guard(task_guard) as assert_current:
        if not callable(assert_current):
            raise TypeError("task_guard must yield a callable ownership assertion.")
        with database.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            assert_current()
            existing = conn.execute(
                """SELECT * FROM experience_records
                   WHERE topic=? AND problem=? AND hypothesis=?""",
                (topic, problem, hypothesis),
            ).fetchone()
            if existing is not None:
                return _decode_record(existing), False
            cursor = conn.execute(
                """INSERT INTO experience_records(
                       topic,problem,hypothesis,status,source_evidence_json,test_plan_json,
                       test_results_json,takeaway,related_knowledge_id,related_consensus_id
                   ) VALUES (?, ?, ?, ?, '[]', ?, ?, ?, ?, ?)""",
                (
                    topic, problem, hypothesis, status,
                    json.dumps(plan, ensure_ascii=False, allow_nan=False),
                    json.dumps(results, ensure_ascii=False, allow_nan=False),
                    takeaway.strip(), related_knowledge_id, related_consensus_id,
                ),
            )
            experience_id = int(cursor.lastrowid)
            assert_current()
            row = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
    return _decode_record(row), True


def update_experience(
    experience_id: int,
    *,
    status: str | None = None,
    source_evidence: list[dict[str, Any]] | None = None,
    test_plan: list[dict[str, Any]] | None = None,
    test_results: list[dict[str, Any]] | None = None,
    takeaway: str | None = None,
    controlled_run: bool = False,
    task_guard: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    experience_id = _positive_id(experience_id, "experience_id")
    _initialize()
    if status is not None and status not in STATUSES:
        raise ValueError("Unsupported experience status.")
    if source_evidence is not None:
        source_evidence = _json_list(source_evidence, "source_evidence")
        for item in source_evidence:
            url = item.get("url")
            if not isinstance(url, str) or not url.startswith("https://"):
                raise ValueError("Every source evidence item must include an HTTPS URL.")
            if not isinstance(item.get("claim"), str) or not item["claim"].strip():
                raise ValueError("Every source evidence item must describe the claim it supports.")
    if test_plan is not None:
        test_plan = _json_list(test_plan, "test_plan")
    if test_results is not None:
        test_results = _json_list(test_results, "test_results")
        for item in test_results:
            if not isinstance(item.get("passed"), bool):
                raise ValueError("Every test result must have a boolean passed field.")
            if not isinstance(item.get("test"), str) or not item["test"].strip():
                raise ValueError("Every test result must name the test performed.")
    if takeaway is not None and (not isinstance(takeaway, str) or len(takeaway) > 10000):
        raise ValueError("takeaway must be at most 10000 characters.")

    with _mutation_guard(task_guard) as assert_current:
        if not callable(assert_current):
            raise TypeError("task_guard must yield a callable ownership assertion.")
        with database.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            assert_current()
            row = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
            if row is None:
                raise KeyError(experience_id)
            evidence = source_evidence if source_evidence is not None else json.loads(row["source_evidence_json"])
            results = test_results if test_results is not None else json.loads(row["test_results_json"])
            plan = test_plan if test_plan is not None else json.loads(row["test_plan_json"])
            final_status = status if status is not None else row["status"]
            if row["status"] == "verified" and not controlled_run:
                raise ValueError("Only the controlled experience runner can modify a verified record.")
            if final_status == "verified" and not controlled_run:
                raise ValueError("Only the controlled experience runner can modify a verified record.")
            if final_status == "verified":
                if not evidence:
                    raise ValueError("Cannot verify an experience without source evidence.")
                if not plan:
                    raise ValueError("Cannot verify an experience without a test plan.")
                if not results or not any(item.get("passed") is True for item in results):
                    raise ValueError("Cannot verify an experience without a passing test result.")
            _store_version_snapshot(conn, row)
            conn.execute(
                """UPDATE experience_records SET status=?,source_evidence_json=?,test_plan_json=?,
                   test_results_json=?,takeaway=?,version=version+1,updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (
                    final_status,
                    json.dumps(evidence, ensure_ascii=False, allow_nan=False),
                    json.dumps(plan, ensure_ascii=False, allow_nan=False),
                    json.dumps(results, ensure_ascii=False, allow_nan=False),
                    row["takeaway"] if takeaway is None else takeaway.strip(),
                    experience_id,
                ),
            )
            assert_current()
            updated = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
    return _decode_record(updated)


def _store_version_snapshot(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
    conn.execute(
        """INSERT OR IGNORE INTO experience_versions(
               experience_id,version,topic,problem,hypothesis,status,
               source_evidence_json,test_plan_json,test_results_json,takeaway
           ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (
            row["id"], row["version"], row["topic"], row["problem"], row["hypothesis"],
            row["status"], row["source_evidence_json"], row["test_plan_json"],
            row["test_results_json"], row["takeaway"],
        ),
    )


def list_experience_versions(experience_id: int) -> list[dict[str, Any]]:
    experience_id = _positive_id(experience_id, "experience_id")
    _initialize()
    with database.connection() as conn:
        current = conn.execute(
            """SELECT version,status,takeaway,updated_at AS created_at
               FROM experience_records WHERE id=?""",
            (experience_id,),
        ).fetchone()
        if current is None:
            raise KeyError(experience_id)
        rows = conn.execute(
            """SELECT version,status,takeaway,created_at FROM experience_versions
               WHERE experience_id=? ORDER BY version DESC""",
            (experience_id,),
        ).fetchall()
    versions = [dict(row) for row in rows]
    if not any(item["version"] == current["version"] for item in versions):
        versions.insert(0, dict(current))
    return versions


def list_experience_evolution(experience_id: int) -> dict[str, Any]:
    """Compare immutable versions by hypothesis, evidence, test plan/results, and status."""
    experience_id = _positive_id(experience_id, "experience_id")
    _initialize()
    with database.connection() as conn:
        current = conn.execute(
            """SELECT id,version,topic,problem,hypothesis,status,source_evidence_json,
                      test_plan_json,test_results_json,takeaway,updated_at AS created_at
               FROM experience_records WHERE id=?""",
            (experience_id,),
        ).fetchone()
        if current is None:
            raise KeyError(experience_id)
        snapshots = conn.execute(
            """SELECT version,topic,problem,hypothesis,status,source_evidence_json,
                      test_plan_json,test_results_json,takeaway,created_at
               FROM experience_versions WHERE experience_id=? ORDER BY version""",
            (experience_id,),
        ).fetchall()

    versions: list[dict[str, Any]] = [dict(row) for row in snapshots]
    current_dict = dict(current)
    if not any(int(item["version"]) == int(current_dict["version"]) for item in versions):
        versions.append(current_dict)
    versions.sort(key=lambda item: int(item["version"]))

    def decode(item: dict[str, Any]) -> dict[str, Any]:
        result = dict(item)
        for source, target in _JSON_FIELDS:
            try:
                value = json.loads(result.pop(source))
            except (TypeError, json.JSONDecodeError) as exc:
                raise ValueError("Experience history contains invalid structured JSON.") from exc
            if not isinstance(value, list):
                raise ValueError("Experience history contains invalid structured JSON.")
            result[target] = value
        return result

    decoded = [decode(item) for item in versions]

    def canonical_items(items: list[dict[str, Any]], kind: str) -> dict[str, str]:
        keyed: dict[str, str] = {}
        for item in items:
            if kind == "evidence":
                identity = json.dumps(
                    {"url": item.get("url"), "claim": item.get("claim"), "sha256": item.get("sha256")},
                    ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                )
            elif kind == "tests":
                identity = str(item.get("test", "")).strip()
            else:
                identity = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            if identity:
                keyed[identity] = json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return keyed

    changes: list[dict[str, Any]] = []
    for previous, newer in zip(decoded, decoded[1:]):
        evidence_before = canonical_items(previous["source_evidence"], "evidence")
        evidence_after = canonical_items(newer["source_evidence"], "evidence")
        plan_before = canonical_items(previous["test_plan"], "tests")
        plan_after = canonical_items(newer["test_plan"], "tests")
        results_before = canonical_items(previous["test_results"], "tests")
        results_after = canonical_items(newer["test_results"], "tests")
        changed_fields = [
            field for field in ("topic", "problem", "hypothesis", "status", "takeaway")
            if previous.get(field) != newer.get(field)
        ]
        if plan_before != plan_after:
            changed_fields.append("test_plan")
        if results_before != results_after:
            changed_fields.append("test_results")
        if evidence_before != evidence_after:
            changed_fields.append("source_evidence")
        changes.append({
            "from_version": int(previous["version"]),
            "to_version": int(newer["version"]),
            "changed_fields": changed_fields,
            "hypothesis_changed": previous["hypothesis"] != newer["hypothesis"],
            "status_transition": {"from": previous["status"], "to": newer["status"]},
            "evidence_added": [json.loads(evidence_after[key]) for key in sorted(evidence_after.keys() - evidence_before.keys())],
            "evidence_removed": [json.loads(evidence_before[key]) for key in sorted(evidence_before.keys() - evidence_after.keys())],
            "test_plan_added": [json.loads(plan_after[key]) for key in sorted(plan_after.keys() - plan_before.keys())],
            "test_plan_removed": [json.loads(plan_before[key]) for key in sorted(plan_before.keys() - plan_after.keys())],
            "test_results_added_or_changed": [
                json.loads(results_after[key]) for key in sorted(results_after)
                if key not in results_before or results_before[key] != results_after[key]
            ],
            "test_results_removed": [
                json.loads(results_before[key]) for key in sorted(results_before.keys() - results_after.keys())
            ],
            "recorded_at": newer.get("created_at"),
        })
    return {
        "experience_id": experience_id,
        "current_version": int(decoded[-1]["version"]),
        "version_count": len(decoded),
        "changes": changes,
        "interpretation_limit": (
            "This is a deterministic field-level history of hypotheses, source evidence, plans, and test outcomes; "
            "it does not infer semantic equivalence or prove that a hypothesis is true."
        ),
    }


def rollback_experience(
    experience_id: int,
    target_version: int,
    *,
    controlled_run: bool = False,
    task_guard: Callable[[], Any] | None = None,
) -> dict[str, Any]:
    if not controlled_run:
        raise ValueError("Only the controlled experience runner can roll back an experience.")
    experience_id = _positive_id(experience_id, "experience_id")
    target_version = _positive_id(target_version, "target_version")
    _initialize()
    with _mutation_guard(task_guard) as assert_current:
        if not callable(assert_current):
            raise TypeError("task_guard must yield a callable ownership assertion.")
        with database.connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            assert_current()
            current = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
            if current is None:
                raise KeyError(experience_id)
            target = conn.execute(
                "SELECT * FROM experience_versions WHERE experience_id=? AND version=?",
                (experience_id, target_version),
            ).fetchone()
            if target is None or target_version >= int(current["version"]):
                raise ValueError("Target version must be an available older snapshot.")
            _store_version_snapshot(conn, current)
            conn.execute(
                """UPDATE experience_records SET topic=?,problem=?,hypothesis=?,status=?,
                   source_evidence_json=?,test_plan_json=?,test_results_json=?,takeaway=?,
                   version=version+1,updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (
                    target["topic"], target["problem"], target["hypothesis"], target["status"],
                    target["source_evidence_json"], target["test_plan_json"],
                    target["test_results_json"], target["takeaway"], experience_id,
                ),
            )
            assert_current()
            updated = conn.execute(
                "SELECT * FROM experience_records WHERE id=?", (experience_id,)
            ).fetchone()
    return _decode_record(updated)


def get_experience(experience_id: int) -> dict[str, Any]:
    experience_id = _positive_id(experience_id, "experience_id")
    _initialize()
    with database.connection() as conn:
        row = conn.execute(
            "SELECT * FROM experience_records WHERE id=?", (experience_id,)
        ).fetchone()
    if row is None:
        raise KeyError(experience_id)
    return _decode_record(row)


def get_experience_by_identity(topic: str, problem: str, hypothesis: str) -> dict[str, Any] | None:
    _initialize()
    with database.connection() as conn:
        row = conn.execute(
            """SELECT * FROM experience_records
               WHERE topic=? AND problem=? AND hypothesis=?""",
            (topic, problem, hypothesis),
        ).fetchone()
    return _decode_record(row) if row is not None else None


def set_originating_knowledge_id(experience_id: int, knowledge_id: int) -> dict[str, Any]:
    experience_id = _positive_id(experience_id, "experience_id")
    knowledge_id = _positive_id(knowledge_id, "knowledge_id")
    _initialize()
    with database.connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """UPDATE experience_records SET originating_knowledge_id=?,updated_at=CURRENT_TIMESTAMP
               WHERE id=? AND originating_knowledge_id IS NULL""",
            (knowledge_id, experience_id),
        )
        row = conn.execute(
            "SELECT * FROM experience_records WHERE id=?", (experience_id,)
        ).fetchone()
    if row is None:
        raise KeyError(experience_id)
    return _decode_record(row)


def list_experiences(
    topic: str | None = None,
    status: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    _initialize()
    if status is not None and status not in STATUSES:
        raise ValueError("Unsupported experience status.")
    if isinstance(limit, bool) or not isinstance(limit, int):
        raise ValueError("limit must be an integer.")
    clauses: list[str] = []
    params: list[Any] = []
    if topic:
        clauses.append("topic LIKE ?")
        params.append("%" + topic.strip()[:300] + "%")
    if status:
        clauses.append("status=?")
        params.append(status)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    with database.connection() as conn:
        rows = conn.execute(
            "SELECT id FROM experience_records" + where
            + " ORDER BY updated_at DESC,id DESC LIMIT ?",
            (*params, max(1, min(5000, limit))),
        ).fetchall()
    return [get_experience(int(row["id"])) for row in rows]


def search_relevant_failures(
    query: str,
    query_variants: list[str] | None = None,
    limit: int = 3,
) -> list[dict[str, Any]]:
    """Retrieve failed/review-needed attempts as warnings, never as verified advice."""
    if not isinstance(query, str) or not query.strip():
        return []
    tokens: set[str] = set()
    for variant in [query, *(query_variants or [])][:8]:
        if isinstance(variant, str):
            tokens.update(re.findall(r"[\w-]{2,}", variant.casefold(), flags=re.UNICODE))
    if not tokens:
        return []
    _initialize()
    with database.connection() as conn:
        rows = conn.execute(
            """SELECT * FROM experience_records
               WHERE status IN ('needs_review','failed')
               ORDER BY updated_at DESC,id DESC LIMIT 400"""
        ).fetchall()
    ranked: list[tuple[float, dict[str, Any]]] = []
    for row in rows:
        item = _decode_record(row)
        searchable = " ".join([
            str(item["topic"]), str(item["problem"]), str(item["hypothesis"]), str(item["takeaway"]),
            " ".join(str(result.get("test", "")) for result in item["test_results"]),
        ]).casefold()
        item_tokens = set(re.findall(r"[\w-]{2,}", searchable, flags=re.UNICODE))
        overlap = len(tokens & item_tokens)
        if overlap:
            topic_tokens = set(re.findall(r"[\w-]{2,}", str(item["topic"]).casefold(), flags=re.UNICODE))
            score = overlap / (len(tokens) ** 0.5) + 1.5 * len(tokens & topic_tokens)
            ranked.append((score, item))
    ranked.sort(key=lambda pair: (pair[0], pair[1]["updated_at"], pair[1]["id"]), reverse=True)
    return [item for _, item in ranked[:max(1, min(10, int(limit)))]]


def import_records_export(export_path: str) -> dict[str, int]:
    """Import a versioned Experience records export without opening Learning's database."""
    import json

    candidate = Path(export_path).expanduser()
    if candidate.is_symlink():
        raise ValueError("Experience records export must not be a symbolic link.")
    path = candidate.resolve(strict=True)
    if not path.is_file() or path.stat().st_size > 20 * 1024 * 1024:
        raise ValueError("Experience records export must be a regular file no larger than 20 MiB.")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError("Experience records export is not valid UTF-8 JSON.") from exc
    if (
        not isinstance(payload, dict)
        or set(payload) != {"format", "version", "records", "versions", "sequences"}
        or payload.get("format") != "experience-records-export"
        or payload.get("version") != 1
        or not isinstance(payload.get("records"), list)
        or not isinstance(payload.get("versions"), list)
        or len(payload["records"]) > 50000
        or len(payload["versions"]) > 100000
        or not isinstance(payload.get("sequences"), dict)
        or set(payload["sequences"]) != {"experience_records", "experience_versions"}
    ):
        raise ValueError("Experience records export contract is unsupported or invalid.")

    normalized_records: list[tuple[Any, ...]] = []
    for record in payload["records"]:
        if not isinstance(record, dict) or set(record) != set(_RECORD_COLUMNS):
            raise ValueError("Experience records export contains an invalid record shape.")
        _positive_id(record["id"], "experience_id")
        _positive_id(record["version"], "version")
        if record["status"] not in STATUSES:
            raise ValueError("Experience records export contains an invalid status.")
        for field in ("topic", "problem", "hypothesis", "takeaway", "created_at", "updated_at"):
            if not isinstance(record[field], str) or len(record[field]) > 20000:
                raise ValueError("Experience records export contains invalid text metadata.")
        for field in ("related_knowledge_id", "related_consensus_id", "originating_knowledge_id"):
            if record[field] is not None:
                _positive_id(record[field], field)
        for field in ("source_evidence_json", "test_plan_json", "test_results_json"):
            try:
                value = json.loads(record[field])
            except (TypeError, ValueError) as exc:
                raise ValueError("Experience records export contains invalid JSON fields.") from exc
            if not isinstance(value, list):
                raise ValueError("Experience records export JSON fields must contain lists.")
        normalized_records.append(tuple(record[column] for column in _RECORD_COLUMNS))

    normalized_versions: list[tuple[Any, ...]] = []
    for version in payload["versions"]:
        if not isinstance(version, dict) or set(version) != set(_VERSION_COLUMNS):
            raise ValueError("Experience records export contains an invalid version shape.")
        _positive_id(version["id"], "version_id")
        _positive_id(version["experience_id"], "experience_id")
        _positive_id(version["version"], "version")
        if version["status"] not in STATUSES:
            raise ValueError("Experience records export contains an invalid version status.")
        for field in ("topic", "problem", "hypothesis", "takeaway", "created_at"):
            if not isinstance(version[field], str) or len(version[field]) > 20000:
                raise ValueError("Experience records export contains invalid version metadata.")
        for field in ("source_evidence_json", "test_plan_json", "test_results_json"):
            try:
                value = json.loads(version[field])
            except (TypeError, ValueError) as exc:
                raise ValueError("Experience records export contains invalid version JSON.") from exc
            if not isinstance(value, list):
                raise ValueError("Experience records export version JSON fields must contain lists.")
        normalized_versions.append(tuple(version[column] for column in _VERSION_COLUMNS))

    sequences = payload["sequences"]
    for key in ("experience_records", "experience_versions"):
        if isinstance(sequences[key], bool) or not isinstance(sequences[key], int) or sequences[key] < 0:
            raise ValueError("Experience records export contains invalid sequence metadata.")

    _initialize()
    with database.connection() as destination:
        destination.execute("BEGIN IMMEDIATE")
        for values in normalized_records:
            destination.execute(
                "INSERT INTO experience_records(" + ",".join(_RECORD_COLUMNS) + ") VALUES ("
                + ",".join("?" for _ in _RECORD_COLUMNS) + ") ON CONFLICT(id) DO NOTHING",
                values,
            )
            stored = destination.execute(
                "SELECT " + ",".join(_RECORD_COLUMNS) + " FROM experience_records WHERE id=?",
                (values[0],),
            ).fetchone()
            if stored is None or tuple(stored) != values:
                raise RuntimeError("Imported Experience record conflicts with module-owned data.")

        for values in normalized_versions:
            destination.execute(
                """INSERT INTO experience_versions(
                       id,experience_id,version,topic,problem,hypothesis,status,
                       source_evidence_json,test_plan_json,test_results_json,takeaway,created_at
                   ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",
                values,
            )
            stored = destination.execute(
                """SELECT id,experience_id,version,topic,problem,hypothesis,status,
                          source_evidence_json,test_plan_json,test_results_json,takeaway,created_at
                   FROM experience_versions WHERE id=?""",
                (values[0],),
            ).fetchone()
            if stored is None or tuple(stored) != values:
                raise RuntimeError("Imported Experience version conflicts with module-owned data.")

        for table, sequence in sequences.items():
            if sequence:
                current = destination.execute(
                    "SELECT seq FROM sqlite_sequence WHERE name=?", (table,)
                ).fetchone()
                if current is None:
                    destination.execute(
                        "INSERT INTO sqlite_sequence(name,seq) VALUES (?,?)", (table, sequence)
                    )
                elif int(current[0]) < sequence:
                    destination.execute(
                        "UPDATE sqlite_sequence SET seq=? WHERE name=?", (sequence, table)
                    )
        integrity = destination.execute("PRAGMA integrity_check").fetchone()
        if integrity is None or integrity[0] != "ok":
            raise RuntimeError("Experience records failed integrity validation.")
    return {"experiences": len(normalized_records), "versions": len(normalized_versions)}

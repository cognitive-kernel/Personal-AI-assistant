"""Cloud Resources-owned persistence for dry-run resource selection plans."""
from __future__ import annotations

import json
import re
from contextlib import closing
from typing import Any
from urllib.parse import urlparse

from . import database
from . import schema
from ..domain.errors import CloudResourceConflictError, CloudResourceError, CloudResourceNotFoundError


def _initialize_store() -> None:
    database.initialize_store(schema.MIGRATIONS)


def _connect():
    return database.connect()


def save_resource_selection_plan(plan: Any) -> dict[str, Any]:
    """Persist a minimal local snapshot of a dry-run plan and per-candidate decisions."""
    _initialize_store()
    if not isinstance(plan, dict):
        raise CloudResourceError("Resource selection plan must be an object.")
    plan_version = plan.get("plan_version")
    status = plan.get("status")
    requirements = plan.get("requirements")
    limitations = plan.get("limitations", [])
    decisions = plan.get("candidates")
    selected_id = plan.get("selected_candidate_id")
    if plan_version != "provider-neutral-selection-v1":
        raise CloudResourceError("Resource selection plan version is unsupported.")
    if status not in {"candidate_found", "no_eligible_candidate"}:
        raise CloudResourceError("Resource selection plan status is invalid.")
    if (
        not isinstance(requirements, dict)
        or not isinstance(limitations, list)
        or any(not isinstance(item, str) for item in limitations)
        or not isinstance(decisions, list)
    ):
        raise CloudResourceError("Resource selection plan requirements, limitations, or decisions are invalid.")
    if plan.get("execution_authorized") is not False or plan.get("remote_execution_enabled") is not False:
        raise CloudResourceError("A dry-run plan cannot authorize remote execution.")
    if selected_id is not None and (
        isinstance(selected_id, bool) or not isinstance(selected_id, int) or selected_id < 1
    ):
        raise CloudResourceError("Selected candidate ID is invalid.")

    try:
        requirements_json = json.dumps(
            requirements, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        limitations_json = json.dumps(
            limitations, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
    except (TypeError, ValueError) as exc:
        raise CloudResourceError("Plan requirements or limitations are not safe JSON data.") from exc

    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        cursor = connection.execute(
            """INSERT INTO cloud_resource_selection_plans(
                   plan_version, requirements_json, limitations_json, status, selected_candidate_id,
                   execution_authorized, remote_execution_enabled
               ) VALUES (?, ?, ?, ?, ?, 0, 0)""",
            (plan_version, requirements_json, limitations_json, status, selected_id),
        )
        plan_id = int(cursor.lastrowid)
        for decision in decisions:
            if not isinstance(decision, dict):
                raise CloudResourceError("Plan contains an invalid candidate decision.")
            candidate_id = decision.get("candidate_id")
            if candidate_id is not None and (
                isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1
            ):
                raise CloudResourceError("Plan candidate ID is invalid.")
            domain = decision.get("provider_domain")
            content_hash = decision.get("content_sha256")
            if domain is not None and (not isinstance(domain, str) or len(domain) > 255):
                raise CloudResourceError("Plan provider domain is invalid.")
            if content_hash is not None and (
                not isinstance(content_hash, str) or not re.fullmatch(r"[0-9a-f]{64}", content_hash)
            ):
                raise CloudResourceError("Plan candidate content hash is invalid.")
            eligible = decision.get("eligible_for_adapter_review")
            if type(eligible) is not bool:
                raise CloudResourceError("Plan eligibility decision must be a boolean.")
            preflight = decision.get("preflight_status")
            if preflight not in {"blocked", "needs_review", "ready_for_provider_adapter"}:
                raise CloudResourceError("Plan preflight status is invalid.")
            json_fields = {}
            for field in (
                "capabilities", "reasons", "policy_blockers", "policy_review_needed"
            ):
                value = decision.get(field)
                expected_type = dict if field == "capabilities" else list
                if not isinstance(value, expected_type):
                    raise CloudResourceError(f"Plan field {field} has an invalid shape.")
                try:
                    json_fields[field] = json.dumps(
                        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
                    )
                except (TypeError, ValueError) as exc:
                    raise CloudResourceError(f"Plan field {field} is not safe JSON data.") from exc
            connection.execute(
                """INSERT INTO cloud_resource_selection_decisions(
                       plan_id, candidate_id, provider_domain, content_sha256,
                       eligible_for_adapter_review, preflight_status, capabilities_json,
                       reasons_json, policy_blockers_json, policy_review_needed_json
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    plan_id, candidate_id, domain, content_hash, int(eligible), preflight,
                    json_fields["capabilities"], json_fields["reasons"],
                    json_fields["policy_blockers"], json_fields["policy_review_needed"],
                ),
            )
        connection.commit()
    return get_resource_selection_plan(plan_id)


def get_resource_selection_plan(plan_id: int) -> dict[str, Any]:
    _initialize_store()
    if isinstance(plan_id, bool) or not isinstance(plan_id, int) or plan_id < 1:
        raise ValueError("plan_id must be a positive integer.")
    with closing(_connect()) as connection:
        row = connection.execute(
            """SELECT id, plan_version, requirements_json, limitations_json, status, selected_candidate_id,
                      execution_authorized, remote_execution_enabled, created_at
               FROM cloud_resource_selection_plans WHERE id=?""",
            (plan_id,),
        ).fetchone()
        if row is None:
            raise CloudResourceNotFoundError("Resource selection plan was not found.")
        decision_rows = connection.execute(
            """SELECT candidate_id, provider_domain, content_sha256, eligible_for_adapter_review,
                      preflight_status, capabilities_json, reasons_json, policy_blockers_json,
                      policy_review_needed_json, evaluated_at
               FROM cloud_resource_selection_decisions WHERE plan_id=? ORDER BY id""",
            (plan_id,),
        ).fetchall()
    return {
        "plan_id": int(row["id"]),
        "plan_version": row["plan_version"],
        "requirements": json.loads(row["requirements_json"]),
        "limitations": json.loads(row["limitations_json"]),
        "status": row["status"],
        "selected_candidate_id": row["selected_candidate_id"],
        "execution_authorized": False,
        "remote_execution_enabled": False,
        "created_at": row["created_at"],
        "candidates": [
            {
                "candidate_id": item["candidate_id"],
                "provider_domain": item["provider_domain"],
                "content_sha256": item["content_sha256"],
                "eligible_for_adapter_review": bool(item["eligible_for_adapter_review"]),
                "preflight_status": item["preflight_status"],
                "capabilities": json.loads(item["capabilities_json"]),
                "reasons": json.loads(item["reasons_json"]),
                "policy_blockers": json.loads(item["policy_blockers_json"]),
                "policy_review_needed": json.loads(item["policy_review_needed_json"]),
                "evaluated_at": item["evaluated_at"],
                "execution_authorized": False,
            }
            for item in decision_rows
        ],
    }


def list_resource_selection_plans(*, limit: int = 20) -> list[dict[str, Any]]:
    _initialize_store()
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100.")
    with closing(_connect()) as connection:
        rows = connection.execute(
            "SELECT id FROM cloud_resource_selection_plans ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [get_resource_selection_plan(int(row["id"])) for row in rows]



def _serialize_candidate(row: Any) -> dict[str, Any]:
    item = dict(row)
    item["resource_signals"] = json.loads(item.pop("resource_signals_json"))
    item["quota"] = json.loads(item.pop("quota_json"))
    return item


def mark_stale_candidates(*, max_age_days: int = 30) -> int:
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or not 1 <= max_age_days <= 3650:
        raise ValueError("max_age_days must be between 1 and 3650.")
    _initialize_store()
    with closing(_connect()) as connection:
        cursor = connection.execute(
            """UPDATE cloud_resource_candidates
               SET freshness_status='stale', availability_status='unknown',
                   updated_at=CURRENT_TIMESTAMP
               WHERE last_seen_at < datetime('now', ?)
                 AND freshness_status != 'stale'""",
            (f"-{max_age_days} days",),
        )
        connection.commit()
        return max(0, int(cursor.rowcount))


def review_candidate(
    candidate_id: int,
    *,
    expected_content_sha256: str,
    review_status: str,
    availability_status: str = "unknown",
    quota: dict[str, Any] | None = None,
    terms_url: str | None = None,
) -> dict[str, Any]:
    from ..domain.candidate_extraction import normalize_source_url

    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise ValueError("candidate_id must be a positive integer.")
    if not isinstance(expected_content_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", expected_content_sha256):
        raise ValueError("expected_content_sha256 must be a lowercase SHA-256 digest.")
    if review_status not in {"approved", "rejected"}:
        raise ValueError("review_status must be approved or rejected.")
    if availability_status not in {"unknown", "available", "unavailable", "requires_auth"}:
        raise ValueError("availability_status is invalid.")
    quota = {} if quota is None else quota
    if not isinstance(quota, dict):
        raise ValueError("quota must be a JSON object.")
    try:
        quota_json = json.dumps(quota, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ValueError("quota must contain only finite JSON values.") from exc
    if review_status == "rejected" and availability_status == "available":
        raise ValueError("A rejected provider candidate cannot be marked available.")
    _initialize_store()
    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET freshness_status='stale', availability_status='unknown',
                   updated_at=CURRENT_TIMESTAMP
               WHERE last_seen_at < datetime('now', '-30 days')
                 AND freshness_status != 'stale'"""
        )
        row = connection.execute(
            "SELECT * FROM cloud_resource_candidates WHERE id=?", (candidate_id,)
        ).fetchone()
        if row is None:
            raise CloudResourceNotFoundError(f"Cloud resource candidate {candidate_id} does not exist.")
        if row["content_sha256"] != expected_content_sha256:
            raise CloudResourceConflictError("Source content changed; refresh the candidate before reviewing.")
        if row["freshness_status"] != "fresh":
            raise CloudResourceConflictError("Candidate evidence is stale; run discovery again before reviewing.")
        normalized_terms_url = None
        if terms_url is not None:
            if not isinstance(terms_url, str) or urlparse(terms_url).scheme.lower() != "https":
                raise CloudResourceError("terms_url must use HTTPS.")
            try:
                normalized_terms_url, _ = normalize_source_url(terms_url)
            except ValueError as exc:
                raise CloudResourceError(str(exc)) from exc
        if review_status == "approved" and not normalized_terms_url:
            raise CloudResourceError("An HTTPS terms_url is required to approve a provider candidate.")
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET review_status=?, availability_status=?, quota_json=?, terms_url=?,
                   reviewed_at=CURRENT_TIMESTAMP, reviewed_content_sha256=content_sha256,
                   freshness_status='fresh', updated_at=CURRENT_TIMESTAMP
               WHERE id=?""",
            (review_status, availability_status, quota_json, normalized_terms_url, candidate_id),
        )
        updated = connection.execute(
            "SELECT * FROM cloud_resource_candidates WHERE id=?", (candidate_id,)
        ).fetchone()
        connection.commit()
    return _serialize_candidate(updated)


def review_claim(
    candidate_id: int,
    claim_id: int,
    *,
    expected_source_content_sha256: str,
    review_status: str,
) -> dict[str, Any]:
    for name, value in (("candidate_id", candidate_id), ("claim_id", claim_id)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer.")
    if not isinstance(expected_source_content_sha256, str) or not re.fullmatch(
        r"[0-9a-f]{64}", expected_source_content_sha256
    ):
        raise ValueError("expected_source_content_sha256 must be a lowercase SHA-256 digest.")
    if review_status not in {"accepted", "rejected"}:
        raise ValueError("review_status must be accepted or rejected.")
    _initialize_store()
    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET freshness_status='stale', availability_status='unknown',
                   updated_at=CURRENT_TIMESTAMP
               WHERE last_seen_at < datetime('now', '-30 days')
                 AND freshness_status != 'stale'"""
        )
        row = connection.execute(
            """SELECT claim.id, claim.source_content_sha256, claim.review_status,
                      claim.is_current, claim.candidate_id,
                      candidate.content_sha256 AS candidate_content_sha256,
                      candidate.review_status AS candidate_review_status,
                      candidate.freshness_status AS candidate_freshness_status
               FROM cloud_resource_claims AS claim
               JOIN cloud_resource_candidates AS candidate ON candidate.id=claim.candidate_id
               WHERE claim.id=? AND claim.candidate_id=?""",
            (claim_id, candidate_id),
        ).fetchone()
        if row is None:
            raise CloudResourceNotFoundError(f"Claim {claim_id} for candidate {candidate_id} does not exist.")
        if (row["is_current"] != 1
            or row["source_content_sha256"] != expected_source_content_sha256
            or row["candidate_content_sha256"] != expected_source_content_sha256):
            raise CloudResourceConflictError("Claim evidence changed; refresh the candidate before reviewing.")
        if row["candidate_freshness_status"] != "fresh":
            raise CloudResourceConflictError("Candidate evidence is stale; run discovery again before reviewing claims.")
        if review_status == "accepted" and row["candidate_review_status"] != "approved":
            raise CloudResourceConflictError("Review and approve the candidate source before accepting an extracted claim.")
        cursor = connection.execute(
            """UPDATE cloud_resource_claims
               SET review_status=?, reviewed_at=CURRENT_TIMESTAMP
               WHERE id=? AND candidate_id=? AND is_current=1 AND source_content_sha256=?""",
            (review_status, claim_id, candidate_id, expected_source_content_sha256),
        )
        if cursor.rowcount != 1:
            raise CloudResourceConflictError("Claim changed during review; reload and try again.")
        updated = connection.execute(
            """SELECT id, source_content_sha256, claim_type, value_json, unit,
                      evidence_quote, adapter_id, review_status, is_current, extracted_at, reviewed_at
               FROM cloud_resource_claims WHERE id=?""", (claim_id,)
        ).fetchone()
        connection.commit()
    item = dict(updated)
    item["value"] = json.loads(item.pop("value_json"))
    return item

def list_candidates(
    *,
    limit: int = 100,
    source_identity: Any | None = None,
) -> list[dict[str, Any]]:
    """Return bounded, evidence-screened candidates; source identity is an optional Host port."""
    from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
    from ..domain.candidate_extraction import (
        resource_signals, has_cloud_compute_relevance,
        RECOGNIZED_PROVIDER_DOMAIN_ROOTS, OFFICIAL_REFERENCE_PATH_MARKERS,
        is_recognized_provider_domain, candidate_source_classification,
        candidate_source_rank,
    )
    from ..domain.cloud_resource_policy import assess_candidate

    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
        raise ValueError("limit must be between 1 and 500.")
    _initialize_store()
    with closing(_connect()) as connection:
        connection.execute(
            """UPDATE cloud_resource_candidates
               SET freshness_status='stale', availability_status='unknown',
                   updated_at=CURRENT_TIMESTAMP
               WHERE last_seen_at < datetime('now', '-30 days')
                 AND freshness_status != 'stale'"""
        )
        domain_conditions = []
        domain_params: list[str] = []
        for root in RECOGNIZED_PROVIDER_DOMAIN_ROOTS:
            domain_conditions.append("(lower(provider_domain)=? OR lower(provider_domain) LIKE ?)")
            domain_params.extend((root, f"%.{root}"))
        domain_clause = " OR ".join(domain_conditions)
        path_clause = " OR ".join(
            "lower(source_url) LIKE ?" for _ in OFFICIAL_REFERENCE_PATH_MARKERS
        )
        path_params = [f"%{marker.casefold()}%" for marker in OFFICIAL_REFERENCE_PATH_MARKERS]
        scan_limit = min(5000, max(limit * 20, 200))
        rows = connection.execute(
            f"""SELECT * FROM cloud_resource_candidates
                ORDER BY CASE WHEN ({domain_clause}) THEN
                    CASE WHEN ({path_clause}) THEN 0 ELSE 1 END ELSE 2 END ASC,
                    last_seen_at DESC, id DESC LIMIT ?""",
            (*domain_params, *path_params, scan_limit),
        ).fetchall()
        def identity(url: str) -> str:
            if source_identity is not None:
                return str(source_identity(url))
            parsed = urlsplit(url)
            host = (parsed.hostname or "").lower()
            if host.startswith("www."):
                host = host[4:]
            query = [
                (key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                if not key.lower().startswith("utm_")
                and key.lower() not in {"gclid", "fbclid", "ref", "source"}
            ]
            return urlunsplit((parsed.scheme.lower(), host, parsed.path.rstrip("/") or "/", urlencode(query), ""))

        eligible: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in rows:
            item = _serialize_candidate(row)
            signals = resource_signals(str(item.get("title") or ""), str(item.get("evidence_excerpt") or ""))
            if not has_cloud_compute_relevance(signals):
                continue
            item["resource_signals"] = signals
            source_key = identity(str(item["source_url"]))
            if source_key in seen:
                continue
            seen.add(source_key)
            parsed_host = urlsplit(str(item.get("source_url") or "")).hostname
            item["source_authority"] = (
                "recognized_official_domain" if is_recognized_provider_domain(parsed_host)
                else "unverified_domain"
            )
            item["source_classification"] = candidate_source_classification(item)
            eligible.append(item)
        eligible.sort(
            key=lambda item: (str(item.get("last_seen_at") or ""), int(item.get("id") or 0)),
            reverse=True,
        )
        eligible.sort(key=candidate_source_rank)
        results = eligible[:limit]
        for item in results:
            claims = connection.execute(
                """SELECT id, source_content_sha256, claim_type, value_json, unit,
                          evidence_quote, adapter_id, review_status, is_current, extracted_at,
                          reviewed_at
                   FROM cloud_resource_claims WHERE candidate_id=? AND is_current=1
                   ORDER BY claim_type, id""",
                (item["id"],),
            ).fetchall()
            item["observed_claims"] = []
            for claim in claims:
                value = dict(claim)
                value["value"] = json.loads(value.pop("value_json"))
                item["observed_claims"].append(value)
            item["eligibility_assessment"] = assess_candidate(item, item["observed_claims"])
        connection.commit()
    return results



def add_manual_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    from ..domain.candidate_extraction import candidate_source_classification, is_recognized_provider_domain
    from ..cloud_resource_policy import assess_candidate

    from ..domain.candidate_extraction import normalize_source_url, CandidateExtractionError

    required = {
        "source_url", "provider_domain", "title", "content_sha256",
        "resource_signals_json", "evidence_excerpt",
    }
    if not isinstance(candidate, dict) or not required.issubset(candidate):
        raise CloudResourceError("Manual candidate record is incomplete.")
    source_url, domain = normalize_source_url(candidate["source_url"])
    if (
        source_url != candidate["source_url"]
        or domain != candidate["provider_domain"]
        or not isinstance(candidate["title"], str)
        or not candidate["title"].strip()
        or len(candidate["title"]) > 300
        or not isinstance(candidate["evidence_excerpt"], str)
        or len(candidate["evidence_excerpt"]) > 600
        or not isinstance(candidate["content_sha256"], str)
        or not re.fullmatch(r"[0-9a-f]{64}", candidate["content_sha256"])
    ):
        raise CloudResourceError("Manual candidate fields do not satisfy the module contract.")
    try:
        signals = json.loads(candidate["resource_signals_json"])
    except (TypeError, json.JSONDecodeError) as exc:
        raise CloudResourceError("Manual candidate resource signals are invalid.") from exc
    if not isinstance(signals, list) or any(not isinstance(item, str) for item in signals):
        raise CloudResourceError("Manual candidate resource signals must be a string array.")
    _initialize_store()
    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT id FROM cloud_resource_candidates WHERE source_url=?",
            (candidate["source_url"],),
        ).fetchone()
        if existing is not None:
            raise CloudResourceConflictError(
                f"A resource with this source URL already exists (ID {existing['id']})."
            )
        cursor = connection.execute(
            """INSERT INTO cloud_resource_candidates(
                   source_url, provider_domain, title, content_sha256,
                   resource_signals_json, evidence_excerpt, discovery_query
               ) VALUES (?, ?, ?, ?, ?, ?, 'manual_user_entry')""",
            tuple(candidate[key] for key in (
                "source_url", "provider_domain", "title", "content_sha256",
                "resource_signals_json", "evidence_excerpt",
            )),
        )
        row = connection.execute(
            "SELECT * FROM cloud_resource_candidates WHERE id=?", (int(cursor.lastrowid),)
        ).fetchone()
        connection.commit()
    item = _serialize_candidate(row)
    item["source_authority"] = (
        "recognized_official_domain"
        if is_recognized_provider_domain(item["provider_domain"])
        else "unverified_domain"
    )
    item["source_classification"] = candidate_source_classification(item)
    item["observed_claims"] = []
    item["eligibility_assessment"] = assess_candidate(item, [])
    return item


def delete_candidate(candidate_id: int) -> dict[str, Any]:
    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise CloudResourceError("Candidate ID must be a positive integer.")
    _initialize_store()
    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT id, title, source_url FROM cloud_resource_candidates WHERE id=?",
            (candidate_id,),
        ).fetchone()
        if row is None:
            raise CloudResourceNotFoundError(f"Cloud resource candidate {candidate_id} does not exist.")
        references = connection.execute(
            "SELECT COUNT(*) AS count FROM cloud_resource_selection_decisions WHERE candidate_id=?",
            (candidate_id,),
        ).fetchone()
        if references and int(references["count"]) > 0:
            raise CloudResourceConflictError(
                "This resource is referenced by saved selection-plan history; keep it for auditability."
            )
        connection.execute("DELETE FROM cloud_resource_candidates WHERE id=?", (candidate_id,))
        connection.commit()
    return {"id": int(row["id"]), "title": str(row["title"]), "source_url": str(row["source_url"])}


def create_discovery_run(
    connection: Any,
    *,
    task_id: int | None = None,
    worker_id: str | None = None,
    lease_epoch: int | None = None,
) -> int:
    cursor = connection.execute(
        """INSERT INTO cloud_resource_discovery_runs(
               status, task_id, task_worker_id, task_lease_epoch
           ) VALUES ('running', ?, ?, ?)""",
        (task_id, worker_id, lease_epoch),
    )
    return int(cursor.lastrowid)


def update_discovery_run(
    connection: Any,
    run_id: int,
    *,
    status: str,
    queries_attempted: int,
    sources_seen: int,
    candidates_upserted: int,
    query_results: list[dict[str, Any]],
    error_summary: str | None,
) -> None:
    if isinstance(run_id, bool) or not isinstance(run_id, int) or run_id < 1:
        raise ValueError("run_id must be a positive integer.")
    if status not in {"running", "completed", "partial", "failed"}:
        raise ValueError("Discovery run status is invalid.")
    connection.execute(
        """UPDATE cloud_resource_discovery_runs
           SET finished_at=CURRENT_TIMESTAMP, status=?, queries_attempted=?,
               sources_seen=?, candidates_upserted=?, query_results_json=?,
               error_summary=? WHERE id=?""",
        (
            status, queries_attempted, sources_seen, candidates_upserted,
            json.dumps(query_results, ensure_ascii=False, separators=(",", ":")),
            error_summary[:1000] if error_summary else None, run_id,
        ),
    )


def latest_discovery_run() -> dict[str, Any] | None:
    _initialize_store()
    with closing(_connect()) as connection:
        row = connection.execute(
            "SELECT * FROM cloud_resource_discovery_runs ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return None
    item = dict(row)
    item["query_results"] = json.loads(item.pop("query_results_json"))
    return item

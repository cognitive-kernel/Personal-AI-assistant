"""Autonomous discovery of public cloud-compute options.

Discovery records evidence only. Public pages are untrusted input; no account
creation, credential submission, quota bypass, code execution, or provisioning
is performed by this module.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

from types import SimpleNamespace

from ..adapters.cloud_provider_adapters import extract_resource_claims
from ..domain.cloud_resource_policy import assess_candidate
from ..infrastructure import database as cloud_resources_database
from ..infrastructure import schema as cloud_resources_schema
from ..domain.errors import CloudResourceError, CloudResourceNotFoundError, CloudResourceConflictError
from ..infrastructure import repository as cloud_resources_repository
from .service import CloudResourcesService
from ..domain import candidate_extraction as _candidate_extraction
from ..domain.candidate_extraction import (
    normalize_source_url as _module_normalize_source_url,
    is_recognized_provider_domain as _is_recognized_provider_domain,
    candidate_source_classification as _candidate_source_classification,
    candidate_source_rank as _candidate_source_rank,
)

# Optional host integrations are injected through this public runtime contract.
# Importing this package never imports app/, Host, Task Runtime or Cloud Quota.
class _RuntimeNotConfigured(RuntimeError):
    pass


def _runtime_unavailable(*args: Any, **kwargs: Any) -> Any:
    raise CloudResourceError(
        "Cloud Resources runtime adapter is not configured; inject the required external ports."
    )


defaults: Any | None = None
task_manager: Any = SimpleNamespace(
    TaskManagerError=_RuntimeNotConfigured,
    _timestamp=_runtime_unavailable,
    get_task=_runtime_unavailable,
    create_task=_runtime_unavailable,
    get_task_by_dedupe_key=_runtime_unavailable,
)
web_sources: Any = SimpleNamespace(
    SourceDocument=object,
    discover_sources=_runtime_unavailable,
    fetch_public_document=_runtime_unavailable,
    result_url_identity=lambda url: _module_normalize_source_url(url)[0],
)


class _CloudQuotaRuntimeNotConfigured(RuntimeError):
    pass


_cloud_quota: Any = SimpleNamespace(
    KAGGLE_PROVIDER_ID="kaggle",
    KAGGLE_QUOTA_CONSENT_VERSION="kaggle-quota-readonly-v1",
    OCI_PROVIDER_ID="oracle_cloud",
    OCI_LIMIT_CONSENT_VERSION="oci-readonly-limits-v1",
    CloudQuotaStoreError=_CloudQuotaRuntimeNotConfigured,
    import_legacy_cloud_resources=_runtime_unavailable,
    get_provider_consent=_runtime_unavailable,
    record_provider_consent=_runtime_unavailable,
    list_provider_consent_events=_runtime_unavailable,
    save_provider_quota_snapshot=_runtime_unavailable,
    list_provider_quota_snapshots=_runtime_unavailable,
    get_oci_limit_consent=_runtime_unavailable,
    record_oci_limit_consent=_runtime_unavailable,
    list_oci_limit_consent_events=_runtime_unavailable,
    save_oci_limit_snapshot=_runtime_unavailable,
    list_oci_limit_snapshots=_runtime_unavailable,
)
TaskInterrupted = _RuntimeNotConfigured
_runtime_configured = False


def configure_runtime(
    *,
    defaults_provider: Any,
    task_manager_provider: Any,
    web_sources_provider: Any,
    task_interrupted_error: type[BaseException],
    cloud_quota_provider: Any,
) -> None:
    """Inject optional Host services through stable ports; never import their implementations."""
    required = (
        (defaults_provider, ("cloud_resources_db_path",)),
        (task_manager_provider, (
            "TaskManagerError", "_timestamp", "get_task", "create_task",
            "get_task_by_dedupe_key",
        )),
        (web_sources_provider, (
            "SourceDocument", "discover_sources", "fetch_public_document",
            "result_url_identity",
        )),
        (cloud_quota_provider, (
            "CloudQuotaStoreError", "KAGGLE_PROVIDER_ID",
            "KAGGLE_QUOTA_CONSENT_VERSION", "OCI_PROVIDER_ID",
            "OCI_LIMIT_CONSENT_VERSION", "import_legacy_cloud_resources",
            "get_provider_consent", "record_provider_consent",
            "list_provider_consent_events", "save_provider_quota_snapshot",
            "list_provider_quota_snapshots", "get_oci_limit_consent",
            "record_oci_limit_consent", "list_oci_limit_consent_events",
            "save_oci_limit_snapshot", "list_oci_limit_snapshots",
        )),
    )
    for provider, attributes in required:
        if any(not hasattr(provider, attribute) for attribute in attributes):
            raise TypeError("Cloud Resources runtime provider is incomplete.")
    if not isinstance(task_interrupted_error, type) or not issubclass(
        task_interrupted_error, BaseException
    ):
        raise TypeError("task_interrupted_error must be an exception type.")

    global defaults, task_manager, web_sources, TaskInterrupted
    global _cloud_quota, _runtime_configured, _cloud_resources_service
    defaults = defaults_provider
    task_manager = task_manager_provider
    web_sources = web_sources_provider
    TaskInterrupted = task_interrupted_error
    _cloud_quota = cloud_quota_provider
    cloud_resources_database.configure_database_path(
        lambda: defaults.cloud_resources_db_path
    )
    _cloud_resources_service = CloudResourcesService(
        enqueue_discovery_task=lambda **kwargs: enqueue_discovery_task(**kwargs),
        source_identity=web_sources.result_url_identity,
    )
    _runtime_configured = True


def _is_source_document(value: Any) -> bool:
    expected = getattr(web_sources, "SourceDocument", None)
    if isinstance(expected, type) and expected is not object:
        return isinstance(value, expected)
    return all(hasattr(value, attribute) for attribute in ("url", "title", "text"))


def _source_identity(url: str) -> str:
    identity = getattr(web_sources, "result_url_identity", None)
    if callable(identity):
        return identity(url)
    return _module_normalize_source_url(url)[0]



def _normalize_source_url(url: str) -> tuple[str, str]:
    try:
        return _module_normalize_source_url(url)
    except ValueError as exc:
        raise CloudResourceError("Cloud resource source URL is invalid.") from exc


_cloud_resources_service = CloudResourcesService(
    enqueue_discovery_task=lambda **kwargs: enqueue_discovery_task(**kwargs),
    source_identity=None,
)

CLOUD_DISCOVERY_TASK_TYPE = "cloud.discover_resources"
MAX_RESULTS_PER_QUERY = 5
MAX_CANDIDATES_PER_RUN = 25
MAX_EVIDENCE_EXCERPT = 600

DISCOVERY_QUERIES = (
    "free cloud hosting compute resources free plan quotas official",
    "official free cloud GPU compute notebook free tier terms",
    "official free cloud CPU virtual machine compute credits free tier",
    "official always free cloud virtual machine monthly compute quota",
    "official free developer sandbox container compute limits",
)

# Used only when general search returns no relevant compute-resource evidence.
# These are public provider/product documentation pages, not proof of account
# eligibility, live capacity, or permission to execute remote work.
OFFICIAL_REFERENCE_SOURCES = (
    (
        "https://research.google.com/colaboratory/faq.html",
        "Google Colaboratory FAQ",
    ),
    (
        "https://www.oracle.com/cloud/free/faq/",
        "Oracle Cloud Free Tier FAQ",
    ),
    (
        "https://docs.github.com/en/billing/concepts/product-billing/github-codespaces",
        "GitHub Codespaces billing and included usage",
    ),
)


def _connect() -> sqlite3.Connection:
    return cloud_resources_database.connect()


@contextmanager
def _task_mutation_guard(
    task_context: Any | None,
    expected_task_type: str | None,
    expected_payload: dict[str, Any] | None,
):
    """Hold the legacy Task Runtime transaction while mutating the private Cloud DB."""
    if task_context is None:
        if expected_task_type is not None or expected_payload is not None:
            raise CloudResourceError("Cloud discovery task ownership contract is incomplete.")
        yield None
        return
    if expected_task_type is None or expected_payload is None:
        raise CloudResourceError("Cloud discovery task ownership contract is incomplete.")
    mutation_guard = getattr(task_context, "mutation_guard", None)
    if not callable(mutation_guard):
        raise CloudResourceError("Task Runtime must provide the mutation_guard protocol.")
    with mutation_guard(
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    ) as assert_current:
        if not callable(assert_current):
            raise CloudResourceError("Task Runtime mutation_guard did not provide an ownership assertion.")
        assert_current()
        yield assert_current
        assert_current()


def _assert_task_ownership(
    assert_current: Callable[[], None] | None,
    task_context: Any | None,
    expected_task_type: str | None,
    expected_payload: dict[str, Any] | None,
) -> None:
    if task_context is not None:
        if not callable(assert_current):
            raise CloudResourceError("Cloud discovery task ownership assertion is unavailable.")
        assert_current()


def _import_legacy_cloud_quota_data() -> dict[str, int]:
    """Copy legacy quota rows to their owner before Cloud Resources drops old tables."""
    if not _runtime_configured or defaults is None:
        return {}
    source = Path(defaults.cloud_resources_db_path).expanduser().resolve()
    if not source.is_file():
        return {}
    source_uri = source.as_uri() + "?mode=ro"
    quota_tables = {
        "provider_access_consents",
        "provider_access_consent_events",
        "provider_quota_snapshots",
        "oci_limit_access_consents",
        "oci_limit_consent_events",
        "oci_limit_snapshots",
    }
    with closing(sqlite3.connect(source_uri, uri=True, timeout=10)) as connection:
        existing = {
            str(row[0])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    if not existing.intersection(quota_tables):
        return {}
    # Import is idempotent and verifies every copied row against the destination.
    # The source tables are retained until the following Cloud Resources migration
    # commits, so a failed migration can be retried without losing legacy data.
    return _cloud_quota.import_legacy_cloud_resources(str(source))


def initialize_store() -> int:
    """Import legacy quota state, then initialize the private Cloud Resources schema."""
    _import_legacy_cloud_quota_data()
    cloud_resources_database.initialize_store(cloud_resources_schema.MIGRATIONS)
    return max(migration.version for migration in cloud_resources_schema.MIGRATIONS)


def _settle_cooperative_discovery_interruption(task_context: Any) -> None:
    """Finish a requested pause/cancel only while the original lease is still current."""
    task = task_manager.get_task(task_context.task_id)
    if task is None or int(task["lease_epoch"]) != int(task_context.lease_epoch):
        raise task_manager.TaskManagerError(
            "Cloud discovery interruption no longer belongs to this worker lease."
        )
    if task["status"] in {"pause_requested", "cancel_requested"}:
        if (
            task.get("lease_owner") != task_context.worker_id
            or not task.get("lease_expires_at")
            or task["lease_expires_at"] <= task_manager._timestamp()
        ):
            raise task_manager.TaskManagerError(
                "Cloud discovery interruption cannot settle an expired or reclaimed lease."
            )
        try:
            task_context.checkpoint({"phase": "cloud_discovery_interrupted"})
        except TaskInterrupted:
            pass
        task = task_manager.get_task(task_context.task_id)
    if (
        task is None
        or int(task["lease_epoch"]) != int(task_context.lease_epoch)
        or task["status"] not in {"paused", "cancelled"}
        or task.get("lease_owner") is not None
        or task.get("lease_expires_at") is not None
    ):
        raise task_manager.TaskManagerError(
            "Cloud discovery interruption was not durably settled by the task manager."
        )


def _reconcile_abandoned_discovery_runs() -> int:
    """Close runs whose recorded task lease is no longer authoritative.

    Task state is read through the Task Runtime API; Cloud Resources never opens
    or queries the Task Runtime database directly.
    """
    if not _runtime_configured:
        return 0
    with closing(_connect()) as connection:
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            """SELECT id, task_id, task_worker_id, task_lease_epoch
               FROM cloud_resource_discovery_runs
               WHERE status='running' AND task_id IS NOT NULL
                 AND task_worker_id IS NOT NULL AND task_lease_epoch IS NOT NULL"""
        ).fetchall()
        now = task_manager._timestamp()
        abandoned: list[int] = []
        for run in rows:
            task = task_manager.get_task(int(run["task_id"]))
            if (
                task is None
                or int(task["lease_epoch"]) != int(run["task_lease_epoch"])
                or task["lease_owner"] != run["task_worker_id"]
                or task["status"] not in {"running", "pause_requested", "cancel_requested"}
                or task["lease_expires_at"] is None
                or task["lease_expires_at"] <= now
            ):
                abandoned.append(int(run["id"]))
        for run_id in abandoned:
            connection.execute(
                """UPDATE cloud_resource_discovery_runs
                   SET status='failed', finished_at=CURRENT_TIMESTAMP,
                       error_summary='discovery_abandoned:task_lease_lost'
                   WHERE id=? AND status='running'""",
                (run_id,),
            )
        connection.commit()
    return len(abandoned)


KAGGLE_PROVIDER_ID = _cloud_quota.KAGGLE_PROVIDER_ID
KAGGLE_QUOTA_CONSENT_VERSION = _cloud_quota.KAGGLE_QUOTA_CONSENT_VERSION


def _cloud_quota_call(function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    try:
        return function(*args, **kwargs)
    except _cloud_quota.CloudQuotaStoreError as exc:
        raise CloudResourceError(str(exc)) from exc


def get_provider_consent(provider_id: str = KAGGLE_PROVIDER_ID) -> dict[str, Any]:
    """Compatibility facade; Kaggle consent is owned by the cloud-quota module."""
    return _cloud_quota_call(_cloud_quota.get_provider_consent, provider_id)


def record_provider_consent(
    *, enabled: bool, user_consent: bool, executable_path: str = "",
    provider_id: str = KAGGLE_PROVIDER_ID,
) -> dict[str, Any]:
    return _cloud_quota_call(
        _cloud_quota.record_provider_consent,
        enabled=enabled, user_consent=user_consent,
        executable_path=executable_path, provider_id=provider_id,
    )


def list_provider_consent_events(
    provider_id: str = KAGGLE_PROVIDER_ID, *, limit: int = 20,
) -> list[dict[str, Any]]:
    return _cloud_quota_call(
        _cloud_quota.list_provider_consent_events, provider_id, limit=limit,
    )


def save_provider_quota_snapshot(
    snapshot: Any, provider_id: str = KAGGLE_PROVIDER_ID, *,
    expected_executable_path: str | None = None,
    expected_consented_at: str | None = None,
) -> list[dict[str, Any]]:
    return _cloud_quota_call(
        _cloud_quota.save_provider_quota_snapshot,
        snapshot, provider_id,
        expected_executable_path=expected_executable_path,
        expected_consented_at=expected_consented_at,
    )


def list_provider_quota_snapshots(
    provider_id: str = KAGGLE_PROVIDER_ID,
) -> list[dict[str, Any]]:
    return _cloud_quota_call(
        _cloud_quota.list_provider_quota_snapshots, provider_id,
    )


MAX_EVIDENCE_EXCERPT = _candidate_extraction.MAX_EVIDENCE_EXCERPT
_SPECIFIC_COMPUTE_SERVICE_PATTERNS = _candidate_extraction.SPECIFIC_COMPUTE_SERVICE_PATTERNS
_SPECIFIC_COMPUTE_OFFER_PATTERNS = _candidate_extraction.SPECIFIC_COMPUTE_OFFER_PATTERNS
_COMPUTE_EVIDENCE_SIGNALS = _candidate_extraction.COMPUTE_EVIDENCE_SIGNALS
_OFFER_EVIDENCE_SIGNALS = _candidate_extraction.OFFER_EVIDENCE_SIGNALS

def _normalize_source_url(url: str) -> tuple[str, str]:
    try:
        return _candidate_extraction.normalize_source_url(url)
    except _candidate_extraction.CandidateExtractionError as exc:
        raise CloudResourceError(str(exc)) from exc

_segment_matches_specific_compute_offer = _candidate_extraction.segment_matches_specific_compute_offer
_specific_compute_offer_segments = _candidate_extraction.specific_compute_offer_segments
_has_specific_compute_offer_evidence = _candidate_extraction.has_specific_compute_offer_evidence
_resource_signals = _candidate_extraction.resource_signals
_has_cloud_compute_relevance = _candidate_extraction.has_cloud_compute_relevance
_candidate_record = _candidate_extraction.candidate_record
def _update_run(
    run_id: int,
    *,
    status: str,
    queries_attempted: int,
    sources_seen: int,
    candidates_upserted: int,
    query_results: list[dict[str, Any]],
    error_summary: str | None,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> None:
    with _task_mutation_guard(
        task_context, expected_task_type, expected_payload
    ) as assert_current:
        with closing(_connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            cloud_resources_repository.update_discovery_run(
                connection,
                run_id,
                status=status,
                queries_attempted=queries_attempted,
                sources_seen=sources_seen,
                candidates_upserted=candidates_upserted,
                query_results=query_results,
                error_summary=error_summary,
            )
            _assert_task_ownership(
                assert_current, task_context, expected_task_type, expected_payload
            )
            connection.commit()


_SAFE_SEARCH_PROVIDER_NAMES = frozenset({"DuckDuckGo", "Bing", "Google"})
_SAFE_SEARCH_FAILURE_CODES = frozenset({
    "SourceFetchError",
    "challenge_page",
    "challenge_or_consent_page",
    "no_parseable_results",
})


def _safe_exception_type(exc: BaseException) -> str:
    """Return only a bounded exception class name, never its free-form message."""
    name = type(exc).__name__
    return name if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,79}", name) else "Exception"


def _safe_provider_diagnostics(value: Any) -> list[dict[str, Any]]:
    """Allowlist and bound provider diagnostics before they are persisted."""
    if not isinstance(value, list):
        return []
    safe_diagnostics: list[dict[str, Any]] = []
    for item in value[:3]:
        if not isinstance(item, dict):
            continue
        provider = item.get("provider")
        if not isinstance(provider, str) or provider not in _SAFE_SEARCH_PROVIDER_NAMES:
            continue
        safe_item: dict[str, Any] = {"provider": provider}
        attempts = item.get("attempts")
        if isinstance(attempts, list):
            safe_attempts: list[dict[str, Any]] = []
            for attempt in attempts[:8]:
                if not isinstance(attempt, dict):
                    continue
                safe_attempt: dict[str, Any] = {}
                if "variant" in attempt:
                    variant = attempt.get("variant")
                    safe_attempt["variant"] = (
                        variant if isinstance(variant, str)
                        and re.fullmatch(r"(?:primary|alternate_[1-3])", variant)
                        else "unknown"
                    )
                if "endpoint_variant" in attempt:
                    endpoint = attempt.get("endpoint_variant")
                    safe_attempt["endpoint_variant"] = (
                        endpoint if isinstance(endpoint, str)
                        and endpoint in {"html", "lite", "standard", "basic_html"}
                        else "unknown"
                    )
                for field in (
                    "parsed_result_count",
                    "accepted_result_count",
                    "unique_result_count",
                    "duplicate_result_count",
                ):
                    if field in attempt:
                        count = attempt.get(field)
                        safe_attempt[field] = (
                            min(count, 1_000_000)
                            if (
                                isinstance(count, int)
                                and not isinstance(count, bool)
                                and count >= 0
                            )
                            else 0
                        )
                if "error" in attempt:
                    error = attempt.get("error")
                    safe_attempt["error"] = (
                        error if isinstance(error, str) and error in _SAFE_SEARCH_FAILURE_CODES
                        else ("other_error" if error else None)
                    )
                safe_attempts.append(safe_attempt)
            safe_item["attempts"] = safe_attempts
        for field in (
            "parsed_result_count",
            "accepted_result_count",
            "unique_result_count",
            "duplicate_result_count",
        ):
            if field in item:
                count = item.get(field)
                safe_item[field] = (
                    min(count, 1_000_000)
                    if isinstance(count, int) and not isinstance(count, bool) and count >= 0
                    else 0
                )
        safe_diagnostics.append(safe_item)
    return safe_diagnostics


def _safe_provider_failure_summary(exc: BaseException) -> str:
    """Extract only allowlisted provider/error codes from structured diagnostics."""
    diagnostics = _safe_provider_diagnostics(getattr(exc, "provider_diagnostics", None))
    summaries: list[str] = []
    for item in diagnostics:
        for attempt in item.get("attempts", []):
            code = attempt.get("error")
            if isinstance(code, str) and code in _SAFE_SEARCH_FAILURE_CODES:
                summary = f"{item['provider']}:{code}"
                if summary not in summaries:
                    summaries.append(summary)
    return ", ".join(summaries)


def _safe_discovery_error(exc: BaseException) -> str:
    """Build a persistable error from type and allowlisted diagnostics only."""
    error_type = _safe_exception_type(exc)
    provider_summary = _safe_provider_failure_summary(exc)
    return f"{error_type}: {provider_summary}" if provider_summary else error_type


def discover_resources(
    *,
    discover_fn: Callable[..., list[web_sources.SourceDocument]] | None = None,
    checkpoint: Callable[[dict[str, Any]], Any] | None = None,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Search a bounded set of topics and persist source-backed candidates as unreviewed."""
    initialize_store()
    _reconcile_abandoned_discovery_runs()
    search = discover_fn or web_sources.discover_sources
    with _task_mutation_guard(
        task_context, expected_task_type, expected_payload
    ) as assert_current:
        with closing(_connect()) as connection:
            connection.execute("BEGIN IMMEDIATE")
            run_id = cloud_resources_repository.create_discovery_run(
                connection,
                task_id=task_context.task_id if task_context is not None else None,
                worker_id=task_context.worker_id if task_context is not None else None,
                lease_epoch=task_context.lease_epoch if task_context is not None else None,
            )
            _assert_task_ownership(
                assert_current, task_context, expected_task_type, expected_payload
            )
            connection.commit()

    query_results: list[dict[str, Any]] = []
    unique: dict[str, dict[str, Any]] = {}
    errors: list[str] = []
    queries_attempted = 0
    sources_seen = 0

    try:
        for index, query in enumerate(DISCOVERY_QUERIES):
            if checkpoint is not None:
                checkpoint({"phase": "cloud_discovery_query", "query_index": index})
            queries_attempted += 1
            try:
                documents = search(query, limit=MAX_RESULTS_PER_QUERY)
                if not isinstance(documents, list):
                    raise CloudResourceError("Source discovery returned an invalid result list.")
            except Exception as exc:
                safe_error = _safe_discovery_error(exc)
                errors.append(f"query_{index + 1}:{safe_error}")
                failed_query_result: dict[str, Any] = {
                    "query": query,
                    "result_count": 0,
                    "error": safe_error,
                }
                provider_diagnostics = _safe_provider_diagnostics(
                    getattr(exc, "provider_diagnostics", None)
                )
                if provider_diagnostics:
                    failed_query_result["provider_diagnostics"] = provider_diagnostics
                query_results.append(failed_query_result)
                continue

            query_result: dict[str, Any] = {
                "query": query,
                "result_count": len(documents),
                "error": None,
            }
            provider_diagnostics = _safe_provider_diagnostics(
                getattr(documents, "search_provider_diagnostics", None)
            )
            if provider_diagnostics:
                query_result["provider_diagnostics"] = provider_diagnostics
            sources_seen += len(documents)
            checked_documents = 0
            relevant_documents = 0
            irrelevant_documents = 0
            duplicate_candidates = 0
            skipped_due_to_candidate_cap = 0
            for document in documents:
                if not _is_source_document(document):
                    continue
                if len(unique) >= MAX_CANDIDATES_PER_RUN:
                    skipped_due_to_candidate_cap += 1
                    continue
                checked_documents += 1
                candidate = _candidate_record(document, query)
                if candidate is None:
                    irrelevant_documents += 1
                    continue
                relevant_documents += 1
                identity = _source_identity(candidate["source_url"])
                if identity in unique:
                    duplicate_candidates += 1
                    continue
                unique[identity] = candidate
            query_result["candidate_filter"] = {
                "documents_checked": checked_documents,
                "relevant_documents": relevant_documents,
                "rejected_as_irrelevant": irrelevant_documents,
                "duplicate_candidates_suppressed": duplicate_candidates,
                "not_checked_due_to_candidate_cap": skipped_due_to_candidate_cap,
            }
            query_results.append(query_result)

        # A public search engine can return technically valid but irrelevant
        # pages (for example lyrics pages for a cloud-compute query). Do not
        # persist those results. If none qualify, try a tiny set of official
        # references through the same URL/redirect/content safety checks.
        if not unique:
            if sources_seen:
                errors.append("search_results_filtered_as_irrelevant")
            fallback_query = "official_reference_fallback"
            queries_attempted += 1
            fallback_documents = 0
            fallback_relevant = 0
            fallback_irrelevant = 0
            fallback_duplicates = 0
            fallback_errors: list[str] = []
            for source_url, title_hint in OFFICIAL_REFERENCE_SOURCES:
                try:
                    document = web_sources.fetch_public_document(source_url, title_hint)
                except Exception as exc:
                    host = urlparse(source_url).hostname or "unknown"
                    fallback_errors.append(f"{host}:{_safe_exception_type(exc)}")
                    continue
                if not isinstance(document, web_sources.SourceDocument):
                    fallback_errors.append("invalid_source_document")
                    continue
                fallback_documents += 1
                sources_seen += 1
                candidate = _candidate_record(document, fallback_query)
                if candidate is None:
                    fallback_irrelevant += 1
                    continue
                fallback_relevant += 1
                identity = web_sources.result_url_identity(candidate["source_url"])
                if identity in unique:
                    fallback_duplicates += 1
                    continue
                unique[identity] = candidate
            query_results.append({
                "query": fallback_query,
                "result_count": fallback_documents,
                "error": "; ".join(fallback_errors)[:500] if fallback_errors else None,
                "candidate_filter": {
                    "documents_checked": fallback_documents,
                    "relevant_documents": fallback_relevant,
                    "rejected_as_irrelevant": fallback_irrelevant,
                    "duplicate_candidates_suppressed": fallback_duplicates,
                },
            })
            if fallback_errors:
                errors.append(
                    "official_reference_fallback:" + "; ".join(fallback_errors)
                )

        with _task_mutation_guard(
            task_context, expected_task_type, expected_payload
        ) as assert_current:
            with closing(_connect()) as connection:
                connection.execute("BEGIN IMMEDIATE")
                for candidate in unique.values():
                    previous = connection.execute(
                        "SELECT id, content_sha256 FROM cloud_resource_candidates WHERE source_url=?",
                        (candidate["source_url"],),
                    ).fetchone()
                    if previous is not None and previous["content_sha256"] != candidate["content_sha256"]:
                        connection.execute(
                            "UPDATE cloud_resource_claims SET is_current=0 WHERE candidate_id=?",
                            (previous["id"],),
                        )
                    connection.execute(
                        """INSERT INTO cloud_resource_candidates(
                               source_url, provider_domain, title, content_sha256,
                               resource_signals_json, evidence_excerpt, discovery_query
                           ) VALUES (?, ?, ?, ?, ?, ?, ?)
                           ON CONFLICT(source_url) DO UPDATE SET
                               provider_domain=excluded.provider_domain,
                               title=excluded.title,
                               content_sha256=excluded.content_sha256,
                               resource_signals_json=excluded.resource_signals_json,
                               evidence_excerpt=excluded.evidence_excerpt,
                               discovery_query=excluded.discovery_query,
                               review_status=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                   THEN cloud_resource_candidates.review_status ELSE 'unreviewed' END,
                               availability_status=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                    AND cloud_resource_candidates.freshness_status!='stale'
                                   THEN cloud_resource_candidates.availability_status ELSE 'unknown' END,
                               quota_json=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                   THEN cloud_resource_candidates.quota_json ELSE '{}' END,
                               terms_url=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                   THEN cloud_resource_candidates.terms_url ELSE NULL END,
                               reviewed_at=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                   THEN cloud_resource_candidates.reviewed_at ELSE NULL END,
                               reviewed_content_sha256=CASE
                                   WHEN cloud_resource_candidates.content_sha256=excluded.content_sha256
                                    AND cloud_resource_candidates.reviewed_content_sha256=cloud_resource_candidates.content_sha256
                                   THEN cloud_resource_candidates.reviewed_content_sha256 ELSE NULL END,
                               freshness_status='fresh',
                               last_seen_at=CURRENT_TIMESTAMP,
                               updated_at=CURRENT_TIMESTAMP""",
                        (
                            candidate["source_url"],
                            candidate["provider_domain"],
                            candidate["title"],
                            candidate["content_sha256"],
                            candidate["resource_signals_json"],
                            candidate["evidence_excerpt"],
                            candidate["discovery_query"],
                        ),
                    )
                    candidate_row = connection.execute(
                        "SELECT id FROM cloud_resource_candidates WHERE source_url=?",
                        (candidate["source_url"],),
                    ).fetchone()
                    candidate_id = int(candidate_row["id"])
                    claims = extract_resource_claims(
                        candidate["provider_domain"],
                        candidate["title"],
                        candidate["normalized_text"],
                        source_url=candidate["source_url"],
                    )
                    for claim in claims:
                        value_json = json.dumps(
                            claim.value,
                            ensure_ascii=False,
                            sort_keys=True,
                            allow_nan=False,
                            separators=(",", ":"),
                        )
                        connection.execute(
                            """INSERT INTO cloud_resource_claims(
                                   candidate_id, source_content_sha256, claim_type, value_json,
                                   unit, evidence_quote, adapter_id, is_current
                               ) VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                               ON CONFLICT(candidate_id, source_content_sha256, claim_type,
                                           value_json, evidence_quote)
                               DO UPDATE SET is_current=1""",
                            (
                                candidate_id,
                                candidate["content_sha256"],
                                claim.claim_type,
                                value_json,
                                claim.unit,
                                claim.evidence_quote,
                                claim.adapter_id,
                            ),
                        )
                _mark_stale_candidates(connection, max_age_days=30)
                _assert_task_ownership(
                    assert_current, task_context, expected_task_type, expected_payload
                )
                connection.commit()

        if errors and unique:
            status = "partial"
        elif unique:
            status = "completed"
        else:
            status = "failed"
            errors.append(
                "No relevant valid public HTTPS cloud-compute source documents were returned."
            )
    except Exception as exc:
        errors.append(f"discovery_aborted:{type(exc).__name__}")
        if isinstance(exc, TaskInterrupted):
            # Some interruption paths are raised by a write guard before checkpoint().
            # Settle those only while the original lease is still current; an already
            # settled or reclaimed task is handled by the exact epoch check below.
            if task_context is not None:
                _settle_cooperative_discovery_interruption(task_context)
                _reconcile_abandoned_discovery_runs()
            else:
                _update_run(
                    run_id,
                    status="failed",
                    queries_attempted=queries_attempted,
                    sources_seen=sources_seen,
                    candidates_upserted=0,
                    query_results=query_results,
                    error_summary="discovery_interrupted",
                )
            raise
        try:
            _update_run(
                run_id,
                status="partial" if unique else "failed",
                queries_attempted=queries_attempted,
                sources_seen=sources_seen,
                candidates_upserted=0,
                query_results=query_results,
                error_summary="; ".join(errors),
                task_context=task_context, expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )
        except task_manager.TaskManagerError:
            # A stale worker cannot settle its own run. The scheduler reconciler
            # will mark it failed from the durable task/epoch record.
            try:
                _reconcile_abandoned_discovery_runs()
            except Exception:
                pass
            raise
        raise

    try:
        _update_run(
            run_id,
            status=status,
            queries_attempted=queries_attempted,
            sources_seen=sources_seen,
            candidates_upserted=len(unique),
            query_results=query_results,
            error_summary="; ".join(errors) if errors else None,
            task_context=task_context, expected_task_type=expected_task_type,
            expected_payload=expected_payload,
        )
    except TaskInterrupted:
        # The finalization write guard can raise before TaskContext.checkpoint() settles a pause/cancel.
        # Settle only against the original live lease, then reconcile the run row.
        if task_context is not None:
            try:
                _settle_cooperative_discovery_interruption(task_context)
            finally:
                _reconcile_abandoned_discovery_runs()
        raise
    except task_manager.TaskManagerError:
        # Do not leave a run in "running" after its owner lease was reclaimed.
        if task_context is not None:
            _reconcile_abandoned_discovery_runs()
        raise
    return {
        "run_id": run_id,
        "status": status,
        "queries_attempted": queries_attempted,
        "sources_seen": sources_seen,
        "candidates_upserted": len(unique),
        "error_summary": "; ".join(errors) if errors else None,
    }


def _mark_stale_candidates(connection: sqlite3.Connection, *, max_age_days: int) -> int:
    if isinstance(max_age_days, bool) or not isinstance(max_age_days, int) or not 1 <= max_age_days <= 3650:
        raise ValueError("max_age_days must be between 1 and 3650.")
    cursor = connection.execute(
        """UPDATE cloud_resource_candidates
           SET freshness_status='stale', availability_status='unknown',
               updated_at=CURRENT_TIMESTAMP
           WHERE last_seen_at < datetime('now', ?)
             AND freshness_status != 'stale'""",
        (f"-{max_age_days} days",),
    )
    return max(0, int(cursor.rowcount))


def mark_stale_candidates(*, max_age_days: int = 30) -> int:
    """Mark old source observations stale and clear availability claims."""
    return cloud_resources_repository.mark_stale_candidates(max_age_days=max_age_days)


def list_candidates(*, limit: int = 100) -> list[dict[str, Any]]:
    return _cloud_resources_service.list_candidates(limit=limit)


def save_resource_selection_plan(plan: Any) -> dict[str, Any]:
    return _cloud_resources_service.save_resource_selection_plan(plan)


def get_resource_selection_plan(plan_id: int) -> dict[str, Any]:
    return _cloud_resources_service.get_resource_selection_plan(plan_id)


def list_resource_selection_plans(*, limit: int = 20) -> list[dict[str, Any]]:
    return _cloud_resources_service.list_resource_selection_plans(limit=limit)


def review_candidate(
    candidate_id: int,
    *,
    expected_content_sha256: str,
    review_status: str,
    availability_status: str = "unknown",
    quota: dict[str, Any] | None = None,
    terms_url: str | None = None,
) -> dict[str, Any]:
    return _cloud_resources_service.review_candidate(
        candidate_id,
        expected_content_sha256=expected_content_sha256,
        review_status=review_status,
        availability_status=availability_status,
        quota=quota,
        terms_url=terms_url,
    )


def review_claim(
    candidate_id: int,
    claim_id: int,
    *,
    expected_source_content_sha256: str,
    review_status: str,
) -> dict[str, Any]:
    return _cloud_resources_service.review_claim(
        candidate_id,
        claim_id,
        expected_source_content_sha256=expected_source_content_sha256,
        review_status=review_status,
    )


def latest_discovery_run() -> dict[str, Any] | None:
    _reconcile_abandoned_discovery_runs()
    return _cloud_resources_service.latest_discovery_run()



def _enqueue_with_key(
    key: str,
    *,
    trigger: str,
    scheduled_at: datetime,
) -> dict[str, Any]:
    return task_manager.create_task(
        CLOUD_DISCOVERY_TASK_TYPE,
        {"trigger": trigger},
        priority=-10,
        max_attempts=1,
        scheduled_at=scheduled_at,
        dedupe_key=key,
    )


def enqueue_discovery_task(*, manual: bool = False) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    if manual:
        key = "cloud-discovery-manual:" + now.strftime("%Y%m%dT%H%M%S%fZ")
        return _enqueue_with_key(key, trigger="manual", scheduled_at=now)
    key = f"cloud-discovery:{now.date().isoformat()}"
    return _enqueue_with_key(key, trigger="scheduled", scheduled_at=now)


def ensure_daily_discovery_scheduled() -> dict[str, Any]:
    """Idempotently ensure one discovery task exists for the current UTC day."""
    initialize_store()
    now = datetime.now(timezone.utc)
    day_key = f"cloud-discovery:{now.date().isoformat()}"
    existing = task_manager.get_task_by_dedupe_key(day_key)
    if existing is not None and existing["status"] not in {"failed", "cancelled"}:
        return existing
    if existing is None:
        return _enqueue_with_key(day_key, trigger="scheduled", scheduled_at=now)

    # If a queued run was explicitly cancelled before it could chain tomorrow's
    # task, allow one recovery run after the next application startup.
    recovery_key = f"{day_key}:recovery"
    recovery = task_manager.get_task_by_dedupe_key(recovery_key)
    if recovery is not None:
        return recovery
    return _enqueue_with_key(recovery_key, trigger="scheduled", scheduled_at=now)


def _schedule_next_daily_run(
    *,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], datetime]:
    next_run = datetime.now(timezone.utc) + timedelta(days=1)
    next_key = f"cloud-discovery:{next_run.date().isoformat()}"
    next_task = task_manager.create_task(
        CLOUD_DISCOVERY_TASK_TYPE,
        {"trigger": "scheduled"},
        priority=-10,
        max_attempts=1,
        scheduled_at=next_run,
        dedupe_key=next_key,
        task_context=task_context,
        expected_task_type=expected_task_type,
        expected_payload=expected_payload,
    )
    return next_task, next_run


def handle_discovery_task(
    payload: dict[str, Any],
    checkpoint_data: dict[str, Any] | None,
    context: Any,
) -> dict[str, Any]:
    """Run discovery under durable task controls and schedule the next daily pass."""
    try:
        report = discover_resources(
            checkpoint=context.checkpoint,
            task_context=context,
            expected_task_type=CLOUD_DISCOVERY_TASK_TYPE,
            expected_payload=payload,
        )
    except TaskInterrupted:
        # A cooperative pause/cancel has already been durably settled by the task
        # manager. Preserve the daily chain without pretending the released lease
        # still authorizes a child insert.
        _schedule_next_daily_run()
        raise
    except Exception:
        # A live owner may chain a follow-up only when the owner check and child
        # insert are atomic. A reclaimed/expired owner fails closed.
        try:
            _schedule_next_daily_run(
                task_context=context,
                expected_task_type=CLOUD_DISCOVERY_TASK_TYPE,
                expected_payload=payload,
            )
        except TaskInterrupted:
            _settle_cooperative_discovery_interruption(context)
            _schedule_next_daily_run()
            raise
        raise
    try:
        next_task, next_run = _schedule_next_daily_run(
            task_context=context,
            expected_task_type=CLOUD_DISCOVERY_TASK_TYPE,
            expected_payload=payload,
        )
    except TaskInterrupted:
        # A pause/cancel can arrive after discovery finishes but before the
        # atomic child insert. Settle it, then preserve the daily chain.
        _settle_cooperative_discovery_interruption(context)
        _schedule_next_daily_run()
        raise
    return {
        **report,
        "next_scheduled_task_id": next_task["id"],
        "next_scheduled_at": next_run.isoformat(),
    }



OCI_PROVIDER_ID = _cloud_quota.OCI_PROVIDER_ID
OCI_LIMIT_CONSENT_VERSION = _cloud_quota.OCI_LIMIT_CONSENT_VERSION


def get_oci_limit_consent() -> dict[str, Any]:
    return _cloud_quota_call(_cloud_quota.get_oci_limit_consent)


def record_oci_limit_consent(
    *, enabled: bool, user_consent: bool, executable_path: str = "",
    config_file: str = "", profile: str = "", region: str = "",
    compartment_id: str = "",
) -> dict[str, Any]:
    return _cloud_quota_call(
        _cloud_quota.record_oci_limit_consent,
        enabled=enabled, user_consent=user_consent,
        executable_path=executable_path, config_file=config_file,
        profile=profile, region=region, compartment_id=compartment_id,
    )


def list_oci_limit_consent_events(*, limit: int = 20) -> list[dict[str, Any]]:
    return _cloud_quota_call(_cloud_quota.list_oci_limit_consent_events, limit=limit)


def save_oci_limit_snapshot(
    snapshot: Any, *, expected_consent: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    return _cloud_quota_call(
        _cloud_quota.save_oci_limit_snapshot,
        snapshot, expected_consent=expected_consent,
    )


def list_oci_limit_snapshots() -> list[dict[str, Any]]:
    return _cloud_quota_call(_cloud_quota.list_oci_limit_snapshots)


def add_manual_candidate(*, source_url: str, title: str, description: str) -> dict[str, Any]:
    return _cloud_resources_service.add_manual_candidate(
        source_url=source_url, title=title, description=description
    )


def delete_candidate(candidate_id: int) -> dict[str, Any]:
    return _cloud_resources_service.delete_candidate(candidate_id)



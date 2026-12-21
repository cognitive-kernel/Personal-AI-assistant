"""Portable factual-verification HTTP routes with injected Host task and sandbox ports."""
from __future__ import annotations
from typing import Annotated
from fastapi import Path as ApiPath

import hashlib
import json
import os
import re
import sqlite3
from contextlib import nullcontext
from typing import Any
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from ..domain import factual_knowledge
from ..infrastructure import repository as knowledge_repository
from .task_execution import KnowledgeTaskExecutionRequest, KnowledgeTaskInterrupted, RemoteTaskContext


class FactualSourceReviewRequest(BaseModel):
    confirm: StrictBool
    source_supports_claim: StrictBool
    review_note: str = Field(min_length=20, max_length=1000)

    model_config = ConfigDict(extra="forbid")


class FactualSourceRefreshRequest(BaseModel):
    confirm: StrictBool

    model_config = ConfigDict(extra="forbid")


class FactualClaimTestRequest(BaseModel):
    confirm: StrictBool
    oracle_reviewed: StrictBool
    oracle_review_note: str = Field(min_length=20, max_length=1000)
    oracle_source_url: str = Field(min_length=9, max_length=2048)
    oracle_source_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    test_name: str = Field(min_length=1, max_length=300)
    source_code: str = Field(min_length=1, max_length=65536)
    timeout_seconds: StrictInt = Field(default=10, ge=1, le=120)
    max_output_bytes: StrictInt = Field(default=32768, ge=1, le=65536)
    priority: StrictInt = Field(default=0, ge=-100000, le=100000)

    model_config = ConfigDict(extra="forbid")



class FactualClaimReviewSource(BaseModel):
    url: str = Field(min_length=9, max_length=2048, pattern=r"^https://")
    title: str = Field(default="", max_length=250)
    content: str = Field(min_length=40, max_length=4000)

    model_config = ConfigDict(extra="forbid")


class FactualClaimReviewRequest(BaseModel):
    contract_version: StrictInt = 1
    question: str = Field(min_length=1, max_length=3000)
    answer: str = Field(min_length=1, max_length=10000)
    sources: list[FactualClaimReviewSource] = Field(min_length=1, max_length=8)
    model_override: str | None = Field(default=None, max_length=200)

    model_config = ConfigDict(extra="forbid")


class FactualKnowledgeRetrievalRequest(BaseModel):
    contract_version: StrictInt = 1
    query: str = Field(min_length=1, max_length=3000)
    domain: str = Field(min_length=1, max_length=100)
    environment_name: str = Field(min_length=1, max_length=100)
    environment_version: str = Field(min_length=1, max_length=100)

    model_config = ConfigDict(extra="forbid")


class FactualReviewedClaimSource(BaseModel):
    url: str = Field(min_length=9, max_length=2048, pattern=r"^https://")
    title: str = Field(default="", max_length=250)
    content: str = Field(min_length=40, max_length=2500)

    model_config = ConfigDict(extra="forbid")


class FactualReviewedClaimPersistence(BaseModel):
    claim: str = Field(min_length=1, max_length=1000)
    verdict: str = Field(default="insufficient_evidence", max_length=40)
    reason: str = Field(default="", max_length=1000)
    evidence_urls: list[str] = Field(default_factory=list, max_length=8)
    evidence_quotes: list[dict[str, Any]] = Field(default_factory=list, max_length=10)

    model_config = ConfigDict(extra="forbid")


class FactualTaskOwnership(BaseModel):
    task_id: StrictInt = Field(ge=1)
    worker_id: str = Field(min_length=1, max_length=200)
    lease_epoch: StrictInt = Field(ge=1)
    expected_task_type: str = Field(min_length=1, max_length=160)
    expected_payload: dict[str, Any]

    model_config = ConfigDict(extra="forbid")


class FactualReviewedClaimsPersistRequest(BaseModel):
    contract_version: StrictInt = 1
    topic: str = Field(min_length=1, max_length=300)
    environment_name: str = Field(pattern=r"^[a-z][a-z0-9_]{0,63}$")
    environment_version: str = Field(min_length=1, max_length=100)
    version_specificity: str = Field(min_length=1, max_length=40)
    reviewer: str = Field(default="unknown", max_length=120)
    sources: list[FactualReviewedClaimSource] = Field(min_length=1, max_length=3)
    claims: list[FactualReviewedClaimPersistence] = Field(default_factory=list, max_length=30)
    task: FactualTaskOwnership | None = None

    model_config = ConfigDict(extra="forbid")


class FactualMaintenanceRequest(BaseModel):
    contract_version: StrictInt = 1
    source_check_limit: StrictInt = Field(default=2, ge=1, le=10)
    extension_days: StrictInt = Field(default=30, ge=1, le=365)
    deadline_limit: StrictInt = Field(default=100, ge=1, le=500)

    model_config = ConfigDict(extra="forbid")


def create_factual_router(
    *,
    factual_source_checks: Any,
    factual_verification_tasks: Any,
    sandbox_consent: Any,
    sandbox_tasks: Any,
    task_manager: Any,
    active_claim_ids_provider: Any,
    get_settings: Any,
    require_client: Any,
    configured_provider: Any = None,
    reviewer_configured_provider: Any = None,
    claim_review_service: Any = None,
    fetch_document_provider: Any = None,
) -> APIRouter:
    """Create factual-verification endpoints without importing Host implementations."""
    ports = (
        factual_source_checks, factual_verification_tasks, sandbox_consent,
        sandbox_tasks, task_manager, active_claim_ids_provider, get_settings, require_client,
    )
    if any(port is None for port in ports) or not callable(active_claim_ids_provider) or not callable(get_settings) or not callable(require_client):
        raise ValueError("Factual-verification service and authentication ports are required.")

    router = APIRouter(
        prefix="/api/factual-knowledge",
        tags=["factual-knowledge"],
        dependencies=[Depends(require_client)],
    )

    def _configured(runner_language: str = "python") -> bool:
        try:
            handler = sandbox_tasks.handler_from_environment(allow_language_runners=True)
        except ValueError:
            return False
        if handler is None:
            return False
        if runner_language == "javascript":
            return bool(os.getenv("SANDBOX_NODE_IMAGE", "").strip())
        if runner_language == "rust":
            return bool(os.getenv("SANDBOX_RUST_IMAGE", "").strip())
        return runner_language in {"python", "sqlite"}


    def _reviewer_configured() -> bool:
        settings = get_settings()
        reviewer = str(settings.get("factual_review_ollama_model", "")).strip()
        generation_models = {
            str(settings.get(key, "")).strip()
            for key in ("ollama_model", "chat_ollama_model", "learning_ollama_model", "programming_ollama_model")
            if str(settings.get(key, "")).strip()
        }
        return bool(reviewer and reviewer not in generation_models)


    is_configured = configured_provider or _configured
    is_reviewer_configured = reviewer_configured_provider or _reviewer_configured



    @router.post("/v1/claim-review")
    def review_factual_claims(request: FactualClaimReviewRequest) -> dict[str, Any]:
        """Run the versioned source-constrained claim-review contract."""
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported claim-review contract version.")
        if not callable(claim_review_service):
            raise HTTPException(status_code=503, detail="Claim review capability is unavailable.")
        try:
            result = claim_review_service(
                request.question,
                request.answer,
                [source.model_dump() for source in request.sources],
                model_override=request.model_override,
            )
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Claim review capability is unavailable.") from exc
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("passed"), bool)
            or result.get("overall") not in {"supported", "contradicted", "insufficient_evidence"}
            or not isinstance(result.get("claims"), list)
            or len(result["claims"]) > 30
        ):
            raise HTTPException(status_code=502, detail="Claim review provider returned an invalid response.")
        return {"contract_version": 1, "result": result}


    @router.post("/v1/retrieval")
    def retrieve_verified_factual_knowledge(
        request: FactualKnowledgeRetrievalRequest,
    ) -> dict[str, Any]:
        """Return bounded eligible factual claims for one exact technical environment."""
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported factual-retrieval contract version.")
        if request.domain != request.environment_name:
            raise HTTPException(status_code=422, detail="Factual retrieval requires an exact environment scope.")
        try:
            with knowledge_repository.connection() as connection:
                claims = factual_knowledge.search_retrievable_claims(
                    connection,
                    request.query,
                    limit=3,
                    domain=request.domain,
                    environment_name=request.environment_name,
                    environment_version=request.environment_version,
                )
                eligible = factual_knowledge.list_retrievable_claims(
                    connection,
                    limit=500,
                    domain=request.domain,
                    environment_name=request.environment_name,
                    environment_version=request.environment_version,
                )
                eligible_by_id = {int(claim["id"]): claim for claim in eligible}
                relations_by_claim: dict[int, list[dict[str, Any]]] = {}
                for claim in claims:
                    claim_id = int(claim["id"])
                    edges = factual_knowledge.traverse_knowledge_relations(
                        connection, claim_id, max_depth=2, limit=12
                    )
                    relations_by_claim[claim_id] = [
                        {
                            "related_knowledge_id": int(edge["knowledge_id"]),
                            "relation_path": str(edge["relation_path"])[:500],
                            "depth": int(edge["depth"]),
                            "eligible_same_environment": (
                                int(edge["knowledge_id"]) in eligible_by_id
                                and edge["domain_name"] == request.domain
                                and edge["environment_name"] == request.environment_name
                                and edge["environment_version"] == request.environment_version
                            ),
                            "lifecycle_status": str(edge["lifecycle_status"])[:100],
                            "evidence_level": str(edge["evidence_level"])[:100],
                        }
                        for edge in edges[:12]
                    ]
            context: list[dict[str, Any]] = []
            for item in claims:
                sources = [
                    {
                        "url": str(source.get("source_ref", ""))[:1000],
                        "sha256": str(source.get("source_hash", ""))[:100],
                        "excerpt": str(source.get("excerpt", ""))[:1000],
                    }
                    for source in item.get("evidence", [])[:3]
                    if str(source.get("source_ref", "")).startswith("https://")
                    and source.get("source_hash")
                ]
                tests = [
                    {
                        "name": str(test.get("test_name", ""))[:200],
                        "environment": (
                            str(test.get("environment_name", "")) + " "
                            + str(test.get("environment_version", ""))
                        ).strip()[:100],
                        "result": str(test.get("result_summary", ""))[:500],
                    }
                    for test in item.get("passing_tests", [])[:3]
                ]
                if not sources or not tests:
                    continue
                context.append({
                    "id": int(item["id"]),
                    "claim": str(item.get("claim", ""))[:1000],
                    "evidence_level": str(item.get("evidence_level", "")),
                    "environment": (
                        str(item.get("environment_name", "")) + " "
                        + str(item.get("environment_version", ""))
                    ).strip()[:100],
                    "sources": sources,
                    "passing_tests": tests,
                    "relations": relations_by_claim.get(int(item["id"]), []),
                    "status": "eligible_verified_factual_knowledge",
                })
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual retrieval is unavailable.") from exc
        return {"contract_version": 1, "items": context}



    @router.post("/v1/maintenance")
    def maintain_factual_knowledge(request: FactualMaintenanceRequest) -> dict[str, Any]:
        """Run Knowledge-owned freshness maintenance without exposing its database to callers."""
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported factual-maintenance contract version.")
        source_checks = 0
        deadline_reviews = 0
        try:
            with knowledge_repository.connection() as connection:
                if callable(fetch_document_provider):
                    source_checks = factual_knowledge.reverify_due_sources(
                        connection,
                        limit=request.source_check_limit,
                        extension_days=request.extension_days,
                        fetch_document=fetch_document_provider,
                    )
                deadline_reviews = factual_knowledge.mark_due_claims_for_review(
                    connection, limit=request.deadline_limit
                )
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual maintenance is unavailable.") from exc
        return {
            "contract_version": 1,
            "source_checks": source_checks,
            "deadline_reviews": deadline_reviews,
            "source_revalidation_enabled": callable(fetch_document_provider),
        }

    @router.post("/v1/claims/persist-reviewed")
    def persist_reviewed_factual_claims(
        request: FactualReviewedClaimsPersistRequest,
    ) -> dict[str, Any]:
        """Persist reviewed claims in Knowledge under its own lease-fenced transaction."""
        if request.contract_version != 1:
            raise HTTPException(status_code=422, detail="Unsupported factual-persistence contract version.")
        if request.environment_name not in {"sql_server", "windows_server", "mikrotik_routeros", "vmware_esxi", "mysql", "sqlite", "rust", "javascript", "python", "docker", "linux", "cisco_networking", "android", "ios", "forex_metatrader"}:
            raise HTTPException(status_code=422, detail="Unsupported factual domain.")
        sources = {source.url: source for source in request.sources}
        official_domains = (
            "docs.python.org", "learn.microsoft.com", "dev.mysql.com", "sqlite.org",
            "doc.rust-lang.org", "rust-lang.org", "help.mikrotik.com", "mikrotik.com",
            "docs.vmware.com", "knowledge.broadcom.com", "developer.android.com",
            "developer.apple.com", "developer.mozilla.org", "docs.docker.com",
            "docs.kernel.org", "cisco.com", "metatrader5.com", "metatrader4.com",
        )
        persisted = 0
        task_context = None
        if request.task is not None:
            task_context = RemoteTaskContext(KnowledgeTaskExecutionRequest(
                contract_version=1,
                task_type=request.task.expected_task_type,
                task_id=request.task.task_id,
                worker_id=request.task.worker_id,
                lease_epoch=request.task.lease_epoch,
                payload=request.task.expected_payload,
            ))
        try:
            with knowledge_repository.connection() as connection:
                # The Knowledge transaction stays open through the final lease check.
                # A stale worker therefore rolls back its writes before commit.
                connection.execute("BEGIN IMMEDIATE")
                guard = (
                    task_context.mutation_guard(
                        expected_task_type=request.task.expected_task_type,
                        expected_payload=request.task.expected_payload,
                    )
                    if task_context is not None else nullcontext()
                )
                with guard:
                    for item in request.claims:
                        claim_text = item.claim.strip()
                        if not claim_text:
                            continue
                        knowledge_id = factual_knowledge.create_claim(
                            connection, claim_text,
                            environment_name=request.environment_name,
                            environment_version=request.environment_version,
                            scope={"topic": request.topic, "version_specificity": request.version_specificity},
                            risk_level="low",
                        )
                        persisted += 1
                        quotes_by_url: dict[str, str] = {}
                        for quote_item in item.evidence_quotes:
                            if not isinstance(quote_item, dict):
                                continue
                            quote_url = quote_item.get("url")
                            source = sources.get(quote_url) if isinstance(quote_url, str) else None
                            if source is None or quote_url not in item.evidence_urls:
                                continue
                            quote = quote_item.get("quote")
                            if not isinstance(quote, str) or not 20 <= len(quote.strip()) <= 1000:
                                continue
                            if re.sub(r"\\s+", " ", quote.strip()) not in re.sub(r"\\s+", " ", source.content).strip():
                                continue
                            quotes_by_url[quote_url] = quote.strip()
                        for url in item.evidence_urls:
                            source = sources.get(url)
                            quote = quotes_by_url.get(url)
                            if source is None or quote is None:
                                continue
                            host = (urlparse(url).hostname or "").lower().rstrip(".")
                            source_type = "official_docs" if any(host == domain or host.endswith("." + domain) for domain in official_domains) else "other"
                            source_hash = hashlib.sha256(source.content.encode("utf-8")).hexdigest()
                            factual_knowledge.add_evidence(
                                connection, knowledge_id,
                                source_type=source_type, source_ref=url, source_hash=source_hash,
                                excerpt=quote,
                                applicability={
                                    "topic": request.topic, "reviewer": request.reviewer[:120],
                                    "review_verdict": item.verdict,
                                    "review_reason": item.reason,
                                    "quote_match": "whitespace_normalized_exact_substring",
                                    "model_assisted_review_only": True, "independent_verification": False,
                                },
                            )
        except KnowledgeTaskInterrupted as exc:
            raise HTTPException(status_code=409, detail="Factual claim persistence task lease is no longer current.") from exc
        except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Reviewed factual claims could not be persisted.") from exc
        return {"contract_version": 1, "persisted_claim_count": persisted}

    @router.get("/test-history")
    def list_factual_test_history(
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        """Return bounded factual-test outcomes with hashes and current claim state."""
        try:
            with knowledge_repository.connection() as connection:
                rows = connection.execute(
                    """SELECT t.id AS test_id, t.knowledge_id, k.claim, k.domain_name,
                              t.test_kind, t.test_name, t.environment_name,
                              t.environment_version AS test_environment_version,
                              t.outcome, t.result_summary, t.command_hash, t.log_hash,
                              t.executed_at AS created_at, k.evidence_level, k.lifecycle_status,
                              k.environment_version AS current_environment_version
                       FROM factual_tests AS t
                       JOIN factual_knowledge AS k ON k.id=t.knowledge_id
                       ORDER BY t.id DESC
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
            return {"items": [dict(row) for row in rows], "count": len(rows), "limit": limit}
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual test history is unavailable.") from exc


    @router.post("/{knowledge_id}/run-test", status_code=status.HTTP_202_ACCEPTED)
    def queue_factual_claim_test(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        request: FactualClaimTestRequest,
    ) -> dict[str, Any]:
        if request.confirm is not True:
            raise HTTPException(status_code=422, detail="Explicit confirmation to execute this test harness is required.")
        if request.oracle_reviewed is not True:
            raise HTTPException(status_code=422, detail="Explicit attestation that the test matches an independent oracle is required.")
        try:
            candidate = factual_verification_tasks.get_verification_candidate(knowledge_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Factual claim not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        try:
            factual_verification_tasks.validate_domain_test_harness(
                request.source_code, candidate["runner_language"]
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        test_source_hash = hashlib.sha256(request.source_code.encode("utf-8")).hexdigest()

        try:
            consent = sandbox_consent.get_consent()
        except (OSError, RuntimeError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Sandbox consent storage is unavailable.") from exc
        if not consent["enabled"]:
            raise HTTPException(status_code=409, detail="Factual claim testing requires explicit current sandbox consent.")
        if not is_configured(candidate["runner_language"]):
            raise HTTPException(
                status_code=409,
                detail="Factual claim testing requires a configured digest-pinned Docker image for this runtime.",
            )
        if not is_reviewer_configured():
            raise HTTPException(status_code=409, detail="Configure a distinct factual-review Ollama model before queueing factual verification.")

        parsed_oracle_url = urlparse(request.oracle_source_url)
        if (
            parsed_oracle_url.scheme != "https"
            or not parsed_oracle_url.hostname
            or parsed_oracle_url.username is not None
            or parsed_oracle_url.password is not None
        ):
            raise HTTPException(status_code=422, detail="Oracle reference must be an absolute HTTPS URL without embedded credentials.")
        source_hash = hashlib.sha256(request.source_code.encode("utf-8")).hexdigest()
        try:
            with knowledge_repository.connection() as connection:
                candidate = factual_verification_tasks.get_verification_candidate(knowledge_id)
                oracle_review_id = factual_knowledge.record_oracle_review(
                    connection,
                    knowledge_id,
                    claim_hash=candidate["claim_hash"],
                    test_source_hash=source_hash,
                    oracle_source_url=request.oracle_source_url,
                    oracle_source_hash=request.oracle_source_hash,
                    review_note=request.oracle_review_note.strip(),
                )
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Oracle review audit could not be saved.") from exc
        payload = {
            "knowledge_id": knowledge_id,
            "oracle_reviewed": request.oracle_reviewed,
            "oracle_review_note": request.oracle_review_note.strip(),
            "oracle_review_id": oracle_review_id,
            "test_name": request.test_name.strip(),
            "source_code": request.source_code,
            "timeout_seconds": request.timeout_seconds,
            "max_output_bytes": request.max_output_bytes,
        }
        try:
            task = task_manager.create_task(
                factual_verification_tasks.FACTUAL_VERIFY_TASK_TYPE,
                payload,
                priority=request.priority,
                max_attempts=1,
                dedupe_key=f"factual-verify:{knowledge_id}:{source_hash}:{request.test_name.strip()}",
            )
        except (OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual claim test could not be queued.") from exc
        return {
            "task": task,
            "oracle_review_id": oracle_review_id,
            "message": "Factual claim test queued in the isolated sandbox. The independent-oracle attestation is audit-bound to this claim revision, test hash, HTTPS reference and reference hash; L2 promotion also requires a passing exact-version run.",
        }


    @router.get("/review-queue")
    def list_factual_source_review_queue(
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        """List bounded L0 claims with traceable sources awaiting explicit human review."""
        try:
            with knowledge_repository.connection() as connection:
                rows = connection.execute(
                    """SELECT k.id, k.claim, k.domain_name, k.environment_name,
                              k.environment_version, k.evidence_level, k.lifecycle_status,
                              k.risk_level, k.created_at
                       FROM factual_knowledge AS k
                       WHERE k.evidence_level='L0_raw'
                         AND k.lifecycle_status='unverified'
                         AND EXISTS (
                             SELECT 1 FROM factual_evidence AS e
                             WHERE e.knowledge_id=k.id
                         )
                       ORDER BY k.created_at, k.id
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
            with knowledge_repository.connection() as connection:
                items = []
                for row in rows:
                    item = dict(row)
                    evidence = connection.execute(
                        """SELECT source_type, source_ref, source_hash, excerpt, applicability_json
                           FROM factual_evidence WHERE knowledge_id=? ORDER BY id""",
                        (item["id"],),
                    ).fetchall()
                    item["evidence"] = [dict(source) for source in evidence]
                    items.append(item)
            return {"items": items, "count": len(items), "limit": limit}
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual source review queue is unavailable.") from exc


    @router.get("/source-refresh-queue")
    def list_factual_source_refresh_queue(
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        """List active claims with saved official HTTPS evidence due for freshness review."""
        try:
            items = factual_source_checks.list_refresh_queue(limit)
            return {"items": items, "count": len(items), "limit": limit}
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual source refresh queue is unavailable.") from exc


    @router.post("/{knowledge_id}/refresh-sources")
    def refresh_factual_claim_sources(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        request: FactualSourceRefreshRequest,
    ) -> dict[str, Any]:
        if request.confirm is not True:
            raise HTTPException(status_code=422, detail="Explicit confirmation to fetch saved source URLs is required.")
        try:
            return factual_source_checks.refresh_claim_sources(knowledge_id, confirm=True)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Factual claim not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual source revalidation could not be completed.") from exc


    @router.get("/{knowledge_id}/source-checks")
    def list_factual_claim_source_checks(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        try:
            items = factual_source_checks.list_source_checks(knowledge_id, limit)
            return {"knowledge_id": knowledge_id, "items": items, "count": len(items), "limit": limit}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Factual claim not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual source-check history is unavailable.") from exc


    @router.get("/test-queue")
    def list_factual_test_queue(
        limit: int = Query(default=50, ge=1, le=200),
    ) -> dict[str, Any]:
        """List sourced L1 claims for runtimes whose digest-pinned sandbox image is configured."""
        try:
            active_claim_ids = active_claim_ids_provider()
            if not isinstance(active_claim_ids, (set, frozenset, list, tuple)):
                raise TypeError("active_claim_ids_provider must return a collection of claim IDs.")
            active_claim_ids = {
                value for value in active_claim_ids
                if isinstance(value, int) and not isinstance(value, bool) and value > 0
            }
            with knowledge_repository.connection() as connection:
                rows = connection.execute(
                    """SELECT k.id, k.claim, k.domain_name, k.environment_name,
                              k.environment_version, k.evidence_level, k.lifecycle_status,
                              k.risk_level, k.updated_at
                       FROM factual_knowledge AS k
                       WHERE (
                           (k.domain_name IN ('python','sqlite') AND k.environment_name=k.domain_name)
                           OR (k.domain_name='javascript' AND k.environment_name IN ('javascript','node'))
                           OR (k.domain_name='node' AND k.environment_name='node')
                           OR (k.domain_name='rust' AND k.environment_name='rust')
                       )
                         AND k.evidence_level='L1_sourced'
                         AND k.lifecycle_status='active'
                         AND k.risk_level NOT IN ('high','critical')
                         AND EXISTS (
                             SELECT 1 FROM factual_evidence AS e
                             WHERE e.knowledge_id=k.id
                               AND e.source_type IN ('official_docs','source_code')
                               AND e.source_ref LIKE 'https://%'
                               AND length(trim(e.source_hash)) > 0
                         )
                         AND NOT EXISTS (
                             SELECT 1 FROM factual_tests AS t
                             WHERE t.knowledge_id=k.id
                               AND t.outcome='passed'
                               AND t.environment_name=k.environment_name
                               AND t.environment_version=k.environment_version
                         )
                       ORDER BY k.updated_at DESC, k.id DESC
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
                rows = [row for row in rows if int(row["id"]) not in active_claim_ids]
                items = []
                for row in rows:
                    item = dict(row)
                    runner_language = (
                        "javascript" if item["domain_name"] in {"javascript", "node"}
                        else "rust" if item["domain_name"] == "rust"
                        else item["environment_name"]
                    )
                    if not is_configured(runner_language):
                        continue
                    evidence = connection.execute(
                        """SELECT source_type, source_ref, source_hash, excerpt
                           FROM factual_evidence
                           WHERE knowledge_id=?
                             AND source_type IN ('official_docs','source_code')
                             AND source_ref LIKE 'https://%'
                             AND length(trim(source_hash)) > 0
                           ORDER BY id""",
                        (item["id"],),
                    ).fetchall()
                    item["evidence"] = [dict(source) for source in evidence]
                    items.append(item)
            return {"items": items, "count": len(items), "limit": limit}
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual test queue is unavailable.") from exc


    @router.post("/{knowledge_id}/approve-source")
    def approve_factual_source(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        request: FactualSourceReviewRequest,
    ) -> dict[str, Any]:
        """Record explicit local-human review before allowing L0 -> L1 source promotion."""
        if request.confirm is not True or request.source_supports_claim is not True:
            raise HTTPException(
                status_code=422,
                detail="Explicit confirmation that the listed source supports this exact claim is required.",
            )
        note = request.review_note.strip()
        if len(note) < 20:
            raise HTTPException(status_code=422, detail="A meaningful human review note is required.")

        try:
            with knowledge_repository.connection() as connection:
                row = connection.execute(
                    """SELECT id, claim, evidence_level, lifecycle_status, risk_level,
                              environment_name, environment_version
                       FROM factual_knowledge WHERE id=?""",
                    (knowledge_id,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=404, detail="Factual claim not found.")
                if row["evidence_level"] != "L0_raw" or row["lifecycle_status"] != "unverified":
                    raise HTTPException(status_code=409, detail="Only unreviewed L0 claims can be source-approved.")
                evidence = connection.execute(
                    """SELECT source_type, source_ref, source_hash
                       FROM factual_evidence WHERE knowledge_id=? ORDER BY id""",
                    (knowledge_id,),
                ).fetchall()
                eligible = []
                for source in evidence:
                    parsed = urlparse(source["source_ref"])
                    if (
                        source["source_type"] in {"official_docs", "source_code"}
                        and parsed.scheme == "https"
                        and bool(parsed.hostname)
                        and not parsed.username
                        and not parsed.password
                        and isinstance(source["source_hash"], str)
                        and source["source_hash"].strip()
                    ):
                        eligible.append(source)
                if not eligible:
                    raise HTTPException(
                        status_code=409,
                        detail="At least one traceable HTTPS official-documentation or source-code reference is required.",
                    )

                before_level = row["evidence_level"]
                before_status = row["lifecycle_status"]
                factual_knowledge.transition_evidence_level(connection, knowledge_id, "L1_sourced")
                after_status = "needs_review" if row["risk_level"] in {"high", "critical"} else "active"
                factual_knowledge.transition_lifecycle(connection, knowledge_id, after_status)
                source_hashes = sorted({source["source_hash"] for source in eligible})
                connection.execute(
                    """INSERT INTO factual_knowledge_manual_reviews(
                           knowledge_id, reviewer, action, evidence_level_before,
                           evidence_level_after, lifecycle_before, lifecycle_after,
                           source_hashes_json, review_note
                       ) VALUES (?, 'local_user', 'source_approved', ?, 'L1_sourced', ?, ?, ?, ?)""",
                    (
                        knowledge_id, before_level, before_status, after_status,
                        json.dumps(source_hashes, ensure_ascii=False, separators=(",", ":")), note,
                    ),
                )
            return {
                "knowledge_id": knowledge_id,
                "evidence_level": "L1_sourced",
                "lifecycle_status": after_status,
                "message": (
                    "Source review recorded. This is not proof from an independent test; "
                    "L2 promotion still requires a passing applicable test."
                ),
            }
        except HTTPException:
            raise
        except factual_knowledge.KnowledgePolicyError as exc:
            raise HTTPException(status_code=409, detail="Source review could not be applied under current knowledge policy.") from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Factual source review could not be saved.") from exc


    @router.post("/{knowledge_id}/reject-source")
    def reject_factual_source(
        knowledge_id: Annotated[int, ApiPath(ge=1)],
        request: FactualSourceReviewRequest,
    ) -> dict[str, Any]:
        """Quarantine a reviewed source/claim without asserting that the claim is false."""
        if request.confirm is not True or request.source_supports_claim is not False:
            raise HTTPException(
                status_code=422,
                detail="Explicit confirmation that the current evidence does not adequately support this claim is required.",
            )
        note = request.review_note.strip()
        if len(note) < 20:
            raise HTTPException(status_code=422, detail="A meaningful human review note is required.")

        try:
            with knowledge_repository.connection() as connection:
                row = connection.execute(
                    """SELECT id, evidence_level, lifecycle_status
                       FROM factual_knowledge WHERE id=?""",
                    (knowledge_id,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=404, detail="Factual claim not found.")
                if row["evidence_level"] != "L0_raw" or row["lifecycle_status"] != "unverified":
                    raise HTTPException(status_code=409, detail="Only unreviewed L0 claims can be source-rejected.")
                evidence = connection.execute(
                    """SELECT source_hash FROM factual_evidence
                       WHERE knowledge_id=? ORDER BY id""",
                    (knowledge_id,),
                ).fetchall()
                if not evidence:
                    raise HTTPException(status_code=409, detail="The claim has no evidence to review.")
                source_hashes = sorted({
                    str(item["source_hash"]).strip()
                    for item in evidence
                    if isinstance(item["source_hash"], str) and item["source_hash"].strip()
                })
                factual_knowledge.transition_lifecycle(connection, knowledge_id, "needs_review")
                connection.execute(
                    """INSERT INTO factual_knowledge_manual_reviews(
                           knowledge_id, reviewer, action, evidence_level_before,
                           evidence_level_after, lifecycle_before, lifecycle_after,
                           source_hashes_json, review_note
                       ) VALUES (?, 'local_user', 'source_rejected', ?, ?, ?, 'needs_review', ?, ?)""",
                    (
                        knowledge_id,
                        row["evidence_level"],
                        row["evidence_level"],
                        row["lifecycle_status"],
                        json.dumps(source_hashes, ensure_ascii=False, separators=(",", ":")),
                        note,
                    ),
                )
            return {
                "knowledge_id": knowledge_id,
                "evidence_level": "L0_raw",
                "lifecycle_status": "needs_review",
                "message": (
                    "Source review recorded. The claim remains unverified and is quarantined "
                    "from normal retrieval; this does not establish that the claim is false."
                ),
            }
        except HTTPException:
            raise
        except factual_knowledge.KnowledgePolicyError as exc:
            raise HTTPException(status_code=409, detail="Source rejection could not be applied under current knowledge policy.") from exc
        except (OSError, sqlite3.Error) as exc:
            raise HTTPException(status_code=503, detail="Source rejection could not be saved.") from exc

    # Expose selected service handlers for legacy Host adapters and deterministic tests.
    router.review_factual_claims = review_factual_claims
    router.retrieve_verified_factual_knowledge = retrieve_verified_factual_knowledge
    router.persist_reviewed_factual_claims = persist_reviewed_factual_claims
    router.list_factual_test_history = list_factual_test_history
    router.queue_factual_claim_test = queue_factual_claim_test
    router.list_factual_test_queue = list_factual_test_queue
    router.list_factual_source_review_queue = list_factual_source_review_queue
    router.approve_factual_source = approve_factual_source
    router.reject_factual_source = reject_factual_source
    router._configured = is_configured
    router._reviewer_configured = is_reviewer_configured
    return router

"""Durable task handlers for web, peer-AI, and controlled sandbox review of lesson candidates."""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any


LEARNING_REVIEW_TASK_TYPE = "learning.review_candidate"
_ALLOWED_KEYS = {"candidate_id", "query", "web_mode"}



class PermanentCandidateReviewError(RuntimeError):
    """A candidate review request or invariant failed permanently."""


class RetryableCandidateReviewError(RuntimeError):
    """A candidate review dependency failed transiently."""


def _create_managed_task(task_runtime: Any, task_type: str, payload: dict[str, Any], dedupe_key: str):
    task = task_runtime.create_managed_task(
        task_type,
        payload,
        dedupe_key=dedupe_key,
        priority=0,
        max_attempts=2,
    )
    return task if task is not None else {
        "id": None, "status": "unavailable", "task_type": task_type, "payload": payload
    }

def enqueue_candidate_review(
    candidate_id: int, *, content_sha256: str, query: str, web_mode: str = "search",
    request_id: str,
    task_runtime: Any,
) -> dict[str, Any]:
    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise ValueError("candidate_id must be a positive integer.")
    if not isinstance(content_sha256, str) or re.fullmatch(r"[0-9a-f]{64}", content_sha256) is None:
        raise ValueError("content_sha256 must be a lowercase SHA-256 digest.")
    if not isinstance(query, str) or not query.strip() or len(query) > 1000:
        raise ValueError("query must contain 1–1000 characters.")
    if web_mode not in {"search", "disabled"}:
        raise ValueError("web_mode must be search or disabled.")
    if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 100:
        raise ValueError("request_id is required and must be at most 100 characters.")
    payload = {
        "candidate_id": candidate_id,
        "query": query.strip(),
        "web_mode": web_mode,
    }
    dedupe_key = f"learning-candidate-review:{candidate_id}:{content_sha256}:{request_id.strip()}"
    return _create_managed_task(task_runtime, LEARNING_REVIEW_TASK_TYPE, payload, dedupe_key)


def handle_candidate_review(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
    *,
    channels: Any,
    sandbox: Any,
    sandbox_consent: Any,
    learning_candidate_experiences: Any,
    learning_candidate_channels: Any,
    learning_durable_budget: Any,
) -> dict[str, Any]:
    if not isinstance(payload, dict) or set(payload) - _ALLOWED_KEYS:
        raise PermanentCandidateReviewError("Candidate review task payload contains unsupported fields.")
    candidate_id = payload.get("candidate_id")
    query = payload.get("query")
    web_mode = payload.get("web_mode", "search")
    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise PermanentCandidateReviewError("candidate_id must be a positive integer.")
    if not isinstance(query, str) or not query.strip() or len(query) > 1000:
        raise PermanentCandidateReviewError("query must contain 1–1000 characters.")
    if web_mode not in {"search", "disabled"}:
        raise PermanentCandidateReviewError("web_mode must be search or disabled.")

    try:
        with channels.learning_connection() as connection:
            row = connection.execute(
                "SELECT content, content_sha256, topic, status, job_id FROM temporary_knowledge_candidates WHERE id=?",
                (candidate_id,),
            ).fetchone()
        if row is None:
            raise PermanentCandidateReviewError("Learning candidate not found.")
        content_hash = hashlib.sha256(str(row["content"]).encode("utf-8")).hexdigest()
        if content_hash != str(row["content_sha256"]):
            raise PermanentCandidateReviewError("Candidate content hash mismatch; review is blocked.")
        if row["status"] != "awaiting_test":
            raise PermanentCandidateReviewError("Only temporary candidates awaiting tests can be reviewed.")
    except PermanentCandidateReviewError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise RetryableCandidateReviewError("Candidate storage is temporarily unavailable.") from exc

    context.checkpoint({
        "phase": "candidate_review_started",
        "candidate_id": candidate_id,
        "content_sha256": content_hash,
        "web_mode": web_mode,
    })
    results: dict[str, Any] = {}
    channel_key = f"task:{context.task_id}:{content_hash[:16]}"

    def run_channel(channel: str, action) -> dict[str, Any]:
        try:
            reservation = learning_candidate_channels.reserve_channel_run(
                candidate_id, channel, channel_key, reclaim_running=True,
                task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except learning_candidate_channels.CandidateChannelStorageError as exc:
            raise RetryableCandidateReviewError("Candidate channel ledger is temporarily unavailable.") from exc
        except ValueError as exc:
            raise PermanentCandidateReviewError("Candidate channel ledger rejected the review.") from exc
        def persist_failure(value: dict[str, Any]) -> None:
            channel_status = str(value.get("status", "unknown"))
            if channel not in {"research_web", "peer_ai"} or channel_status not in {"failed", "unavailable"}:
                return
            try:
                learning_candidate_experiences.record_candidate_channel_failure(
                    candidate_id,
                    topic=str(row["topic"] or f"Candidate {candidate_id}"),
                    content_sha256=content_hash,
                    channel=channel,
                    status=channel_status,
                    error_type=str(value.get("error_type", value.get("reason", "unknown"))),
                    task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except Exception as exc:
                # The ledger result is already durable. Retrying is safe: the terminal
                # channel record is immutable and experience creation is idempotent.
                raise RetryableCandidateReviewError("Channel failure was recorded, but its learning experience could not be persisted.") from exc

        if not reservation["should_execute"]:
            cached = reservation["result"]
            if isinstance(cached, dict):
                persist_failure(cached)
            return cached
        budget_calls, budget_tokens = (
            (1, 1800) if channel == "research_web" else
            (3, 4500) if channel == "peer_ai" else (1, 0)
        )
        try:
            attempt_budget_suffix = hashlib.sha256(
                (channel_key + ":" + str(reservation["attempt_generation"])).encode("utf-8")
            ).hexdigest()[:16]
            budget = learning_durable_budget.reserve_job_budget(
                int(row["job_id"]), f"candidate_review_{channel}_{attempt_budget_suffix}",
                calls=budget_calls, predict_tokens=budget_tokens,
                task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except learning_durable_budget.LearningBudgetError as exc:
            raise RetryableCandidateReviewError("Shared learning pipeline budget is temporarily unavailable.") from exc
        if not budget["reserved"]:
            skipped = {
                "status": "skipped", "reason": "shared_pipeline_budget_exhausted",
                "budget": {key: budget.get(key) for key in ("max_calls", "calls_used", "max_predict_tokens", "predict_tokens_reserved")},
            }
            try:
                learning_candidate_channels.finish_channel_run(
                    reservation["id"], "skipped", result=skipped,
                    error_code="budget_exhausted",
                    attempt_generation=reservation["attempt_generation"],
                    task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except learning_candidate_channels.CandidateChannelStorageError as exc:
                raise RetryableCandidateReviewError("Candidate channel ledger is temporarily unavailable.") from exc
            except ValueError as exc:
                raise PermanentCandidateReviewError("Candidate channel ledger rejected the budget skip.") from exc
            return skipped
        try:
            value = action()
            if not isinstance(value, dict):
                value = {"status": "failed", "error_type": "invalid_channel_result"}
        except (RetryableCandidateReviewError, PermanentCandidateReviewError):
            raise
        except Exception as exc:
            value = {"status": "failed", "error_type": type(exc).__name__}
        channel_status = str(value.get("status", "failed"))
        terminal = "succeeded" if channel_status == "completed" else (
            "failed" if channel_status == "failed" else "skipped"
        )
        try:
            learning_candidate_channels.finish_channel_run(
                reservation["id"], terminal, result=value,
                error_code="channel_failed" if terminal == "failed" else None,
                attempt_generation=reservation["attempt_generation"],
                task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except learning_candidate_channels.CandidateChannelStorageError as exc:
            raise RetryableCandidateReviewError("Candidate channel ledger is temporarily unavailable.") from exc
        except ValueError as exc:
            raise PermanentCandidateReviewError("Candidate channel ledger rejected the result.") from exc
        persist_failure(value)
        return value

    def review_web() -> dict[str, Any]:
        if web_mode == "disabled":
            try:
                return channels.record_review_attempt(
                    candidate_id, channel="web_research", status="unconfigured",
                    details={"reason": "disabled_by_local_user"},
                    task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except Exception as exc:
                raise RetryableCandidateReviewError("Could not record disabled web-review state.") from exc
        try:
            return channels.research_candidate_online(
                candidate_id, query.strip(), limit=3,
                task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except Exception as exc:
            try:
                channels.record_review_attempt(
                    candidate_id, channel="web_research", status="failed",
                    details={"error_type": type(exc).__name__},
                    task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except Exception as db_exc:
                raise RetryableCandidateReviewError("Could not persist web-review failure.") from db_exc
            return {"status": "failed", "error_type": type(exc).__name__}

    def review_peer() -> dict[str, Any]:
        try:
            return channels.consult_configured_peer_ais(
                candidate_id, limit=3,
                task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except Exception as exc:
            try:
                channels.record_review_attempt(
                    candidate_id, channel="peer_ai", status="failed",
                    details={"error_type": type(exc).__name__},
                    task_context=context, expected_task_type=LEARNING_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except Exception as db_exc:
                raise RetryableCandidateReviewError("Could not persist peer-review failure.") from db_exc
            return {"status": "failed", "error_type": type(exc).__name__}

    results["web_research"] = run_channel("research_web", review_web)
    context.checkpoint({
        "phase": "candidate_review_peer_ai",
        "candidate_id": candidate_id,
        "content_sha256": content_hash,
    })
    results["peer_ai"] = run_channel("peer_ai", review_peer)

    context.checkpoint({
        "phase": "candidate_review_completed",
        "candidate_id": candidate_id,
        "content_sha256": content_hash,
        "web_status": str(results.get("web_research", {}).get("status", "unknown")),
        "peer_status": str(results.get("peer_ai", {}).get("status", "unknown")),
    })
    return {
        "candidate_id": candidate_id,
        "content_sha256": content_hash,
        "channels": results,
        "promoted": False,
        "note": "Web pages and peer responses are review material only; no trust or candidate status was promoted.",
    }


LEARNING_SANDBOX_REVIEW_TASK_TYPE = "learning.sandbox_candidate"
_ALLOWED_SANDBOX_REVIEW_KEYS = {"candidate_id", "content_sha256", "test_plan_sha256", "request_id"}


def enqueue_candidate_sandbox_review(
    candidate_id: int, *, content_sha256: str, test_plan_sha256: str, request_id: str,
    task_runtime: Any,
) -> dict[str, Any]:
    """Queue an explicitly consented, bounded run of human-reviewed candidate tests."""
    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise ValueError("candidate_id must be a positive integer.")
    if not isinstance(content_sha256, str) or re.fullmatch(r"[0-9a-f]{64}", content_sha256) is None:
        raise ValueError("content_sha256 must be a lowercase SHA-256 digest.")
    if not isinstance(test_plan_sha256, str) or re.fullmatch(r"[0-9a-f]{64}", test_plan_sha256) is None:
        raise ValueError("test_plan_sha256 must be a lowercase SHA-256 digest.")
    if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 100:
        raise ValueError("request_id is required and must be at most 100 characters.")
    payload = {"candidate_id": candidate_id, "content_sha256": content_sha256,
               "test_plan_sha256": test_plan_sha256, "request_id": request_id.strip()}
    return _create_managed_task(
        task_runtime, LEARNING_SANDBOX_REVIEW_TASK_TYPE, payload,
        f"learning-sandbox-review:{candidate_id}:{content_sha256}:{test_plan_sha256}:{request_id.strip()}",
    )


def handle_candidate_sandbox_review(
    payload: dict[str, Any],
    checkpoint: dict[str, Any] | None,
    context: Any,
    *,
    channels: Any,
    sandbox: Any,
    sandbox_consent: Any,
    learning_candidate_experiences: Any,
    learning_candidate_channels: Any,
    learning_durable_budget: Any,
    evaluate_candidate_claim: Any,
) -> dict[str, Any]:
    """Execute versioned human-reviewed tests and compare stdout without promoting knowledge."""
    if not isinstance(payload, dict) or set(payload) != _ALLOWED_SANDBOX_REVIEW_KEYS:
        raise PermanentCandidateReviewError("Sandbox review payload contains unsupported or missing fields.")
    candidate_id = payload.get("candidate_id")
    expected_hash = payload.get("content_sha256")
    expected_plan_hash = payload.get("test_plan_sha256")
    request_id = payload.get("request_id")
    if isinstance(candidate_id, bool) or not isinstance(candidate_id, int) or candidate_id < 1:
        raise PermanentCandidateReviewError("candidate_id must be a positive integer.")
    if not isinstance(expected_hash, str) or re.fullmatch(r"[0-9a-f]{64}", expected_hash) is None:
        raise PermanentCandidateReviewError("content_sha256 must be a lowercase SHA-256 digest.")
    if not isinstance(expected_plan_hash, str) or re.fullmatch(r"[0-9a-f]{64}", expected_plan_hash) is None:
        raise PermanentCandidateReviewError("test_plan_sha256 is invalid.")
    if not isinstance(request_id, str) or not request_id.strip() or len(request_id) > 100:
        raise PermanentCandidateReviewError("request_id is invalid.")

    try:
        with channels.learning_connection() as connection:
            row = connection.execute(
                """SELECT content, content_sha256, topic, status, test_plan_json, job_id
                   FROM temporary_knowledge_candidates WHERE id=?""",
                (candidate_id,),
            ).fetchone()
        if row is None:
            raise PermanentCandidateReviewError("Learning candidate not found.")
        actual_hash = hashlib.sha256(str(row["content"]).encode("utf-8")).hexdigest()
        if actual_hash != expected_hash or actual_hash != str(row["content_sha256"]):
            raise PermanentCandidateReviewError("Candidate content hash mismatch; sandbox execution is blocked.")
        if row["status"] != "awaiting_test":
            raise PermanentCandidateReviewError("Only temporary candidates awaiting tests can be sandbox-reviewed.")
        try:
            plan = json.loads(row["test_plan_json"])
        except (TypeError, json.JSONDecodeError) as exc:
            raise PermanentCandidateReviewError("Candidate test plan is invalid.") from exc
        try:
            canonical_plan = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise PermanentCandidateReviewError("Candidate test plan contains invalid JSON values.") from exc
        actual_plan_hash = hashlib.sha256(canonical_plan.encode("utf-8")).hexdigest()
        if actual_plan_hash != expected_plan_hash:
            raise PermanentCandidateReviewError("Candidate test plan changed after sandbox review was queued.")
        if (
            not isinstance(plan, dict)
            or plan.get("version") not in {2, 3}
            or plan.get("oracle_reviewed") is not True
            or not isinstance(plan.get("tests"), list)
            or not 1 <= len(plan["tests"]) <= 3
        ):
            raise PermanentCandidateReviewError("A human-reviewed plan with 1–3 executable tests is required before sandbox execution.")
        oracle_test_count = 0
        for test in plan["tests"]:
            if not isinstance(test, dict):
                raise PermanentCandidateReviewError("Every sandbox test must be an object.")
            oracle_fields = (test.get("oracle_id") is not None, test.get("oracle_version") is not None, test.get("claim") is not None)
            if any(oracle_fields) and not all(oracle_fields):
                raise PermanentCandidateReviewError("Oracle test metadata is incomplete.")
            if all(oracle_fields):
                oracle_test_count += 1
                oracle_result = evaluate_candidate_claim(
                    str(row["content"]),
                    oracle_id=test["oracle_id"],
                    oracle_version=test["oracle_version"],
                    claim=test["claim"],
                )
                if oracle_result.get("status") != "matched":
                    raise PermanentCandidateReviewError("Curated oracle validation failed closed.")
            if (
                not isinstance(test.get("name"), str)
                or not test["name"].strip()
                or not isinstance(test.get("python_test_code"), str)
                or not test["python_test_code"].strip()
                or "\x00" in test["python_test_code"]
                or len(test["python_test_code"].encode("utf-8")) > 8192
                or not isinstance(test.get("expected_stdout"), str)
                or len(test["expected_stdout"]) > 1000
            ):
                raise PermanentCandidateReviewError("Every sandbox test must include bounded Python code and an expected stdout string.")
        if (plan.get("version") == 3 and oracle_test_count == 0) or (plan.get("version") == 2 and oracle_test_count > 0):
            raise PermanentCandidateReviewError("Sandbox test plan version does not match its curated oracle metadata.")
    except PermanentCandidateReviewError:
        raise
    except (OSError, sqlite3.Error) as exc:
        raise RetryableCandidateReviewError("Candidate storage is temporarily unavailable.") from exc

    try:
        reservation = learning_candidate_channels.reserve_channel_run(
            candidate_id, "sandbox",
            f"sandbox:{request_id}:{actual_hash[:12]}:{actual_plan_hash[:12]}",
            reclaim_running=True,
            task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )
    except learning_candidate_channels.CandidateChannelStorageError as exc:
        raise RetryableCandidateReviewError("Candidate sandbox ledger is temporarily unavailable.") from exc
    except ValueError as exc:
        raise PermanentCandidateReviewError("Candidate sandbox ledger rejected this test run.") from exc

    if not reservation["should_execute"]:
        saved = reservation["result"]
        if not isinstance(saved, dict) or saved.get("status") not in {"completed", "failed", "unavailable"}:
            raise RetryableCandidateReviewError("A previous sandbox result is not yet available.")
        failure_experience = None
        if saved.get("status") == "failed":
            try:
                failure_experience = learning_candidate_experiences.record_candidate_test_failure(
                    candidate_id, topic=str(row["topic"] or f"Candidate {candidate_id}"),
                    content_sha256=actual_hash, test_plan_sha256=actual_plan_hash,
                    outcomes=saved.get("outcomes", []),
                    task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
                    expected_payload=payload,
                )
            except Exception as exc:
                raise RetryableCandidateReviewError("Sandbox failure exists, but its learning experience could not be persisted.") from exc
        return {**saved, "failure_experience": failure_experience, "promoted": False}

    def skip_sandbox(reason: str, note: str) -> dict[str, Any]:
        try:
            channels.record_review_attempt(
                candidate_id, channel="sandbox", status="sandbox_unconfigured",
                details={"reason": reason, "request_id": request_id},
                task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except Exception as exc:
            raise RetryableCandidateReviewError("Could not persist sandbox unavailability.") from exc
        skipped_result = {
            "candidate_id": candidate_id, "content_sha256": actual_hash,
            "test_plan_sha256": actual_plan_hash, "status": "unavailable",
            "executed": 0, "outcomes": [], "promoted": False, "note": note,
        }
        try:
            learning_candidate_channels.finish_channel_run(
                reservation["id"], "skipped", result=skipped_result,
                error_code=reason, attempt_generation=reservation["attempt_generation"],
                task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except learning_candidate_channels.CandidateChannelStorageError as exc:
            raise RetryableCandidateReviewError("Sandbox ledger is temporarily unavailable.") from exc
        except ValueError as exc:
            raise PermanentCandidateReviewError("Sandbox ledger rejected the unavailable result.") from exc
        return {**skipped_result, "failure_experience": None}

    try:
        sandbox_attempt_suffix = hashlib.sha256(
            request_id.strip().encode("utf-8")
        ).hexdigest()[:16]
        sandbox_budget = learning_durable_budget.reserve_job_budget(
            int(row["job_id"]),
            f"sandbox_execution_{sandbox_attempt_suffix}_{actual_plan_hash[:10]}_{reservation['attempt_generation']}",
            calls=1, predict_tokens=0,
        )
    except learning_durable_budget.LearningBudgetError as exc:
        raise RetryableCandidateReviewError("Shared learning pipeline budget is temporarily unavailable.") from exc
    if not sandbox_budget["reserved"]:
        return skip_sandbox(
            "budget_exhausted",
            "Sandbox execution was skipped because the shared learning pipeline request budget is exhausted.",
        )

    if not sandbox_consent.is_enabled():
        return skip_sandbox("consent_missing", "Sandbox execution was skipped because explicit consent is not active.")

    enabled = os.getenv("SANDBOX_ENABLED", "").strip().lower()
    executable_value = os.getenv("SANDBOX_DOCKER_EXECUTABLE", "").strip()
    image = os.getenv("SANDBOX_PYTHON_IMAGE", "").strip()
    if enabled not in {"1", "true", "yes", "on"} or not executable_value:
        return skip_sandbox("runtime_unconfigured", "Sandbox runtime is not configured.")
    executable = Path(executable_value).expanduser()
    if not executable.is_absolute() or not executable.is_file() or re.fullmatch(
        r"(?:python|docker\.io/library/python):[A-Za-z0-9._-]+@sha256:[0-9a-f]{64}", image
    ) is None:
        return skip_sandbox("invalid_runtime_configuration", "Sandbox Docker path or pinned image configuration is invalid.")

    outcomes: list[dict[str, Any]] = []
    for index, test in enumerate(plan["tests"], start=1):
        source = test["python_test_code"].strip()
        expected_stdout = test["expected_stdout"]
        if not sandbox_consent.is_enabled():
            outcomes.append({"test": test["name"], "status": "cancelled", "reason": "consent_revoked"})
            break
        context.checkpoint({"phase": "candidate_sandbox_test", "candidate_id": candidate_id,
                            "content_sha256": actual_hash, "test_plan_sha256": actual_plan_hash, "test": test["name"],
                            "index": index, "total": len(plan["tests"])})
        def control_check() -> str:
            status = context.control_status()
            if status != "running":
                return status
            return "running" if sandbox_consent.is_enabled() else "control_unavailable"
        result = sandbox.run_python(
            source, docker_executable=executable, image=image, timeout_seconds=10,
            max_output_bytes=8192, control_check=control_check, task_id=context.task_id,
        )
        passed = result.status == "succeeded" and not result.stderr and result.stdout == expected_stdout
        outcomes.append({
            "test": test["name"],
            "source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "expected_stdout_sha256": hashlib.sha256(expected_stdout.encode("utf-8")).hexdigest(),
            "actual_stdout_sha256": hashlib.sha256(result.stdout.encode("utf-8")).hexdigest(),
            "stderr_sha256": hashlib.sha256(result.stderr.encode("utf-8")).hexdigest(),
            "expected_stdout": expected_stdout[:300],
            "actual_stdout": result.stdout[:300],
            "stderr": result.stderr[:300],
            "status": result.status,
            "exit_code": result.exit_code,
            "duration_ms": result.duration_ms,
            "passed": passed,
            "reason": (result.reason or "")[:200],
        })
        if result.status == "unavailable":
            break

    successful = bool(outcomes) and len(outcomes) == len(plan["tests"]) and all(item.get("passed") is True for item in outcomes)
    terminal_status = (
        "unavailable" if any(item.get("status") in {"unavailable", "cancelled", "paused"} for item in outcomes)
        else "completed" if successful else "failed"
    )
    executed_count = sum(
        item.get("status") in {"succeeded", "failed", "timed_out", "paused", "cancelled", "output_limit_exceeded"}
        for item in outcomes
    )
    channels.record_review_attempt(
        candidate_id, channel="sandbox", status=terminal_status,
        details={"request_id": request_id, "content_sha256": actual_hash, "test_plan_sha256": actual_plan_hash, "image": image,
                 "executed": executed_count, "passed": sum(item.get("passed") is True for item in outcomes),
                 "outcomes": outcomes,
                 "interpretation": "Human-attested expected stdout was compared exactly; this is bounded evidence, not universal truth and never promotes the candidate."},
        task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
        expected_payload=payload,
    )
    ledger_result = {
        "candidate_id": candidate_id, "content_sha256": actual_hash, "test_plan_sha256": actual_plan_hash,
        "status": terminal_status, "executed": executed_count, "outcomes": outcomes,
        "promoted": False,
        "note": "Sandbox tests compare exact stdout against a human-attested expectation; results never promote candidate knowledge.",
    }
    try:
        learning_candidate_channels.finish_channel_run(
            reservation["id"],
            "succeeded" if terminal_status == "completed" else (
                "failed" if terminal_status == "failed" else "skipped"
            ),
            result=ledger_result,
            error_code="sandbox_test_failed" if terminal_status == "failed" else None,
            attempt_generation=reservation["attempt_generation"],
            task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
            expected_payload=payload,
        )
    except learning_candidate_channels.CandidateChannelStorageError as exc:
        raise RetryableCandidateReviewError("Sandbox ledger is temporarily unavailable.") from exc
    except ValueError as exc:
        raise PermanentCandidateReviewError("Sandbox ledger rejected the terminal result.") from exc

    failure_experience = None
    if terminal_status == "failed":
        try:
            failure_experience = learning_candidate_experiences.record_candidate_test_failure(
                candidate_id,
                topic=str(row["topic"] or f"Candidate {candidate_id}"),
                content_sha256=actual_hash,
                test_plan_sha256=actual_plan_hash,
                outcomes=outcomes,
                task_context=context, expected_task_type=LEARNING_SANDBOX_REVIEW_TASK_TYPE,
                expected_payload=payload,
            )
        except Exception as exc:
            raise RetryableCandidateReviewError("Sandbox failure was recorded, but its learning experience could not be persisted.") from exc
    return {**ledger_result, "failure_experience": failure_experience}

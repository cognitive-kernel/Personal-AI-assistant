"""Portable answer-quality execution with injected inference and audit ports."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from ..domain.answer_quality_evaluation import evaluate_answer_surface, summarize_surface_results


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _read_audit(
    question: str,
    audit_lookup: Callable[[str], dict[str, Any] | None],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read only privacy-preserving Chat metadata through an injected port."""
    row = audit_lookup(question)
    if not isinstance(row, dict):
        return [], {"research_review_status": "missing"}
    try:
        sources = json.loads(row.get("sources_json") or "[]")
    except (TypeError, ValueError):
        sources = []
    if not isinstance(sources, list):
        sources = []

    result: dict[str, Any] = {
        "research_review_status": str(row.get("review_status", "missing")),
        "audited_source_count": int(row.get("source_count", 0)),
    }
    try:
        review = json.loads(row.get("review_summary_json") or "{}")
    except (TypeError, ValueError):
        review = {}
    error = review.get("error") if isinstance(review, dict) else None
    if isinstance(review, dict) and isinstance(review.get("source_discovery"), dict):
        result["source_discovery_diagnostics"] = review["source_discovery"]
    if isinstance(error, str) and error.startswith("source_discovery_failed:"):
        result["source_discovery_status"] = "failed"
        result["source_discovery_error_type"] = error.split(":", 1)[1][:80]
    elif isinstance(error, str) and error == "no_usable_sources":
        result["source_discovery_status"] = "no_usable_sources"
    elif int(row.get("source_count", 0)) > 0:
        result["source_discovery_status"] = "sources_found"
    else:
        result["source_discovery_status"] = "no_sources"
    return sources, result


def run_evaluation(
    *,
    cases: list[dict[str, Any]],
    answer_fn: Callable[[str], str],
    dataset_path: str | Path,
    audit_lookup: Callable[[str], dict[str, Any] | None],
    model_name: str,
    model_inventory_fn: Callable[[], list[dict[str, Any]]],
    dataset_version: str = "v1",
    dataset_label: str | None = None,
    code_commit: str | None = None,
    prompt_code_sha256: dict[str, str] | None = None,
    redact_answers: bool = False,
    runtime_metadata: dict[str, Any] | None = None,
    surface_evaluator: Callable[[dict[str, Any], str, list[dict[str, Any]]], dict[str, Any]] | None = None,
    report_store: Callable[[dict[str, Any]], int] | None = None,
) -> dict[str, Any]:
    """Run bounded diagnostics without importing Host, Chat, DB, or model clients."""
    if not isinstance(cases, list) or not cases:
        raise ValueError("cases must be a non-empty list.")
    if not callable(answer_fn) or not callable(audit_lookup) or not callable(model_inventory_fn):
        raise ValueError("answer, audit, and model-inventory ports must be callable.")
    if not isinstance(model_name, str) or not model_name.strip():
        raise ValueError("model_name must be a non-empty string.")
    dataset = Path(dataset_path)
    if not dataset.is_file():
        raise ValueError("dataset_path must refer to an existing dataset file.")

    raw_results: list[dict[str, Any]] = []
    sources_by_case_id: dict[str, list[dict[str, Any]]] = {}
    for case in cases:
        if not isinstance(case, dict) or not isinstance(case.get("id"), str) or not isinstance(case.get("prompt"), str):
            raise ValueError("Each case must contain string id and prompt fields.")
        entry: dict[str, Any] = {"case_id": case["id"], "language": case.get("language", "unknown")}
        try:
            answer = answer_fn(case["prompt"])
            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("assistant returned an empty/non-string answer")
        except Exception as exc:
            entry.update({
                "generation_status": "failed",
                "generation_error_type": type(exc).__name__,
            })
            raw_results.append(entry)
            continue

        entry["generation_status"] = "completed"
        if not redact_answers:
            entry["answer"] = answer
        try:
            sources, audit = _read_audit(case["prompt"], audit_lookup)
        except Exception as exc:
            entry["source_audit_status"] = "unavailable"
            entry["source_audit_error_type"] = type(exc).__name__
            sources, audit = [], {
                "research_audit_status": "unavailable",
                "research_audit_error_type": type(exc).__name__,
            }
        else:
            entry["source_audit_status"] = "completed"
            entry["research_audit_status"] = "completed"
        sources_by_case_id[case["id"]] = sources
        entry.update(audit)
        try:
            evaluator = surface_evaluator or evaluate_answer_surface
            entry.update(evaluator(case, answer, sources))
        except Exception as exc:
            entry.update({
                "surface_diagnostic_status": "failed",
                "surface_diagnostic_error_type": type(exc).__name__,
            })
        else:
            entry["surface_diagnostic_status"] = "completed"
        raw_results.append(entry)

    completed = [item for item in raw_results if item["generation_status"] == "completed"]
    diagnosed = [item for item in completed if item.get("surface_diagnostic_status") == "completed"]
    try:
        inventory = model_inventory_fn()
    except Exception as exc:
        inventory = []
        model_inventory_error = type(exc).__name__
    else:
        model_inventory_error = None
    if not isinstance(inventory, list):
        inventory = []
        model_inventory_error = "InvalidInventory"
    matching_model = next(
        (item for item in inventory if isinstance(item, dict) and item.get("name") == model_name),
        None,
    )
    source_snapshots = [
        {
            "case_id": item["case_id"],
            "sources": [
                {
                    "url": source.get("url"),
                    "title": source.get("title"),
                    "content_sha256": source.get("content_sha256"),
                    "excerpt_chars": source.get("excerpt_chars"),
                }
                for source in sources_by_case_id.get(item["case_id"], [])
                if isinstance(source, dict)
            ],
        }
        for item in completed
    ]
    report: dict[str, Any] = {
        "report_schema_version": 1,
        "benchmark": "bilingual-answer-quality",
        "dataset_version": dataset_version,
        "dataset_path": dataset_label or dataset.name,
        "dataset_sha256": _sha256_file(dataset),
        "created_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "code_commit": code_commit,
        "prompt_code_sha256": dict(prompt_code_sha256 or {}),
        "model": {
            "configured_name": model_name,
            "matching_local_inventory_entry": matching_model,
            "manifest_digest": matching_model.get("digest") if isinstance(matching_model, dict) else None,
            "inventory_error": model_inventory_error,
            "warning": (
                None if isinstance(matching_model, dict) and matching_model.get("digest")
                else "No model manifest digest was available; name/size/modified time are not an immutable model pin."
            ),
        },
        "runtime": dict(runtime_metadata or {}),
        "run_status": "completed" if len(completed) == len(cases) else "incomplete",
        "case_count": len(cases),
        "completed_count": len(completed),
        "failed_count": len(cases) - len(completed),
        "generation_completed_count": len(completed),
        "generation_failed_count": len(cases) - len(completed),
        "quality_assessment_status": "not_scored",
        "surface_diagnostics": summarize_surface_results([
            {
                key: value for key, value in item.items()
                if key in {
                    "case_id", "language", "answer_chars", "expected_concepts_count",
                    "surface_matched_concepts", "surface_missing_concepts",
                    "surface_concept_coverage", "prohibited_phrase_hits",
                    "expected_language_script_present", "source_urls", "source_count",
                    "answer_urls", "unattributed_answer_urls",
                    "unattributed_answer_url_count", "interpretation",
                }
            }
            for item in diagnosed
        ]) if diagnosed else None,
        "surface_diagnostic_completed_count": len(diagnosed),
        "surface_diagnostic_failed_count": len(completed) - len(diagnosed),
        "source_snapshots": source_snapshots,
        "results": raw_results,
        "interpretation": (
            "Surface diagnostics only. They do not establish factual correctness, source reliability, "
            "or semantic equivalence. Review every output manually; do not present these metrics as a model-quality score."
        ),
    }
    if report_store is not None:
        try:
            report["persistence"] = {
                "status": "saved",
                "report_id": report_store(report),
            }
        except Exception as exc:
            report["persistence"] = {
                "status": "unavailable",
                "error_type": type(exc).__name__,
            }
    return report

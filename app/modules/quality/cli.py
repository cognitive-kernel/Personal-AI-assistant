"""Standalone CLI for the Quality benchmark using versioned HTTP integrations."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .adapters.http_json import HttpAnswerGenerator, HttpAuditLookup, HttpModelInventory
from .application.runner import run_evaluation
from .domain.answer_quality_dataset import DATASET_VERSION, DEFAULT_DATASET, load_cases
from .infrastructure.repository import save_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=Path("quality-report.json"))
    parser.add_argument("--answer-endpoint", required=True, help="HTTP JSON endpoint implementing quality.answer.v1")
    parser.add_argument("--models-endpoint", required=True, help="HTTP JSON endpoint implementing quality.models.v1")
    parser.add_argument("--audit-endpoint", help="Optional HTTP JSON endpoint implementing quality.audit.v1")
    parser.add_argument("--model", required=True, help="Configured model identifier")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--redact-answers", action="store_true")
    parser.add_argument("--no-persist", action="store_true", help="Do not store redacted run history in the private Quality database")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cases = load_cases(args.dataset)
        answer = HttpAnswerGenerator(args.answer_endpoint, timeout=args.timeout)
        inventory = HttpModelInventory(args.models_endpoint, timeout=args.timeout)
        audit = HttpAuditLookup(args.audit_endpoint, timeout=args.timeout) if args.audit_endpoint else (lambda _question: None)
        report = run_evaluation(
            cases=cases,
            answer_fn=answer,
            dataset_path=args.dataset,
            audit_lookup=audit,
            model_name=args.model,
            model_inventory_fn=inventory,
            dataset_version=DATASET_VERSION,
            dataset_label=args.dataset.name,
            redact_answers=args.redact_answers,
            runtime_metadata={
                "integration_contracts": [
                    "quality.answer.v1",
                    "quality.audit.v1" if args.audit_endpoint else "audit.disabled",
                    "quality.models.v1",
                ],
                "transport": "HTTP/JSON",
            },
            report_store=None if args.no_persist else save_report,
        )
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"Quality evaluation failed ({type(exc).__name__}): {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "output": str(args.output),
        "run_status": report["run_status"],
        "completed_count": report["completed_count"],
        "failed_count": report["failed_count"],
        "quality_assessment_status": report["quality_assessment_status"],
        "surface_diagnostics": report["surface_diagnostics"],
    }, ensure_ascii=False, indent=2))
    return 0 if report["run_status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

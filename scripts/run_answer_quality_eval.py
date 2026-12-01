#!/usr/bin/env python3
"""Run the bilingual answer-quality diagnostic with Host-provided inference and audit ports."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import chat_audit, chat_research, db, ollama
from app.answer_quality_dataset import DEFAULT_DATASET, DATASET_VERSION, load_cases
from app.db import get_settings
from app.modules.quality.runner import run_evaluation as _run_portable_evaluation
from app.modules.quality.answer_quality_evaluation import evaluate_answer_surface
from app.modules.quality.repository import save_report


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str | None:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True,
            text=True, timeout=3, check=True,
        )
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _audit_sources(question: str) -> dict[str, Any] | None:
    """Host-owned, privacy-preserving audit lookup injected into the portable runner."""
    return chat_audit.get_research_run_metadata(question)


def run_evaluation(
    *,
    cases: list[dict[str, Any]],
    answer_fn: Callable[[str], str],
    dataset_path: Path,
    redact_answers: bool = False,
) -> dict[str, Any]:
    """Compatibility adapter that injects Host inference, model inventory, and Chat audit ports."""
    settings = get_settings()
    model_name = str(settings.get("ollama_model", "unknown"))
    try:
        dataset_label = str(dataset_path.resolve().relative_to(ROOT))
    except ValueError:
        dataset_label = dataset_path.name
    return _run_portable_evaluation(
        cases=cases,
        answer_fn=answer_fn,
        dataset_path=dataset_path,
        audit_lookup=_audit_sources,
        model_name=model_name,
        model_inventory_fn=ollama.list_models,
        dataset_version=DATASET_VERSION,
        dataset_label=dataset_label,
        code_commit=_git_commit(),
        prompt_code_sha256={
            "chat_research.py": _file_sha256(ROOT / "app" / "chat_research.py"),
            "claim_review.py": _file_sha256(ROOT / "app" / "claim_review.py"),
        },
        redact_answers=redact_answers,
        surface_evaluator=evaluate_answer_surface,
        report_store=save_report,
        runtime_metadata={
            "pipeline": "app.chat_research.answer",
            "retrieval_mode": "live source discovery; exact per-case URL/title/excerpt hashes are recorded when audit metadata exists",
            "isolated_database": True,
            "external_source_snapshot_fully_replayable": False,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    parser.add_argument("--output", type=Path, default=Path("answer-quality-report.json"))
    parser.add_argument("--redact-answers", action="store_true",
                        help="omit raw model answers from the report")
    args = parser.parse_args()
    try:
        cases = load_cases(args.dataset)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    original_settings_path = db.defaults.settings_db_path
    original_learning_path = db.defaults.learning_db_path
    original_chat_audit_path = os.environ.get("CHAT_MODULE_AUDIT_DB_PATH")
    try:
        with tempfile.TemporaryDirectory(prefix="answer-quality-eval-") as temp_dir:
            db.defaults.settings_db_path = str(Path(temp_dir) / "settings.db")
            db.defaults.learning_db_path = str(Path(temp_dir) / "learning.db")
            os.environ["CHAT_MODULE_AUDIT_DB_PATH"] = str(Path(temp_dir) / "chat-audit.db")
            db.init_databases()
            report = run_evaluation(
                cases=cases,
                answer_fn=chat_research.answer,
                dataset_path=args.dataset.resolve(),
                redact_answers=args.redact_answers,
            )
    finally:
        db.defaults.settings_db_path = original_settings_path
        db.defaults.learning_db_path = original_learning_path
        if original_chat_audit_path is None:
            os.environ.pop("CHAT_MODULE_AUDIT_DB_PATH", None)
        else:
            os.environ["CHAT_MODULE_AUDIT_DB_PATH"] = original_chat_audit_path

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "run_status": report["run_status"],
        "completed_count": report["generation_completed_count"],
        "generation_failed_count": report["generation_failed_count"],
        "quality_assessment_status": report["quality_assessment_status"],
        "surface_diagnostics": report["surface_diagnostics"],
        "warning": report["interpretation"],
    }, ensure_ascii=False, indent=2))
    return 0 if report["run_status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

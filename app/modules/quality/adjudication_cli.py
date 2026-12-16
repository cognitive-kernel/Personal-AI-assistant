"""Create a local, unscored human-review worksheet from a Quality report."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .application.human_adjudication import build_worksheet
from .domain.answer_quality_dataset import DEFAULT_DATASET


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", required=True, type=Path, help="JSON output from a Quality evaluation")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET, help="exact dataset used by the report")
    parser.add_argument("--output", required=True, type=Path, help="local destination JSON worksheet")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        worksheet = build_worksheet(report, dataset_path=args.dataset)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(worksheet, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        # Never echo report content, prompts, answers, or raw exception messages.
        print(f"Could not create adjudication worksheet: {type(exc).__name__}", file=sys.stderr)
        return 2
    print(json.dumps({
        "output_file": args.output.name,
        "case_count": len(worksheet["cases"]),
        "answer_available_count": sum(item["answer_available"] for item in worksheet["cases"]),
        "rubric_version": worksheet["rubric_version"],
        "scored": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

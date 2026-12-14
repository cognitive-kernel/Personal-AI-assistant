#!/usr/bin/env python3
"""Backward-compatible CLI shim for the portable Knowledge acceptance benchmark."""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "app" / "modules"
if str(MODULES) not in sys.path:
    sys.path.insert(0, str(MODULES))

from knowledge.scripts.run_acceptance_eval import (  # noqa: E402
    DATASET_VERSION, DEFAULT_DATASET, evaluate_dataset, load_cases, main,
)

if __name__ == "__main__":
    raise SystemExit(main())

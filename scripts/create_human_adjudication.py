#!/usr/bin/env python3
"""Compatibility entry point for the portable Quality human-adjudication CLI.

The implementation and report/dataset validation are owned by the Quality
module. This wrapper exists for existing repository workflows only.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.modules.quality.application.human_adjudication import build_worksheet
from app.modules.quality.adjudication_cli import main


if __name__ == "__main__":
    raise SystemExit(main())

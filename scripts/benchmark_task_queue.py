#!/usr/bin/env python3
"""Compatibility entrypoint for the module-owned Task Runtime benchmark."""
from pathlib import Path
import sys

MODULES_ROOT = Path(__file__).resolve().parents[1] / "app" / "modules"
sys.path.insert(0, str(MODULES_ROOT))

from task_runtime.scripts.benchmark import main, run_benchmark  # noqa: E402

__all__ = ["main", "run_benchmark"]

if __name__ == "__main__":
    raise SystemExit(main())

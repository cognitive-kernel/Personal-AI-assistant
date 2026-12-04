#!/usr/bin/env python3
"""Host compatibility CLI; the implementation belongs to the Learning package."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "app" / "modules" / "learning" / "scripts" / "evaluate_learning_acceptance.py"

if __name__ == "__main__":
    raise SystemExit(subprocess.run([sys.executable, str(TARGET), *sys.argv[1:]], check=False).returncode)

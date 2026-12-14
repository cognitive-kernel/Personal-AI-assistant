"""Compatibility launcher for the module-owned evaluation command."""
from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    repository_root = Path(__file__).resolve().parents[1]
    if str(repository_root) not in sys.path:
        sys.path.insert(0, str(repository_root))
    runpy.run_module("app.modules.knowledge.scripts.evaluate_factual_review_golden", run_name="__main__")

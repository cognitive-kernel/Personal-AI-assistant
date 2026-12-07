"""Install and test one module without installing the Host project."""
from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULES = {
    "ai_learning", "autonomous_engineering", "chat", "cloud_quota",
    "cloud_resources", "experience", "knowledge", "learning",
    "llm_runtime", "platform_adapters", "programming", "quality",
    "research", "sandbox", "self_improvement", "storage", "task_runtime",
}


def run(command: list[str], *, cwd: Path) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--module", required=True, choices=sorted(MODULES))
    args = parser.parse_args()

    module_root = ROOT / "app" / "modules" / args.module
    pyproject = module_root / "pyproject.toml"
    tests = module_root / "tests"
    if not pyproject.is_file():
        raise SystemExit(f"Module package manifest is missing: {pyproject.relative_to(ROOT)}")
    if not tests.is_dir() or not any(tests.rglob("test_*.py")):
        raise SystemExit(f"Module-owned tests are missing: {tests.relative_to(ROOT)}")

    manifest = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    extras = manifest.get("project", {}).get("optional-dependencies", {})
    install_target = ".[test]" if "test" in extras else "."
    run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "-e", install_target], cwd=module_root)
    run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "pytest>=8"], cwd=module_root)
    run([sys.executable, "-m", "pytest", "-q", "tests"], cwd=module_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

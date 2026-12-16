from __future__ import annotations

import ast
import sys
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
GENERATED_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "egg-info",
    ".pytest_cache",
}
OPTIONAL_EXTERNAL_ROOTS = {"fastapi", "pydantic", "uvicorn"}
SELF_ROOTS = {"storage"}


def test_storage_runtime_sources_do_not_import_host_or_sibling_modules():
    violations = []

    for path in sorted(MODULE_ROOT.rglob("*.py")):
        relative_path = path.relative_to(MODULE_ROOT)
        if "tests" in relative_path.parts or GENERATED_DIRS.intersection(relative_path.parts):
            continue

        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level > len(relative_path.parts):
                        violations.append(
                            (relative_path.as_posix(), node.lineno, "relative import escapes package")
                        )
                    continue
                imported = [node.module or ""]
            else:
                continue

            for name in imported:
                root = name.split(".", 1)[0]
                if (
                    root not in sys.stdlib_module_names
                    and root not in OPTIONAL_EXTERNAL_ROOTS
                    and root not in SELF_ROOTS
                ):
                    violations.append((relative_path.as_posix(), node.lineno, name))

    assert not violations, (
        "Storage runtime imports outside its declared module boundary: "
        + repr(violations)
    )

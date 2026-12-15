from __future__ import annotations

import ast
import sys
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
OPTIONAL_EXTERNAL_ROOTS = {"fastapi", "pydantic", "uvicorn"}
SELF_ROOTS = {"task_runtime"}


def test_task_runtime_sources_do_not_import_host_or_sibling_modules():
    violations = []
    for path in sorted(MODULE_ROOT.rglob("*.py")):
        if "tests" in path.relative_to(MODULE_ROOT).parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        relative_parts = path.relative_to(MODULE_ROOT).parts
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level > len(relative_parts):
                        violations.append((path, node.lineno, "relative import escapes package"))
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
                    violations.append((path, node.lineno, name))

    assert not violations, "Task Runtime has imports outside its declared boundary: " + repr(violations)

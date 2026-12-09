from __future__ import annotations

import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app",
    "ai_learning",
    "autonomous_engineering",
    "chat",
    "cloud_quota",
    "cloud_resources",
    "experience",
    "knowledge",
    "learning",
    "llm_runtime",
    "platform_adapters",
    "programming",
    "quality",
    "sandbox",
    "self_improvement",
    "storage",
    "task_runtime",
}


def _import_roots(tree: ast.AST) -> set[str]:
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            roots.add(node.module.split(".", 1)[0])
    return roots


def test_research_runtime_and_tests_do_not_import_host_or_sibling_modules():
    violations = []
    for path in MODULE_ROOT.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except SyntaxError as exc:
            violations.append(f"{path.relative_to(MODULE_ROOT)}: syntax error: {exc}")
            continue
        forbidden = sorted(_import_roots(tree) & FORBIDDEN_IMPORT_ROOTS)
        if forbidden:
            violations.append(f"{path.relative_to(MODULE_ROOT)}: {', '.join(forbidden)}")
    assert not violations, "\n".join(violations)


def test_core_package_metadata_has_no_mandatory_runtime_dependencies():
    import tomllib

    metadata = tomllib.loads((MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert metadata["project"]["dependencies"] == []
    extras = metadata["project"]["optional-dependencies"]
    assert {"http", "server", "observability", "test"} <= set(extras)

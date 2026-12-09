from __future__ import annotations

import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app",
    "ai_learning",
    "chat",
    "cloud_quota",
    "cloud_resources",
    "experience_module",
    "knowledge",
    "learning_module",
    "llm_runtime",
    "platform_module",
    "platform_adapters",
    "programming",
    "quality",
    "research",
    "sandbox",
    "self_improvement",
    "storage",
    "task_runtime",
}


def test_experience_runtime_has_no_host_or_sibling_module_imports():
    violations = []
    for path in MODULE_ROOT.rglob("*.py"):
        if "tests" in path.relative_to(MODULE_ROOT).parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                if name.split(".", 1)[0] in FORBIDDEN_IMPORT_ROOTS:
                    violations.append(f"{path.relative_to(MODULE_ROOT)}: {name}")
    assert not violations, "Forbidden Host/sibling imports:\n" + "\n".join(violations)


def test_experience_core_has_no_mandatory_third_party_dependencies():
    import tomllib

    pyproject = tomllib.loads((MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    manifest = tomllib.loads((MODULE_ROOT / "module.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["dependencies"] == []
    assert manifest["dependencies"]["external"] == []
    extras = pyproject["project"]["optional-dependencies"]
    assert {"http", "server", "test"} <= set(extras)
    assert manifest["module"]["standalone"] is False

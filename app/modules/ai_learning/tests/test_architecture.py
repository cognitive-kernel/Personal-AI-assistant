from __future__ import annotations

import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app",
    "autonomous_engineering",
    "ai_learning",
    "chat",
    "cloud_quota",
    "cloud_resources",
    "experience",
    "knowledge",
    "learning",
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


def test_ai_learning_runtime_has_no_host_or_sibling_module_imports():
    violations: list[str] = []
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


def test_ai_learning_core_has_no_mandatory_third_party_runtime_dependencies():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert "external = []" in manifest
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2,<3"]' in pyproject
    assert 'server = ["fastapi>=0.110,<1", "pydantic>=2,<3", "uvicorn[standard]>=0.27,<1"]' in pyproject
    assert 'portable-ai-learning = "ai_learning.api.app:main"' in pyproject
    assert 'ai_learning = "."' in pyproject

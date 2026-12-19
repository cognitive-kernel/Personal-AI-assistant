from __future__ import annotations

import ast
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app", "ai_learning", "answer_quality", "autonomous_engineering", "chat",
    "cloud_quota", "cloud_resources", "knowledge", "learning", "learning_module",
    "llm_runtime", "platform_adapters", "platform_module", "programming",
    "quality", "research", "sandbox", "self_improvement", "storage", "task_runtime",
}


def test_experience_sources_do_not_import_host_or_sibling_modules():
    violations = []
    for path in sorted(MODULE_ROOT.rglob("*.py")):
        if "tests" in path.relative_to(MODULE_ROOT).parts:
            continue
        relative_parts = path.relative_to(MODULE_ROOT).parts
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level > len(relative_parts):
                        violations.append(f"{path.relative_to(MODULE_ROOT)}:{node.lineno}: relative import escapes package")
                    continue
                names = [node.module or ""]
            else:
                continue
            for name in names:
                if name.split(".", 1)[0] in FORBIDDEN_IMPORT_ROOTS:
                    violations.append(f"{path.relative_to(MODULE_ROOT)}:{node.lineno}: {name}")
    assert not violations, "Experience imports outside its module boundary:\n" + "\n".join(violations)


def test_experience_core_declares_http_dependencies_as_optional():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert "external = []" in manifest
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2,<3"]' in pyproject
    assert 'server = ["fastapi>=0.110,<1", "pydantic>=2,<3", "uvicorn[standard]>=0.27,<1", "httpx2>=2,<3"]' in pyproject

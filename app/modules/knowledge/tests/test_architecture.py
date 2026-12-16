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


def test_knowledge_package_has_no_host_or_sibling_module_imports():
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


def test_knowledge_core_dependencies_are_standard_library_only():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert "external = []" in manifest
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2,<3"]' in pyproject
    assert '"knowledge.api" = "api"' in pyproject
    assert '"knowledge.domain" = "domain"' in pyproject
    assert '"knowledge.application" = "application"' in pyproject
    assert '"knowledge.adapters" = "adapters"' in pyproject
    assert '"knowledge.infrastructure" = "infrastructure"' in pyproject
    assert '"knowledge.services" = "services"' in pyproject

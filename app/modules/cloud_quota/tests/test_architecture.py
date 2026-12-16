import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app",
    "ai_learning",
    "autonomous_engineering",
    "chat",
    "cloud_resources",
    "experience",
    "knowledge",
    "learning_module",
    "learning",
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


def test_cloud_quota_has_no_host_or_sibling_module_imports():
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


def test_cloud_quota_core_has_no_mandatory_third_party_dependencies():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert "external = []" in manifest
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3"]' in pyproject
    assert 'test = ["pytest>=8,<10", "fastapi>=0.110,<1", "pydantic>=2,<3", "uvicorn[standard]>=0.27,<1", "httpx2>=2,<3"]' in pyproject
    assert '"cloud_quota.api" = "api"' in pyproject
    assert '"cloud_quota.domain" = "domain"' in pyproject
    assert '"cloud_quota.adapters" = "adapters"' in pyproject
    assert '"cloud_quota.infrastructure" = "infrastructure"' in pyproject
    assert 'portable-cloud-quota = "cloud_quota.api.app:main"' in pyproject

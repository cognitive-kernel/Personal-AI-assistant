import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "ai_learning",
    "app",
    "autonomous_engineering",
    "chat",
    "cloud_quota",
    "experience",
    "knowledge",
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


def test_cloud_resources_has_no_host_or_sibling_imports():
    violations = []
    for path in sorted(MODULE_ROOT.rglob("*.py")):
        relative = path.relative_to(MODULE_ROOT)
        if "tests" in relative.parts or "__pycache__" in relative.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    if node.level > len(relative.parts):
                        violations.append(f"{relative}: relative import escapes package")
                    continue
                if node.module:
                    names = [node.module]
                else:
                    continue
            else:
                continue
            for name in names:
                if name.split(".", 1)[0] in FORBIDDEN_IMPORT_ROOTS:
                    violations.append(f"{relative}: {name}")
    assert not violations, "Forbidden Host/sibling imports:\n" + "\n".join(violations)


def test_cloud_resources_core_has_no_mandatory_third_party_dependencies():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert "external = []" in manifest
    assert 'http = ["fastapi>=0.110,<1", "uvicorn[standard]>=0.27,<1"]' in pyproject
    assert 'test = ["pytest>=8,<10", "fastapi>=0.110,<1", "httpx>=0.27,<1"]' in pyproject
    assert 'cloud-resources-api = "cloud_resources.api.app:main"' in pyproject

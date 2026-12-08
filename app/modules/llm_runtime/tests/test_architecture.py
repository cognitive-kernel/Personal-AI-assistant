import ast
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_IMPORT_ROOTS = {
    "app",
    "chat",
    "cloud_quota",
    "cloud_resources",
    "experience",
    "knowledge",
    "learning",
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


def test_runtime_package_has_no_host_or_sibling_module_imports():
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
                root = name.split(".", 1)[0]
                if root in FORBIDDEN_IMPORT_ROOTS:
                    violations.append(f"{path.relative_to(MODULE_ROOT)}: {name}")
    assert not violations, "Forbidden Host/sibling imports:\n" + "\n".join(violations)


def test_runtime_dependencies_are_optional_and_core_has_no_third_party_runtime():
    pyproject = (MODULE_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    manifest = (MODULE_ROOT / "module.toml").read_text(encoding="utf-8")
    assert "dependencies = []" in pyproject
    assert 'hardware = ["psutil>=5.9,<8.0"]' in pyproject
    assert 'http = ["fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2.0,<3.0"]' in pyproject
    assert 'test = ["pytest>=8,<10", "fastapi>=0.110,<1", "pydantic>=2,<3", "httpx2>=2.0,<3.0"]' in pyproject
    assert 'enabled_by_default = false' in manifest.split("[optional_dependencies.psutil]", 1)[1]
    assert 'portable-llm-runtime = "llm_runtime.api.app:main"' in pyproject

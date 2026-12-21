"""Black-box guard: the distributable Quality package must not import Host or sibling modules."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_ROOTS = {"app", "scripts"}


def test_quality_source_has_no_host_or_repository_internal_imports():
    violations = []
    for path in ROOT.rglob("*.py"):
        if "tests" in path.relative_to(ROOT).parts:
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
                if name.split(".", 1)[0] in FORBIDDEN_ROOTS:
                    violations.append(f"{path.relative_to(ROOT)} imports {name}")
    assert violations == []


def test_quality_manifest_and_distribution_metadata_agree_after_standalone_acceptance():
    manifest = (ROOT / "module.toml").read_text(encoding="utf-8")
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'package = "portable-answer-quality-primitives"' in manifest
    assert "standalone = true" in manifest
    assert 'name = "portable-answer-quality-primitives"' in project
    assert 'quality-evaluate = "answer_quality.cli:main"' in project
    assert 'quality-adjudicate = "answer_quality.adjudication_cli:main"' in project
    assert 'transport = "http"' in manifest


def test_distribution_declares_only_the_portable_package_namespace():
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'packages = ["answer_quality"' in project
    assert '"app"' not in project
    assert '"scripts"' not in project

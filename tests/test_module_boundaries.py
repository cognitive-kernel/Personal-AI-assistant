from __future__ import annotations

from pathlib import Path

from scripts.check_module_boundaries import scan_module_boundaries, scan_standalone_module_boundaries


def _write(root: Path, relative: str, content: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_allows_imports_from_core_and_contracts(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/__init__.py")
    _write(tmp_path, "modules/beta/__init__.py")
    _write(tmp_path, "core/__init__.py")
    _write(tmp_path, "contracts/__init__.py")
    _write(tmp_path, "modules/alpha/service.py",
           "from app.core.clock import Clock\nfrom app.contracts.events import Event\n")
    count, violations = scan_module_boundaries(tmp_path)
    assert count == 2
    assert violations == []


def test_rejects_absolute_cross_module_imports(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/__init__.py")
    _write(tmp_path, "modules/beta/__init__.py")
    _write(tmp_path, "modules/alpha/service.py", "from app.modules.beta.domain import Item\n")
    count, violations = scan_module_boundaries(tmp_path)
    assert count == 2
    assert len(violations) == 1
    assert "alpha" in violations[0] and "beta" in violations[0]


def test_rejects_relative_cross_module_imports(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/__init__.py")
    _write(tmp_path, "modules/beta/__init__.py")
    _write(tmp_path, "modules/alpha/services/__init__.py")
    _write(tmp_path, "modules/alpha/services/worker.py", "from ...beta.api import run\n")
    count, violations = scan_module_boundaries(tmp_path)
    assert count == 2
    assert len(violations) == 1
    assert "beta" in violations[0]


def test_shared_layer_cannot_import_module_implementation(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/__init__.py")
    _write(tmp_path, "core/runtime.py", "import app.modules.alpha.services\n")
    count, violations = scan_module_boundaries(tmp_path)
    assert count == 1
    assert len(violations) == 1
    assert "shared layer" in violations[0]


def test_standalone_module_allows_own_package_imports(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/pyproject.toml", "[project]\nname='alpha'\n")
    _write(tmp_path, "modules/alpha/README.md", "# alpha\n")
    _write(tmp_path, "modules/alpha/LICENSE", "MIT\n")
    _write(tmp_path, "modules/alpha/tests/test_alpha.py", "from alpha import api\n")
    _write(tmp_path, "modules/alpha/src/alpha/__init__.py")
    _write(tmp_path, "modules/alpha/src/alpha/api.py", "from .domain import Item\n")
    _write(tmp_path, "modules/alpha/src/alpha/domain.py", "class Item: pass\n")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 1
    assert violations == []


def test_standalone_module_rejects_host_and_sibling_package_imports(tmp_path: Path) -> None:
    for name in ("alpha", "beta"):
        _write(tmp_path, f"modules/{name}/pyproject.toml", f"[project]\nname='{name}'\n")
        _write(tmp_path, f"modules/{name}/README.md", f"# {name}\n")
        _write(tmp_path, f"modules/{name}/LICENSE", "MIT\n")
        _write(tmp_path, f"modules/{name}/tests/test_{name}.py")
        _write(tmp_path, f"modules/{name}/src/{name}/__init__.py")
    _write(tmp_path, "modules/alpha/src/alpha/service.py",
           "from app.db import connect\nimport beta\n")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 2
    assert len(violations) == 2
    assert any("host/repository namespace 'app.db'" in item for item in violations)
    assert any("owned by module 'beta'" in item for item in violations)


def test_standalone_module_rejects_relative_import_escape(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/pyproject.toml", "[project]\nname='alpha'\n")
    _write(tmp_path, "modules/alpha/README.md", "# alpha\n")
    _write(tmp_path, "modules/alpha/LICENSE", "MIT\n")
    _write(tmp_path, "modules/alpha/tests/test_alpha.py")
    _write(tmp_path, "modules/alpha/src/alpha/__init__.py")
    _write(tmp_path, "modules/alpha/src/alpha/service.py", "from ..outside import unsafe\n")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 1
    assert len(violations) == 1
    assert "relative import escapes its package" in violations[0]


def test_standalone_module_rejects_host_imports_from_its_own_tests(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/pyproject.toml", "[project]\nname='alpha'\n")
    _write(tmp_path, "modules/alpha/README.md", "# alpha\n")
    _write(tmp_path, "modules/alpha/LICENSE", "MIT\n")
    _write(tmp_path, "modules/alpha/src/alpha/__init__.py")
    _write(tmp_path, "modules/alpha/tests/test_alpha.py", "from app.db import connect\n")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 1
    assert len(violations) == 1
    assert "standalone module test imports host/repository namespace 'app.db'" in violations[0]


def test_standalone_module_rejects_sibling_imports_from_its_own_tests(tmp_path: Path) -> None:
    for name in ("alpha", "beta"):
        _write(tmp_path, f"modules/{name}/pyproject.toml", f"[project]\nname='{name}'\n")
        _write(tmp_path, f"modules/{name}/README.md", f"# {name}\n")
        _write(tmp_path, f"modules/{name}/LICENSE", "MIT\n")
        _write(tmp_path, f"modules/{name}/src/{name}/__init__.py")
    _write(tmp_path, "modules/alpha/tests/test_alpha.py", "from beta import api\n")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 2
    assert len(violations) == 1
    assert "test in module 'alpha' imports package 'beta' owned by module 'beta'" in violations[0]


def test_standalone_module_requires_a_license_file(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/pyproject.toml", "[project]\nname='alpha'\n")
    _write(tmp_path, "modules/alpha/README.md", "# alpha\n")
    _write(tmp_path, "modules/alpha/tests/test_alpha.py")
    _write(tmp_path, "modules/alpha/src/alpha/__init__.py")
    count, violations = scan_standalone_module_boundaries(tmp_path)
    assert count == 1
    assert any("missing required LICENSE" in item for item in violations)

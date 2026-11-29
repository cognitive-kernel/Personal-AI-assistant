from __future__ import annotations

from pathlib import Path

from scripts.check_module_boundaries import scan_module_boundaries


def _write(root: Path, relative: str, content: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_allows_imports_from_core_and_contracts(tmp_path: Path) -> None:
    _write(tmp_path, "modules/alpha/__init__.py")
    _write(tmp_path, "modules/beta/__init__.py")
    _write(tmp_path, "core/__init__.py")
    _write(tmp_path, "contracts/__init__.py")
    _write(
        tmp_path,
        "modules/alpha/service.py",
        "from app.core.clock import Clock\nfrom app.contracts.events import Event\n",
    )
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

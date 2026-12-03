from __future__ import annotations

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

from learning_module.application import learning_service as service
from learning_module.application.ports import (
    LearningPortUnavailable,
    clear_ports,
    configure_ports,
)


def test_learning_service_imports_without_host_or_configured_ports():
    assert callable(service.create_job)
    assert callable(service.run_job)
    assert callable(service.submit_assessment)


def test_learning_service_uses_explicit_ports_when_configured():
    clear_ports()
    configure_ports(db=SimpleNamespace(get_settings=lambda: {"learning_enabled": True}))
    try:
        assert service.get_settings() == {"learning_enabled": True}
    finally:
        clear_ports()


def test_missing_learning_port_fails_with_actionable_error():
    clear_ports()
    with pytest.raises(LearningPortUnavailable, match="configure_ports"):
        service.get_settings()


def test_learning_application_has_no_host_or_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "application" / "learning_service.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)
    assert not any(name.startswith("modules.learning") for name in imported)

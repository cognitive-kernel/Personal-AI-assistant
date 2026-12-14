from __future__ import annotations

import ast
from pathlib import Path

import pytest

from learning_module.domain.prerequisite_graph import (
    prerequisite_ancestors,
    validate_prerequisite_update,
)


def test_prerequisite_ancestors_returns_transitive_dependencies():
    edges = [(2, 1), (3, 2), (4, 3), (4, 5)]
    assert prerequisite_ancestors(4, edges) == {1, 2, 3, 5}


def test_prerequisite_update_rejects_direct_and_transitive_cycles():
    edges = [(2, 1), (3, 2)]
    with pytest.raises(ValueError, match="cycle"):
        validate_prerequisite_update(1, [3], edges)


def test_prerequisite_update_ignores_replaced_outgoing_edges():
    edges = [(1, 2), (2, 3)]
    validate_prerequisite_update(1, [3], edges)


def test_prerequisite_update_accepts_independent_branches():
    edges = [(2, 1), (4, 3)]
    validate_prerequisite_update(5, [1, 3], edges)


def test_prerequisite_graph_has_no_host_or_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "domain" / "prerequisite_graph.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)

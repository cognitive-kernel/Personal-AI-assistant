from __future__ import annotations

import ast
from pathlib import Path

from learning_module.domain.quality_diagnostics import evaluate_learning_value


def test_learning_quality_diagnostic_is_owned_and_deterministic():
    lesson = (
        "SQL Server uses indexes to improve database query performance. "
        "For example, a clustered index stores rows in key order. "
        "Because the query optimizer can seek the index, the database reads fewer pages. "
        "Therefore, a selective index can reduce query latency."
    )
    questions = [
        "What is the purpose of an index in SQL Server?",
        "How does a clustered index organize database rows?",
        "Why can an index reduce query latency?",
    ]
    answers = [
        "An index helps the database locate matching rows with fewer page reads.",
        "A clustered index stores table rows in the order of its key.",
        "The optimizer can seek selective index entries instead of scanning every row.",
    ]
    outcomes = [
        "Explain how an index changes data access.",
        "Distinguish clustered and nonclustered indexes.",
        "Describe when an index can reduce query latency.",
    ]
    result = evaluate_learning_value(lesson, questions, answers, outcomes)
    assert result["accepted"] is True
    assert result["score"] >= 75


def test_learning_quality_package_has_no_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "domain" / "quality_diagnostics.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)
    assert not any("modules.quality" in name for name in imported)

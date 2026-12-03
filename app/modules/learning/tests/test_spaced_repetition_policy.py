from __future__ import annotations

import ast
from pathlib import Path

import pytest

from learning_module.domain.spaced_repetition import (
    rating_for_assessment_score,
    schedule_after_review,
)


@pytest.mark.parametrize(
    ("previous", "rating", "expected"),
    [
        ((0, 0, 2.5), 4, (1, 1, 2.6)),
        ((1, 1, 2.6), 4, (2, 6, 2.7)),
        ((2, 6, 2.6), 5, (3, 16, 2.7)),
        ((3, 15, 2.6), 2, (0, 1, 2.4)),
    ],
)
def test_spaced_repetition_schedule_is_deterministic(previous, rating, expected):
    assert schedule_after_review(*previous, rating) == expected


@pytest.mark.parametrize(
    ("score", "rating"),
    [(0, 0), (39.99, 0), (40, 2), (60, 3), (80, 4), (90, 5), (100, 5)],
)
def test_assessment_scores_map_to_bounded_review_ratings(score, rating):
    assert rating_for_assessment_score(score) == rating


@pytest.mark.parametrize("bad_score", [True, float("nan"), -1, 101, "80"])
def test_assessment_score_mapping_rejects_invalid_values(bad_score):
    with pytest.raises(ValueError):
        rating_for_assessment_score(bad_score)


def test_spaced_repetition_domain_has_no_host_or_cross_module_imports():
    module_root = Path(__file__).resolve().parents[1]
    source = (module_root / "domain" / "spaced_repetition.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.append(node.module or "")
    assert not any(name == "app" or name.startswith("app.") for name in imported)

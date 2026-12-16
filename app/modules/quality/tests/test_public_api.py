from pathlib import Path

from app.modules.quality import (
    DATASET_VERSION,
    DEFAULT_DATASET,
    evaluate_answer_surface,
    build_worksheet,
    load_cases,
    normalize_text,
    summarize_surface_results,
)


def test_quality_host_facades_are_available_from_public_package_api():
    assert isinstance(DATASET_VERSION, str)
    assert isinstance(DEFAULT_DATASET, Path)
    assert DEFAULT_DATASET.name == "cases.jsonl"
    assert callable(load_cases)
    assert callable(evaluate_answer_surface)
    assert callable(build_worksheet)
    assert callable(normalize_text)
    assert callable(summarize_surface_results)

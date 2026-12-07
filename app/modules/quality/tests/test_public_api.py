from app.modules.quality import (
    DATASET_VERSION,
    DEFAULT_DATASET,
    evaluate_answer_surface,
    load_cases,
    normalize_text,
    summarize_surface_results,
)


def test_quality_host_facades_are_available_from_public_package_api():
    assert isinstance(DATASET_VERSION, str)
    assert isinstance(DEFAULT_DATASET, (list, tuple))
    assert callable(load_cases)
    assert callable(evaluate_answer_surface)
    assert callable(normalize_text)
    assert callable(summarize_surface_results)

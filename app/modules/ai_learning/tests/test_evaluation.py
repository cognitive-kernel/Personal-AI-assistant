from app.modules.ai_learning.evaluation import (
    evaluate_answer, evaluate_retrieval_case, normalize_text,
)


def test_persian_arabic_normalization_is_deterministic():
    assert normalize_text("يَك كتاب، آزمون!") == normalize_text("یک کتاب آزمون")


def test_retrieval_evaluation_reports_expected_hits_and_forbidden_leaks():
    result = evaluate_retrieval_case([{"chunk_id": 10}, {"chunk_id": 11}], expected_ids=[10], forbidden_ids=[12])
    assert result["passed"] is True
    assert result["recall"] == 1.0


def test_answer_evaluation_is_deterministic_and_reports_missing_concepts():
    result = evaluate_answer("این پاسخ شامل مفهوم اصلی و توضیح کافی است.", expected_concepts=["مفهوم اصلی"])
    assert result["passed"] is True
    assert result == evaluate_answer("این پاسخ شامل مفهوم اصلی و توضیح کافی است.", expected_concepts=["مفهوم اصلی"])
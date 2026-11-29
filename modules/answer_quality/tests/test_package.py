from answer_quality import DEFAULT_DATASET, evaluate_answer_surface, load_cases, summarize_surface_results


def test_package_loads_its_own_bilingual_dataset():
    cases = load_cases()
    assert DEFAULT_DATASET.is_file()
    assert {case["language"] for case in cases} == {"fa", "en"}


def test_public_evaluation_api_works_without_host_application():
    case = {
        "id": "sample", "language": "en",
        "expected_concepts": ["source provenance"],
        "must_not_claim": ["retrieval proves truth"],
    }
    result = evaluate_answer_surface(case, "Check source provenance.", [])
    assert result["surface_matched_concepts"] == ["source provenance"]
    summary = summarize_surface_results([result])
    assert summary["case_count"] == 1

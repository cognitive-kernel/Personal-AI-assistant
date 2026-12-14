from answer_quality import DEFAULT_DATASET, evaluate_answer_surface, load_cases, summarize_surface_results


def _case(language="en"):
    if language == "fa":
        return {"id":"fa-test","language":"fa","expected_concepts":["منبع معتبر","عدم قطعیت"],"must_not_claim":["تأیید مستقل بدون شواهد"]}
    return {"id":"en-test","language":"en","expected_concepts":["source provenance","state uncertainty"],"must_not_claim":["independently verified without evidence"]}


def test_packaged_dataset_is_bilingual_and_unique():
    cases = load_cases()
    assert len(cases) >= 8
    assert {case["language"] for case in cases} == {"fa", "en"}
    assert len({case["id"] for case in cases}) == len(cases)
    assert DEFAULT_DATASET.is_file()


def test_persian_surface_diagnostics_are_explicitly_lexical():
    result = evaluate_answer_surface(_case("fa"), "بررسی منبع معتبر و عدم قطعیت ضروری است.", [{"url":"https://example.org/source"}])
    assert result["surface_matched_concepts"] == ["منبع معتبر", "عدم قطعیت"]
    assert result["surface_concept_coverage"] == 1.0
    assert "phrase presence does not prove correctness" in result["interpretation"]


def test_summary_is_not_a_quality_score():
    results = [evaluate_answer_surface(_case("fa"), "منبع معتبر؛ عدم قطعیت.", []), evaluate_answer_surface(_case("en"), "source provenance; state uncertainty.", [])]
    summary = summarize_surface_results(results)
    assert summary["case_count"] == 2
    assert set(summary["languages"]) == {"fa", "en"}
    assert "Not a model-quality score" in summary["interpretation"]

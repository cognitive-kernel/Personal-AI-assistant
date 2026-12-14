from knowledge.claim_test_coverage import CLAIM_TEST_COVERAGE_VERSION, evaluate_claim_test_coverage, extract_candidate_claims


def test_claim_ids_are_stable_and_match_sentence_boundaries():
    content = "First claim with enough meaningful words to be tracked.\nSecond claim also long enough for the review matrix."
    assert extract_candidate_claims(content, 7) == [
        {"claim_id": "7:1", "text": "First claim with enough meaningful words to be tracked."},
        {"claim_id": "7:2", "text": "Second claim also long enough for the review matrix."},
    ]


def test_each_claim_requires_explicit_test_mapping():
    report = evaluate_claim_test_coverage(["C1", "C2"], [{"test": "check-first", "claim_ids": ["C1"]}])
    assert report["version"] == CLAIM_TEST_COVERAGE_VERSION
    assert report["complete"] is False
    assert report["missing_claim_ids"] == ["C2"]


def test_complete_mapping_does_not_claim_semantic_adequacy():
    report = evaluate_claim_test_coverage(["C1"], [{"test": "check-first", "claim_ids": ["C1"]}])
    assert report["complete"] is True
    assert report["semantic_test_adequacy_independently_verified"] is False

from pathlib import Path
from knowledge.scripts.run_acceptance_eval import evaluate_dataset


def test_versioned_multidomain_benchmark_has_zero_false_acceptance():
    dataset = Path(__file__).resolve().parents[1] / "benchmarks" / "v1" / "cases.jsonl"
    report = evaluate_dataset(dataset)
    assert report["benchmark_id"] == "claim-test-coverage-v1"
    assert report["case_count"] == 10
    assert report["passed_cases"] == 10
    assert report["domain_count"] == 5
    assert report["confusion"]["false_acceptance_rate"] == 0.0
    assert report["confusion"]["false_rejection_rate"] == 0.0

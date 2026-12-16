import hashlib
import json

import pytest

from app.modules.quality.adjudication_cli import main
from app.modules.quality.application.human_adjudication import build_worksheet


def _dataset(path):
    cases = [
        {
            "id": "en-case", "language": "en", "prompt": "What is a database index?",
            "expected_concepts": ["lookup performance"], "evidence_policy": "Use reliable sources.",
            "must_not_claim": ["indexes are always free"],
        },
        {
            "id": "fa-case", "language": "fa", "prompt": "شاخص پایگاه داده چیست؟",
            "expected_concepts": ["سرعت جست‌وجو"], "evidence_policy": "از منبع معتبر استفاده کن.",
            "must_not_claim": ["هزینهٔ نگهداری ندارد"],
        },
    ]
    path.write_text(
        "".join(json.dumps(case, ensure_ascii=False) + "\n" for case in cases),
        encoding="utf-8",
    )
    return cases


def _report(dataset, cases):
    digest = hashlib.sha256(dataset.read_bytes()).hexdigest()
    return {
        "report_schema_version": 1,
        "dataset_sha256": digest,
        "created_at_utc": "2026-10-16T00:00:00Z",
        "code_commit": "a" * 40,
        "model": {"configured_name": "local-model", "manifest_digest": "sha256:" + "b" * 64},
        "run_status": "completed",
        "case_count": len(cases),
        "completed_count": len(cases),
        "failed_count": 0,
        "results": [
            {
                "case_id": case["id"], "language": case["language"],
                "generation_status": "completed", "answer": "synthetic answer",
                "source_urls": ["https://example.invalid/source"],
                "source_count": 1, "surface_matched_concepts": [],
                "surface_missing_concepts": case["expected_concepts"],
                "prohibited_phrase_hits": [], "expected_language_script_present": True,
            }
            for case in cases
        ],
        "source_snapshots": [
            {
                "case_id": case["id"],
                "sources": [{
                    "url": "https://example.invalid/source",
                    "title": "Synthetic example",
                    "content_sha256": "c" * 64,
                }],
            }
            for case in cases
        ],
    }


def test_builder_binds_exact_dataset_and_leaves_all_ratings_unset(tmp_path):
    dataset = tmp_path / "cases.jsonl"
    cases = _dataset(dataset)
    worksheet = build_worksheet(_report(dataset, cases), dataset_path=dataset)

    assert worksheet["worksheet_schema_version"] == 1
    assert worksheet["rubric_version"] == "v1"
    assert worksheet["created_for_report"]["dataset_sha256"] == hashlib.sha256(dataset.read_bytes()).hexdigest()
    assert len(worksheet["cases"]) == 2
    assert {case["language"] for case in worksheet["cases"]} == {"fa", "en"}
    assert all(case["answer_available"] for case in worksheet["cases"])
    assert all(case["adjudication"]["factual_correctness"] is None for case in worksheet["cases"])
    assert "score" not in worksheet
    assert worksheet["rubric_fields"]["source_support"]


def test_builder_rejects_dataset_hash_mismatch(tmp_path):
    dataset = tmp_path / "cases.jsonl"
    cases = _dataset(dataset)
    report = _report(dataset, cases)
    report["dataset_sha256"] = "0" * 64

    with pytest.raises(ValueError, match="hash"):
        build_worksheet(report, dataset_path=dataset)


def test_builder_rejects_duplicate_and_unknown_result_ids(tmp_path):
    dataset = tmp_path / "cases.jsonl"
    cases = _dataset(dataset)
    report = _report(dataset, cases)
    report["results"][1]["case_id"] = report["results"][0]["case_id"]

    with pytest.raises(ValueError, match="duplicate or unknown"):
        build_worksheet(report, dataset_path=dataset)


def test_builder_rejects_invalid_source_digest_and_unhashable_status(tmp_path):
    dataset = tmp_path / "cases.jsonl"
    cases = _dataset(dataset)
    report = _report(dataset, cases)
    report["source_snapshots"][0]["sources"][0]["content_sha256"] = "z" * 64

    with pytest.raises(ValueError, match="source metadata"):
        build_worksheet(report, dataset_path=dataset)

    report = _report(dataset, cases)
    report["results"][0]["generation_status"] = ["completed"]
    with pytest.raises(ValueError, match="generation status"):
        build_worksheet(report, dataset_path=dataset)


def test_portable_cli_writes_local_worksheet_and_emits_only_summary(tmp_path, capsys):
    dataset = tmp_path / "cases.jsonl"
    cases = _dataset(dataset)
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(_report(dataset, cases)), encoding="utf-8")
    output = tmp_path / "review.json"

    result = main([
        "--report", str(report_path),
        "--dataset", str(dataset),
        "--output", str(output),
    ])

    assert result == 0
    worksheet = json.loads(output.read_text(encoding="utf-8"))
    assert worksheet["interpretation"].startswith("This is an unscored worksheet")
    summary = json.loads(capsys.readouterr().out)
    assert summary["case_count"] == 2
    assert summary["scored"] is False
    assert "synthetic answer" not in json.dumps(summary)
    assert str(tmp_path) not in json.dumps(summary)

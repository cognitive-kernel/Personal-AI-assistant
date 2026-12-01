import json

from answer_quality.runner import run_evaluation


def _case():
    return {
        "id": "en-runner",
        "language": "en",
        "prompt": "benchmark prompt",
        "expected_concepts": ["source provenance", "state uncertainty"],
        "evidence_policy": "Keep uncertainty explicit.",
        "must_not_claim": ["independently verified without evidence"],
    }


def _dataset(tmp_path):
    path = tmp_path / "cases.jsonl"
    path.write_text("{}\n", encoding="utf-8")
    return path


def test_portable_runner_uses_injected_ports_and_reports_source_discovery_metadata(tmp_path):
    report = run_evaluation(
        cases=[_case()],
        answer_fn=lambda _prompt: "source provenance and state uncertainty",
        dataset_path=_dataset(tmp_path),
        audit_lookup=lambda _question: {
            "source_count": 0,
            "sources_json": "[]",
            "review_status": "no_sources",
            "review_summary_json": json.dumps({
                "error": "source_discovery_failed:SourceFetchError",
            }),
        },
        model_name="test-model",
        model_inventory_fn=lambda: [{
            "name": "test-model", "digest": "sha256:" + "a" * 64,
        }],
        code_commit="test-commit",
        prompt_code_sha256={"prompt.py": "b" * 64},
    )

    result = report["results"][0]
    assert report["run_status"] == "completed"
    assert result["research_review_status"] == "no_sources"
    assert result["source_discovery_status"] == "failed"
    assert result["source_discovery_error_type"] == "SourceFetchError"
    assert result["surface_concept_coverage"] == 1.0
    assert report["model"]["manifest_digest"] == "sha256:" + "a" * 64
    assert report["code_commit"] == "test-commit"


def test_portable_runner_keeps_generation_failure_separate_and_can_redact_answers(tmp_path):
    def fail(_prompt):
        raise RuntimeError("private model detail")

    report = run_evaluation(
        cases=[_case()],
        answer_fn=fail,
        dataset_path=_dataset(tmp_path),
        audit_lookup=lambda _question: (_ for _ in ()).throw(AssertionError("audit must not run")),
        model_name="test-model",
        model_inventory_fn=lambda: [],
        redact_answers=True,
    )

    assert report["run_status"] == "incomplete"
    assert report["generation_failed_count"] == 1
    assert report["surface_diagnostics"] is None
    assert report["results"][0]["generation_error_type"] == "RuntimeError"
    assert "private model detail" not in str(report)


def test_portable_runner_fails_soft_when_optional_audit_port_is_unavailable(tmp_path):
    def unavailable(_question):
        raise OSError("private audit database path")

    report = run_evaluation(
        cases=[_case()],
        answer_fn=lambda _prompt: "source provenance and state uncertainty",
        dataset_path=_dataset(tmp_path),
        audit_lookup=unavailable,
        model_name="test-model",
        model_inventory_fn=lambda: [],
    )

    result = report["results"][0]
    assert result["generation_status"] == "completed"
    assert result["source_audit_status"] == "unavailable"
    assert result["research_audit_error_type"] == "OSError"
    assert result["surface_diagnostic_status"] == "completed"


def test_portable_runner_invokes_optional_report_store(tmp_path):
    saved = []
    report = run_evaluation(
        cases=[_case()],
        answer_fn=lambda _prompt: "source provenance and state uncertainty",
        dataset_path=_dataset(tmp_path),
        audit_lookup=lambda _question: None,
        model_name="test-model",
        model_inventory_fn=lambda: [],
        report_store=lambda value: saved.append(value) or 41,
    )

    assert report["persistence"] == {"status": "saved", "report_id": 41}
    assert len(saved) == 1
    assert saved[0]["run_status"] == "completed"


def test_portable_runner_reports_optional_store_failure_without_leaking_error(tmp_path):
    def fail(_report):
        raise RuntimeError("private database path")

    report = run_evaluation(
        cases=[_case()],
        answer_fn=lambda _prompt: "source provenance and state uncertainty",
        dataset_path=_dataset(tmp_path),
        audit_lookup=lambda _question: None,
        model_name="test-model",
        model_inventory_fn=lambda: [],
        report_store=fail,
    )

    assert report["persistence"] == {"status": "unavailable", "error_type": "RuntimeError"}
    assert "private database path" not in str(report)

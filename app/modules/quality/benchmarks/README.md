# Bilingual answer-quality benchmark

- **Dataset version:** `v1`
- **Cases:** `benchmarks/answer_quality/v1/cases.jsonl`
- **Languages:** Persian (`fa`) and English (`en`)
- **Current scope:** deterministic dataset/schema validation only; this is not a model-quality score.

Each JSONL case defines a prompt, expected concepts, an evidence policy, and claims the assistant must not make. The set targets evidence sufficiency, source conflicts, feedback isolation, and cross-language retrieval/source attribution.

## Validate

Run `pytest tests/test_answer_quality_dataset.py` to validate the dataset contract. Missing, empty, malformed, duplicate-ID, or one-language-only data must fail visibly.

## Evaluation protocol still required

A model-quality run must pin the model identifier/version, prompt/template version, retrieval corpus/index snapshot, runtime settings, and evaluation date. Score each response against expected concepts, prohibited claims, requested-language adherence, and source attribution; report per-language results and the aggregate, with adjudication for ambiguous cases. Do not report a quality score until that runner and a reproducible model run exist. Do not treat dataset validation as answer-quality validation.


## Standalone evaluation CLI

Install and run `quality-evaluate --help`. The module uses versioned HTTP/JSON contracts `quality.answer.v1`, optional `quality.audit.v1`, and `quality.models.v1`; it no longer requires a Host import for its packaged CLI. Example:

```bash
quality-evaluate --answer-endpoint http://127.0.0.1:8082/v1/quality/answer --models-endpoint http://127.0.0.1:11434/api/tags --model local-model --output reports/answer-quality-v1.json --redact-answers
```

The audit endpoint is optional. Timeouts are bounded and response bodies are capped. Endpoint providers must enforce authentication and bind to loopback or a trusted private network. The report may contain raw answers unless `--redact-answers` is used. History storage is redacted and can be disabled with `--no-persist`.

Automatic checks are lexical diagnostics only; they do not prove semantic correctness or constitute a model-quality score. Human review is required.

## Legacy note

`scripts/run_answer_quality_eval.py` remains a repository-level legacy Host adapter for the live Research pipeline and human-adjudication workflow. It is not included in the distributable Quality package and is not imported by the module. The independent package is declared `standalone=true`; Windows packaging is still validated by CI on each supported runner.

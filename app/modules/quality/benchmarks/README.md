# Bilingual answer-quality benchmark

- **Dataset version:** `v1`
- **Cases:** `benchmarks/answer_quality/v1/cases.jsonl`
- **Languages:** Persian (`fa`) and English (`en`)
- **Current scope:** deterministic dataset/schema validation and lexical diagnostics only; this is not a model-quality score.

Each JSONL case defines a prompt, expected concepts, an evidence policy, and claims the assistant must not make. The set targets evidence sufficiency, source conflicts, feedback isolation, and cross-language retrieval/source attribution.

## Validate

Run `pytest tests/test_answer_quality_dataset.py` to validate the dataset contract. Missing, empty, malformed, duplicate-ID, or one-language-only data must fail visibly.

## Evaluation protocol still required

A model-quality run must pin the model identifier/version, prompt/template version, retrieval corpus/index snapshot, runtime settings, and evaluation date. Score each response against expected concepts, prohibited claims, requested-language adherence, and source attribution; report per-language results and the aggregate, with adjudication for ambiguous cases. Do not report a quality score until reproducible model runs and human adjudication exist. Dataset validation is not answer-quality validation.

## Standalone evaluation CLI

Install and run `quality-evaluate --help`. The module uses versioned HTTP/JSON contracts `quality.answer.v1`, optional `quality.audit.v1`, and `quality.models.v1`. Redirects are rejected; plain HTTP is loopback-only; remote endpoints must use HTTPS.

```bash
quality-evaluate --answer-endpoint http://127.0.0.1:8082/v1/quality/answer --models-endpoint http://127.0.0.1:11434/api/tags --model local-model --output reports/answer-quality-v1.json --redact-answers
```

Raw answers may appear in the report unless `--redact-answers` is used. History storage is redacted and can be disabled with `--no-persist`. Automatic checks are lexical diagnostics only; they do not prove semantic correctness. Human review is required.

The repository-level `scripts/run_answer_quality_eval.py` remains a Host adapter and is not included in the distributable package. The module manifest remains `standalone=false` until integration acceptance is complete.


## Human adjudication worksheet

After a report is generated, run `quality-adjudicate --report reports/answer-quality-v1.json --output reports/human-review.json`. The command verifies the exact dataset SHA-256, creates an unscored worksheet, and prints only counts and the output filename. The worksheet itself contains prompts, available answers, and source URLs; keep it local and never commit or log its contents. No model is called and no aggregate score is calculated.

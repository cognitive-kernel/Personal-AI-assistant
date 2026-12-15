# Quality primitives module

## Scope and current acceptance state

Quality is an independently installable Python package. It owns versioned Persian/English benchmark data, strict dataset validation, lexical answer-surface diagnostics, deterministic lesson-structure diagnostics, a portable benchmark runner, versioned HTTP adapters, and private redacted SQLite run history.

The core package has no third-party runtime dependencies (Python >=3.10; standard library only). Its source does not import the application Host or sibling modules. The module manifest deliberately keeps `standalone = false` until the new CLI, HTTP boundary, Host consumers, and integration acceptance are verified on the current main-based branch.

The module does not claim semantic or factual verification. Lexical diagnostics are triage signals only and must never be represented as a model-quality score.

## Install and test

From this directory:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

The distribution exposes the `answer_quality` import package and `quality-evaluate` console command. Benchmark JSONL fixtures are packaged as data; no repository root or Host installation is required.

## Standalone execution contract

The CLI communicates with services through versioned HTTP/JSON contracts:

- Answer generation: POST JSON `{"contract":"quality.answer.v1","prompt":"..."}`; response `{"answer":"..."}`.
- Audit lookup (optional): POST JSON `{"contract":"quality.audit.v1","question":"..."}`; response is an audit metadata object or JSON `null`.
- Model inventory: GET the configured endpoint with `X-Quality-Contract: quality.models.v1`; response is a list of model objects or `{"models":[...]}`.

Example:

```bash
quality-evaluate \
  --answer-endpoint http://127.0.0.1:8082/v1/quality/answer \
  --models-endpoint http://127.0.0.1:11434/api/tags \
  --model local-model \
  --output reports/quality-v1.json \
  --redact-answers
```

The audit endpoint is optional. Timeouts are bounded and response bodies are capped. Redirects are rejected. Plain HTTP is permitted only for loopback endpoints; remote endpoints must use HTTPS. Credentials, query strings, and fragments are not accepted in endpoint URLs. Endpoint providers remain responsible for authentication and authorization.

## Public Python API

- `load_cases` validates the packaged JSONL benchmark.
- `evaluate_answer_surface` and `summarize_surface_results` return lexical diagnostics only.
- `run_evaluation` executes with explicit callable ports for in-process library consumers; the standalone CLI supplies these ports using module-owned HTTP adapters.
- `evaluate_learning_value` provides a deterministic bilingual lesson-structure heuristic. Its score is advisory only and is never factual verification or an automatic retention decision.

## Data ownership

Quality owns its SQLite database via `QUALITY_DB_PATH` (default: `~/.quality/quality.sqlite3`). It has a private connection lifecycle, checksummed migration history, fail-closed handling of untracked schemas, and a redacted `quality_runs` table. Report storage omits raw answer and prompt fields. Use `--no-persist` to disable history storage.

## Host compatibility adapter

The repository-level `scripts/run_answer_quality_eval.py` remains a legacy Host orchestration entry point for the application's live Research pipeline and human-adjudication workflow. It is not part of the Quality distribution and is not imported by the module. New consumers should use the installable package and versioned HTTP interfaces.

## Acceptance

Packaging tests install into an isolated target and import from Python isolated mode. Architecture tests reject imports of Host or other repository modules. Independent Linux/Windows tests, Host consumer review, and full-project integration are separate acceptance gates. Do not set `standalone = true` based on package tests alone.

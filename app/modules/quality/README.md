# Quality primitives module

## Scope and current acceptance state

Quality is an independently installable Python package. It owns versioned Persian/English benchmark data, strict dataset validation, lexical answer-surface diagnostics, deterministic lesson-structure diagnostics, a portable benchmark runner, versioned HTTP adapters, and private redacted SQLite run history.

The core package has no third-party runtime dependencies (Python >=3.10; standard library only). Its source does not import the application Host or sibling modules. The module manifest is `standalone = true` after the independent CLI/HTTP boundary, Linux/Windows clean install, Host runner compatibility and integration acceptance passed on the current main-based branch.

The module does not claim semantic or factual verification. Lexical diagnostics are triage signals only and must never be represented as a model-quality score.

## Install and test

From this directory:

```bash
python -m pip install .
quality-evaluate --help
quality-adjudicate --help
python -m pytest tests
```

The distribution exposes the `answer_quality` import package plus `quality-evaluate` and `quality-adjudicate` console commands. Benchmark JSONL fixtures are packaged as data; no repository root or Host installation is required.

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
- `build_worksheet` creates an unscored human-review worksheet bound to the exact dataset hash; it does not calculate an aggregate model-quality score.

## Data ownership

Quality owns its SQLite database via `QUALITY_DB_PATH` (default: `~/.quality/quality.sqlite3`). It has a private connection lifecycle, checksummed migration history, fail-closed handling of untracked schemas, and a redacted `quality_runs` table. Report storage omits raw answer and prompt fields. Use `--no-persist` to disable history storage.

## Host compatibility adapter

The repository-level `scripts/run_answer_quality_eval.py` remains a Host orchestration entry point for the application's live Research pipeline. It is not part of the Quality distribution. The human-adjudication builder and CLI are owned by this package and do not import Host, Chat, or Ollama. The repository-level `scripts/create_human_adjudication.py` remains a compatibility wrapper only.

## Acceptance

Packaging tests install into an isolated target and import from Python isolated mode. Architecture tests reject imports of Host or other repository modules. Independent Linux/Windows tests and the focused Host runner compatibility test are complete. Full-project integration remains deferred until all 17 modules are independently accepted and merged.


## Human adjudication

After creating a report, generate a local review worksheet with:

```bash
quality-adjudicate --report reports/answer-quality-report.json --output reports/human-review.json
```

The worksheet includes prompts, available answers, and source URLs; these may be sensitive. Keep it local, do not commit it, and do not print its contents in logs. The command prints only a summary. It never calls a model and never computes an aggregate score. The exact dataset hash must match the report.

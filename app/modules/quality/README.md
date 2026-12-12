# Quality primitives module

## Scope and status

Quality is a **standalone, independently installable module**. It owns versioned Persian/English benchmark data, strict dataset validation, lexical answer-surface diagnostics, deterministic lesson-structure diagnostics, a portable benchmark runner, its HTTP integration adapters, and its private redacted SQLite run history.

The distributable package has no third-party runtime dependencies (Python >=3.10; standard library only). It does not import the application Host, Chat, Ollama, or any sibling module. Its public boundary is the Python API and the versioned HTTP/JSON contracts below.

The module does not claim semantic or factual verification. Its lexical diagnostics are triage signals only and must never be represented as a model-quality score.

## Install

From this directory:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

The wheel exposes the `answer_quality` import package and the `quality-evaluate` console command. The benchmark JSONL is packaged as data; no repository root or Host installation is required.

## Standalone execution contract

The CLI communicates with external services only through versioned HTTP/JSON contracts. It does not import Host, Chat, Ollama clients, or another internal module.

- Answer generation: POST JSON `{ "contract": "quality.answer.v1", "prompt": "..." }`; response `{ "answer": "..." }`.
- Audit lookup (optional): POST JSON `{ "contract": "quality.audit.v1", "question": "..." }`; response is an audit metadata object or JSON `null`.
- Model inventory: GET the configured endpoint with `X-Quality-Contract: quality.models.v1`; response is either a list of model objects or `{ "models": [...] }`.

Example:

```bash
quality-evaluate \
  --answer-endpoint http://127.0.0.1:8082/v1/quality/answer \
  --models-endpoint http://127.0.0.1:11434/api/tags \
  --audit-endpoint http://127.0.0.1:8083/v1/quality/audit \
  --model local-model \
  --output reports/quality-v1.json \
  --redact-answers
```

All endpoints are explicit configuration; the audit endpoint is optional. HTTP timeouts are bounded and response bodies are capped. Integration errors expose the error class, not response bodies, credentials, or private paths. The endpoint provider is responsible for authentication, authorization, network binding, and implementing the documented contract. Do not expose unauthenticated endpoints beyond loopback or a trusted private network.

## Public Python API

- `load_cases` validates the packaged JSONL benchmark.
- `evaluate_answer_surface` and `summarize_surface_results` return lexical diagnostics only.
- `run_evaluation` executes with explicit callable ports for in-process library consumers; the standalone CLI supplies these ports using the module-owned HTTP adapters, so Host code is not required.
- `evaluate_learning_value` provides a deterministic bilingual lesson-structure heuristic. Its score is advisory only and is never factual verification or an automatic retention decision.

## Data ownership

Quality owns its SQLite database via `QUALITY_DB_PATH` (default: `~/.quality/quality.sqlite3`). It has a private connection lifecycle, checksummed migration history, fail-closed handling of untracked schemas, and a redacted `quality_runs` table. Report storage omits raw answer and prompt fields. Use `--no-persist` to disable history storage.

## Host compatibility adapter

The repository-level `scripts/run_answer_quality_eval.py` is a legacy Host orchestration entry point retained for backward compatibility with the application's live research pipeline and human-adjudication workflow. It is **not part of the Quality distribution**, is not imported by the Quality package, and does not weaken the module's standalone contract. New consumers must use the installable package and its versioned HTTP interfaces. The Host adapter remains an optional integration owned by the application layer.

## Tests and acceptance

Run `python -m pytest tests` from this directory. Packaging tests install into an isolated target and import from Python isolated mode. Architecture tests reject imports of Host or other in-repository modules. CI validates the distributable package independently; the full repository's unrelated Host tests are tracked separately from the Quality module's acceptance gate.

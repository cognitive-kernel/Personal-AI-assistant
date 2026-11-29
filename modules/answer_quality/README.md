# Answer Quality module

Standalone Python package for validating the bilingual benchmark dataset and producing deterministic lexical diagnostics. It has no runtime dependency on the host application, FastAPI, a database, Ollama, or network services.

## Install

```bash
python -m pip install .
```

## Use

```python
from answer_quality import load_cases, evaluate_answer_surface, summarize_surface_results

cases = load_cases()
result = evaluate_answer_surface(cases[0], "...", [])
summary = summarize_surface_results([result])
```

Dataset is package-owned and loaded relative to the installed package. Pass an explicit path to `load_cases(path)` to validate another JSONL dataset.

## Validate and build

```bash
python -m pip install . pytest build
python -m pytest tests
python -m build --wheel
```

The indicators are lexical diagnostics only; they do not establish semantic correctness or model quality.

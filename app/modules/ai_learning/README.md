# AI Learning module

This package is the portable boundary for AI Learning capabilities. Install the package with `python -m pip install .` from this directory and import its public evaluation/configuration APIs from `ai_learning`.

## Owned resources

- Private SQLite store, checksummed migrations, and fail-closed schema validation.
- Environment-based feature gates and configurable database path.
- Browser-extension assets under `assets/browser_extension/`.
- Dashboard assets under `assets/dashboard/`.

The host application's current FastAPI routes, browser worker, service orchestration, and model-provider integration are still adapters outside this portable package. They are not represented as standalone capabilities until their host dependencies have been removed or injected through explicit interfaces.

## Database

The module owns its SQLite database. Configure `AI_LEARNING_DB_PATH`; the default is `data/ai_learning.db`. The host adapter may initialize this store, but it must not substitute the host application's general database.

## Install and verify

```bash
python -m pip install .
python -m pytest tests
```

The package's deterministic evaluation metrics are regression signals, not proof of factual correctness. Browser assets are packaged resources; their presence does not imply that browser automation is independently installable.

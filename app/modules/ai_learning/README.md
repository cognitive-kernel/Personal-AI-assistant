# AI Learning module

> **Release status:** `standalone = false`. The package core is now installable without FastAPI/Pydantic or browser dependencies. Host composition and repository-level acceptance remain separate release gates; the Host adapter still composes local services and is not part of this distribution.

This package owns the portable AI Learning service, configuration, evaluation, pinned source transport, private database, browser automation, API and dashboard assets. Distribution: `portable-ai-learning`; import package: `ai_learning`; Python: `>=3.10`.

## Installation and optional capabilities

The core has no mandatory third-party runtime dependencies. Install core with `python -m pip install .`. Install only the required optional capability:

- HTTP routes: `python -m pip install '.[http]'`
- Standalone ASGI server: `python -m pip install '.[server]'`
- Tests: `python -m pip install '.[test]'`
- Browser automation: `python -m pip install '.[browser]'`

FastAPI, Pydantic, Uvicorn, HTTP test clients and Playwright are not required for core import, evaluation or private database operations.

## Owned resources

- Course, topic, lesson, run, content-version, and source-validation use cases in service.py.
- Visible browser worker and managed Chromium provisioning in browser_automation.py and browser_runtime.py.
- Module-owned startup recovery and periodic orphan-recovery lifecycle in application/lifecycle.py; Host and standalone ASGI startup use the same public start/stop API.
- Optional FastAPI routes and dashboard UI in routes.py and ui.py, protected by the module-owned loopback security boundary.
- Bounded chat-context retrieval and query tracing in integration.py.
- Pinned HTTP/HTTPS transport that preserves hostname verification while connecting to validated IPs.
- Private SQLite store, checksummed migrations, and fail-closed schema validation.
- Environment-based feature gates and configurable database path.
- Module-owned Ollama embedding client using `AI_LEARNING_OLLAMA_BASE_URL`, `AI_LEARNING_OLLAMA_EMBEDDING_MODEL`, and `AI_LEARNING_OLLAMA_TIMEOUT_SECONDS`; defaults target loopback Ollama and fail closed when unavailable.
- Browser-extension assets under `assets/browser_extension/`.
- Dashboard assets under `assets/dashboard/`.

The package owns its FastAPI routes, dashboard UI, loopback security, startup recovery, and periodic orphan-recovery scheduler; the Host only mounts the routers and starts/stops the public lifecycle API. `ai_learning.api.app:create_app` also exposes a Host-free ASGI application, and the optional `server` extra provides the `portable-ai-learning` command bound to loopback. The visible-browser worker and managed Chromium provisioning are included in this package. Host settings and embedding providers may be injected through service.configure_runtime, but neither is required: standalone mode reads its own environment settings and uses the module-owned Ollama HTTP embedding adapter. The module does not import Host database, Host Ollama, or Host network code.

## Database

The module owns its SQLite database. Configure `AI_LEARNING_DB_PATH`; the default is `data/ai_learning.db`. The host adapter may initialize this store, but it must not substitute the host application's general database.

## Install and verify

```bash
python -m pip install .
python -m pytest tests
```

The package's deterministic evaluation metrics are regression signals, not proof of factual correctness. Browser assets are packaged resources, and Playwright/Chromium are optional runtime requirements only when visible-browser automation is enabled.


## Internal layout

- `domain/`: feature gates and deterministic evaluation.
- `application/`: learning use cases and retrieval integration ports.
- `adapters/`: visible browser automation, managed browser runtime and pinned HTTP transport.
- `infrastructure/`: private SQLite store and migrations.
- `api/`: module-owned HTTP routes and dashboard UI.
- `assets/`: module-owned browser extension and dashboard resources.
- Root-level modules remain compatibility facades.

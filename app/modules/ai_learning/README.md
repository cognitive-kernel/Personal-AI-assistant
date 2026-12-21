# AI Learning module

**Release status: `standalone = true`.** The package has passed clean-install and isolated tests on Linux/Windows, Host route/reset/queue consumer tests on Linux/Windows, and the repository module-boundary and dependency audits. Host composition remains outside the package and passes only serializable Ollama settings through the compatibility adapter; the core package does not import Host code or require an in-process Host embedding callable.

This package owns the portable AI Learning service, configuration, evaluation, pinned source transport, private database, browser automation, API and dashboard assets.

## Package and install

- Distribution: `portable-ai-learning`
- Import package: `ai_learning`
- Python: `>=3.10`
- Core runtime dependencies: none

Install the core from this directory:

```bash
python -m pip install .
```

Optional extras:
- HTTP routes: `python -m pip install '.[http]'`
- Standalone ASGI server: `python -m pip install '.[server]'`
- Tests: `python -m pip install '.[test]'`
- Playwright browser automation: `python -m pip install '.[browser]'`

Playwright/Chromium are not required for package installation, import, evaluation or non-browser service operations. The managed browser bootstrap is used only when visible-browser automation is enabled.

## Owned resources

- Course, topic, lesson, run, content-version and source-validation use cases.
- Visible browser worker and managed Chromium provisioning.
- Optional FastAPI routes and dashboard UI, protected by the module-owned loopback security boundary.
- Bounded chat-context retrieval and query tracing.
- Pinned HTTP/HTTPS transport that preserves hostname verification while connecting to validated IPs.
- Private SQLite store, checksummed migrations and fail-closed schema validation.
- Environment-based feature gates and configurable database path.
- Module-owned Ollama embedding HTTP client using `AI_LEARNING_OLLAMA_BASE_URL`, `AI_LEARNING_OLLAMA_EMBEDDING_MODEL` and `AI_LEARNING_OLLAMA_TIMEOUT_SECONDS`.
- Browser-extension assets under `assets/browser_extension/`.
- Dashboard assets under `assets/dashboard/`.

## Standalone API and security

`ai_learning.api.app:create_app` builds a Host-free ASGI application. The optional `server` extra provides the `portable-ai-learning` command, which binds to `127.0.0.1:8010`; remote binding is unsupported. The module-owned API security dependency rejects non-loopback clients.

The standalone application initializes only the AI Learning-owned SQLite database and uses module-owned environment configuration and Ollama HTTP embedding adapter. The Host compatibility shim in `app/ai_learning` copies serializable Ollama settings from Host configuration into `AI_LEARNING_OLLAMA_*` environment variables; it does not pass a Host embedding callable into the package. The optional `service.configure_runtime` dependency-injection hook remains available to external consumers, but is not required for standalone operation.

## Database

The module owns its SQLite database. Configure `AI_LEARNING_DB_PATH`; the default is `data/ai_learning.db`. The Host adapter may initialize this store, but it must not substitute the Host application's general database.

## Install and verify

```bash
python -m pip install '.[test]'
python -m pytest -q tests
```

The package's deterministic evaluation metrics are regression signals, not proof of factual correctness. Browser assets are packaged resources, and Playwright/Chromium are optional runtime requirements only when visible-browser automation is enabled.

## Internal layout

- `domain/`: feature gates and deterministic evaluation.
- `application/`: learning use cases and retrieval integration ports.
- `adapters/`: visible browser automation, managed browser runtime, Ollama HTTP and pinned network transport.
- `infrastructure/`: private SQLite store and migrations.
- `api/`: module-owned HTTP routes, standalone ASGI app and dashboard UI.
- `assets/`: module-owned browser extension and dashboard resources.
- Root-level modules remain compatibility facades.

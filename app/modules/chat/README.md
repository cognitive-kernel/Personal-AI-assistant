# Chat module

This package owns conversation history, response feedback, and privacy-preserving research audit persistence. It uses only the Python standard library and can run independently.

## Standalone installation

From a clean project, copy this folder and run `python -m pip install .` inside it. The installed import package is `chat` and has no third-party Python dependencies. The source-tree import remains `app.modules.chat` for integration with this repository.

## Standalone use

Set `CHAT_MODULE_DB_PATH` and optionally `CHAT_MODULE_AUDIT_DB_PATH`, then import from `app.modules.chat`. If omitted, databases are created under `~/.chat-module/`.

## Host integration

A host may call `configure(settings_connection_factory=..., learning_connection_factory=..., learning_database_path=...)` and register an optional candidate sink through `hooks.configure_candidate_sink`. These are callable protocol ports; this package does not import host code. The host remains responsible for applying its existing database migrations before injecting existing databases.

## Data ownership

The module creates its own SQLite schema when used standalone. When host factories are injected, schema lifecycle remains the host's responsibility and no schema is silently migrated in the host database.

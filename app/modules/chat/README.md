# Chat module

This package owns conversation history, response feedback, and privacy-preserving research audit persistence. It uses only the Python standard library and can run independently.

## Standalone installation

From a clean project, copy this folder and run `python -m pip install .` inside it. The installed import package is `chat` and has no third-party Python dependencies. The source-tree import remains `app.modules.chat` for integration with this repository.

## Standalone use

Set `CHAT_MODULE_DB_PATH` and optionally `CHAT_MODULE_AUDIT_DB_PATH`, then import from `app.modules.chat`. If omitted, databases are created under `~/.chat-module/`.

## Host integration

The repository's legacy adapters now use the Chat module's own conversation and audit databases by default. Optional connection-factory injection remains available as an explicit integration port for external hosts, but the application adapters no longer inject the general Host Settings or Learning databases. Task-fencing integration remains a separate migration item.

## Data ownership

The module creates its own SQLite schema when used standalone. When host factories are injected, schema lifecycle remains the host's responsibility and no schema is silently migrated in the host database.


## Independent research audit persistence

`audit.py` stores privacy-preserving hashes, source provenance, bounded review metadata, and memory references in the Chat module's checksummed audit database. It never stores raw questions, answers, or source excerpts. Learning migration 51 transfers existing audit rows through separate SQLite connections and then removes the old Learning-owned table. Conversation/message persistence now uses the Chat-owned conversation database. The host injects only the task database path needed for lease-fencing validation; it does not provide the conversation or audit connection factories.

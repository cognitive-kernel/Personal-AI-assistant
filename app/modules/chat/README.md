# Chat module

This package owns conversation history, response feedback, and privacy-preserving research audit persistence. It uses only the Python standard library and can run independently.

## Standalone installation

From a clean project, copy this folder and run `python -m pip install .` inside it. The installed import package is `chat` and has no third-party Python dependencies. The source-tree import remains `app.modules.chat` for integration with this repository.

## Standalone use

Set `CHAT_MODULE_DB_PATH` and optionally `CHAT_MODULE_AUDIT_DB_PATH`, then import from `app.modules.chat`. If omitted, databases are created under `~/.chat-module/`.

## Host integration

Transitional limitation: this repository's legacy adapters still inject Host-owned connection factories and the task worker database for fenced writes. That path is not compliant with the independent-database contract and must be removed by replacing the cross-database task ownership check with a versioned external protocol. Standalone use creates the module-owned databases and does not require Host storage.

## Data ownership

The module creates its own SQLite schema when used standalone. When host factories are injected, schema lifecycle remains the host's responsibility and no schema is silently migrated in the host database.


## Independent research audit persistence

`audit.py` stores privacy-preserving hashes, source provenance, bounded review metadata, and memory references in the Chat module's checksummed audit database. It never stores raw questions, answers, or source excerpts. Learning migration 51 transfers existing audit rows through separate SQLite connections and then removes the old Learning-owned table. Conversation/message persistence remains on the host Settings adapter while task-fencing integration is migrated separately.

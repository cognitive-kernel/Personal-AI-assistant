# Programming module

Portable programming-assistance contracts, orchestration and HTTP API. The package validates bounded untrusted instructions, invokes a caller-supplied model adapter, checkpoints progress through a caller-supplied port, and never executes generated code.

## Install

Copy this directory into another project and run:

```sh
python -m pip install .
```

Import the package as `programming`. The core package uses only the Python standard library. Install the optional HTTP API dependency with `python -m pip install '.[http]'`.

## Public APIs

- `programming.validate_payload`: validate an untrusted task payload.
- `programming.execute_assistance`: run the portable model/checkpoint workflow with injected callbacks.
- `programming.api.routes.create_router`: create the `/api/programming/tasks` endpoint with injected queue, validation and authentication ports. No Host or Task Runtime implementation is imported.

## Host integration

The application Host composes this module with its task queue, configuration-aware validator and loopback authentication dependency in `app/programming_routes.py`. The module does not import Host, Learning, Task Runtime, Storage or another application module.

The module-owned SQLite database is controlled by `PROGRAMMING_DB_PATH` (default `~/.programming/programming.sqlite3`). Its checksummed schema stores only SHA-256 digests of the instruction/context and a completion marker; raw prompts, source context and generated answers are never persisted. `programming.repository` provides bounded run-history access.

## Tests

Run `python -m pytest tests`. The tests cover contracts, orchestration, route behavior, error redaction, private database isolation and installation outside the Host.


## Internal layout

- `domain/`: bounded task payload contracts.
- `application/`: model/checkpoint orchestration with injected ports.
- `infrastructure/`: private SQLite database, schema and run-history repository.
- `api/`: optional HTTP transport.
- Root-level modules remain compatibility facades.

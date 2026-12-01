# Programming module

Portable programming-assistance contracts, orchestration and HTTP API. The package validates bounded untrusted instructions, invokes a caller-supplied model adapter, checkpoints progress through a caller-supplied port, and never executes generated code.

## Install

Copy this directory into another project and run:

```sh
python -m pip install .
```

Import the package as `programming`. FastAPI is the only runtime dependency for the optional HTTP route factory.

## Public APIs

- `programming.validate_payload`: validate an untrusted task payload.
- `programming.execute_assistance`: run the portable model/checkpoint workflow with injected callbacks.
- `programming.api.routes.create_router`: create the `/api/programming/tasks` endpoint with injected queue, validation and authentication ports. No Host or Task Runtime implementation is imported.

## Host integration

The application Host composes this module with its task queue, configuration-aware validator and loopback authentication dependency in `app/programming_routes.py`. The module does not import Host, Learning, Task Runtime, Storage or another application module.

The optional module-owned SQLite adapter is available through `programming.database` for module-owned persistent state. The current request/response workflow does not persist prompt or source text.

## Tests

Run `python -m pytest tests`. The tests cover contracts, orchestration, route behavior, error redaction, private database isolation and installation outside the Host.

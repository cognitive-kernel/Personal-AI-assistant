# Host adapters

This package is the application composition root for optional integrations between otherwise independent modules.

Rules:

- Module packages must not import app.host, application modules, or another module's implementation.
- Cross-module wiring belongs here. Adapters may inject Task Runtime, database-path, authentication, settings, and optional feature ports.
- Root-level legacy modules are compatibility shims only; new orchestration must not be added there.
- A Host adapter is not part of the portable module package and must not be copied with that package.
- Keep adapter behavior thin and preserve public compatibility imports until all callers and tests have migrated.

Current adapters compose Chat, Programming, Research, Knowledge, Sandbox, Storage and Cloud Resources. Their implementation is intentionally outside app/modules/.

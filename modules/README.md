# Standalone modules

Each directory under this path is an independently installable and transferable package. Module-specific implementation, tests, documentation, assets and package metadata belong to that module. Runtime integration with the host application must use its public package API and injected adapters; importing `app.*` or another module's private implementation is prohibited.

Current packages:

- [answer_quality](answer_quality/README.md): bilingual dataset validation and lexical diagnostics.
- [pinned_http_transport](pinned_http_transport/README.md): standard-library urllib transport that pins connections to a caller-approved IP while retaining TLS hostname verification.
- [cloud_resource_evidence](cloud_resource_evidence/README.md): provider-neutral evidence extraction and fail-closed resource-readiness policy.
- [ollama_context](ollama_context/README.md): standalone, fail-closed model context sizing from verified metadata and memory telemetry.
- [retrieval_metrics](retrieval_metrics/README.md): dependency-free ranked retrieval metrics and query-set evaluation.
- [kaggle_quota](kaggle_quota/README.md): standalone Kaggle quota parser and explicitly consented read-only CLI adapter.
- [oci_quota](oci_quota/README.md): standalone OCI service-limit parser and explicitly consented read-only CLI adapter.
- [learning_quality](learning_quality/README.md): dependency-free lesson-quality diagnostic heuristic.
- [learning_prompt_registry](learning_prompt_registry/README.md): versioned prompt roles and canonical invocation fingerprints.
- [learning_catalog](learning_catalog/README.md): portable curriculum catalog, aliases, prerequisites, and topic expansion.

A package is not considered portable merely because it is placed here: its own CI job installs it in isolation, runs its tests, builds a wheel, and smoke-tests the installed wheel.

# Retrieval Metrics

A standalone Python package for deterministic evaluation of ranked search results. It has no runtime dependencies and does not own or invoke a search backend.

## Install

    python -m pip install .

## API

    from retrieval_metrics import (
        evaluate_ranked_queries, precision_at_k, recall_at_k, reciprocal_rank,
    )

    recall = recall_at_k(ranked_ids, relevant_ids, k=5)
    precision = precision_at_k(ranked_ids, relevant_ids, k=5)
    mrr = reciprocal_rank(ranked_ids, relevant_ids)
    report = evaluate_ranked_queries(cases, search_function, k=5)

Each case supplied to evaluate_ranked_queries contains a non-empty query, a list of relevant_ids (or relevant_slugs), and optional query_variants/language/id fields. The search function receives (query, variants, limit); pass identifier=... when result records need custom ID extraction.

## Boundaries

- Search/index/database adapters belong to the consuming application.
- Metrics are deterministic and operate only on caller-provided ranked identifiers.
- The package has no dependency on FastAPI, the application database, Ollama, or embedding providers.

## Validate

    python -m pip install '.[test]'
    python -m pytest -q tests
    python -m pip install build
    python -m build --wheel

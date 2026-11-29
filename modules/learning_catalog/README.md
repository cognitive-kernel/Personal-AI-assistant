# Learning Catalog

A standalone, dependency-free catalog of built-in learning paths, prerequisites, topics, aliases, and reference metadata. Catalog entries are study-plan indexes only; they do not imply completion, competence, or factual verification.

## Install

    python -m pip install .

## API

    from learning_catalog import CURRICULA, get_curriculum, list_curricula

    catalog = list_curricula()
    course = get_curriculum("sql-server")
    if course is not None:
        print(course["topics"], course["levels"])

`get_curriculum` and `list_curricula` return detached collections so caller mutations do not alter the package's built-in catalog. `extend_curricula` can apply the separately exposed, deterministic topic-expansion map to a caller-owned catalog.

## Boundaries

- No dependency on the host application, database, web framework, or learning runtime.
- No network access, persistence, enrollment, progress tracking, or lesson generation.
- Reference URLs are metadata only; consumers must retrieve and verify current source material separately.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel

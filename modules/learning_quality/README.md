# Learning Quality

A standalone, dependency-free Python package for lesson-quality diagnostics and fail-closed evidence/provenance checks. The quality score is a diagnostic heuristic; the evidence gate is not independent scientific verification and neither API is an automatic publication or retention gate.

## Install

    python -m pip install .

## API

    from learning_quality import evaluate_learning_value, evaluate_lesson_evidence

    result = evaluate_learning_value(
        lesson_text,
        questions,
        answer_key,
        learning_outcomes=["...", "...", "..."],
    )
    if result["accepted"]:
        print(result["score"], result["reasons"])

`evaluate_learning_value` expects exactly three sufficiently detailed questions and answers. `evaluate_lesson_evidence(lesson, sources, claim_review)` verifies exact HTTPS citations, distinct hosts, a conservative primary-source allowlist, explicit claim-to-source quote mappings, and the absence of reported conflicts; it fails closed. When learning outcomes are supplied, exactly three valid outcomes are required. Omitting outcomes preserves the legacy optional behavior. The result explicitly reports that acceptance is only a structural diagnostic.

## Boundaries

- No dependency on the host application, database, web framework, model provider, or curriculum storage.
- No network access, persistence, prompt generation, or independent factual verification. The evidence gate only checks caller-supplied evidence structure and provenance.
- All inputs are supplied by the caller; the caller decides whether to use the diagnostic result.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel

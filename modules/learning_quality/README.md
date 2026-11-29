# Learning Quality

A standalone, dependency-free Python package that evaluates structural and instructional signals in lesson text. The score is a diagnostic heuristic, not independent factual verification and not a retention or publication gate.

## Install

    python -m pip install .

## API

    from learning_quality import evaluate_learning_value

    result = evaluate_learning_value(
        lesson_text,
        questions,
        answer_key,
        learning_outcomes=["...", "...", "..."],
    )
    if result["accepted"]:
        print(result["score"], result["reasons"])

The function expects exactly three sufficiently detailed questions and answers. When learning outcomes are supplied, exactly three valid outcomes are required. Omitting outcomes preserves the legacy optional behavior. The result explicitly reports that acceptance is only a structural diagnostic.

## Boundaries

- No dependency on the host application, database, web framework, model provider, or curriculum storage.
- No network access, persistence, prompt generation, or factual verification.
- All inputs are supplied by the caller; the caller decides whether to use the diagnostic result.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel

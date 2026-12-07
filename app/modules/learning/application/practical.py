"""Deterministic practical exercises for code-capable lessons.

Exercise grading runs in the existing consent-gated Docker sandbox. The learner
program runs as a separate child process for each case; the host-side grader
records only case outcomes and never sends expected values into the sandbox.
"""
from __future__ import annotations

from ..infrastructure.database import learning_connection as _learning_connection, ensure_initialized as _initialize_learning_store

import copy
import hashlib
import json
import math
import re
from typing import Any



# Keep practical-path completion aligned with the current learning assessment gate.
MASTERY_SCORE_THRESHOLD = 70.0

EXERCISE_ID = "python-json-sum-v1"
EXERCISES = {
    EXERCISE_ID: {
        "id": EXERCISE_ID,
        "title": "جمع مقادیر JSON با پایتون",
        "description": (
            "برنامه‌ای بنویسید که یک شیء JSON را از ورودی استاندارد بخواند. "
            "شیء ورودی دارای آرایه values از اعداد است؛ خروجی باید یک عدد JSON برابر مجموع مقادیر باشد."
        ),
        "input_example": {"values": [2, 3]},
        "output_example": 5,
        "language": "python",
        "topic_keywords": ("python", "پایتون"),
        "test_count": 4,
        "grading_version": "python-json-sum-grader-v1",
    },
    "python-json-unique-v1": {
        "id": "python-json-unique-v1",
        "title": "حذف مقادیر تکراری از JSON با پایتون",
        "description": (
            "برنامه‌ای بنویسید که یک شیء JSON را از ورودی استاندارد بخواند. "
            "آرایه values شامل اعداد است؛ خروجی باید آرایه‌ای JSON از اعداد یکتا به ترتیب صعودی باشد."
        ),
        "input_example": {"values": [3, 1, 3, 2]},
        "output_example": [1, 2, 3],
        "language": "python",
        "topic_keywords": ("python", "پایتون"),
        "test_count": 4,
        "grading_version": "python-json-unique-grader-v1",
    },
    "python-json-word-count-v1": {
        "id": "python-json-word-count-v1",
        "title": "شمارش واژه‌های متن با پایتون",
        "description": (
            "برنامه‌ای بنویسید که یک شیء JSON با فیلد text را از ورودی استاندارد بخواند "
            "و تعداد بخش‌های جداشده با فاصله (text.split()) را به‌صورت عدد JSON چاپ کند."
        ),
        "input_example": {"text": "Hello, world! Hello"},
        "output_example": 3,
        "language": "python",
        "topic_keywords": ("python", "پایتون"),
        "test_count": 4,
        "grading_version": "python-json-word-count-grader-v1",
    }
}

# These cases are intentionally not returned by the catalog endpoint.
_TEST_CASES = {
    EXERCISE_ID: [
        {"id": "positive-integers", "input": {"values": [1, 2, 3]}, "expected": 6},
        {"id": "empty-list", "input": {"values": []}, "expected": 0},
        {"id": "negative-and-fractional", "input": {"values": [-2, 1.5, 3]}, "expected": 2.5},
        {"id": "large-integers", "input": {"values": [1000000000000, 1]}, "expected": 1000000000001},
    ],
    "python-json-unique-v1": [
        {"id": "duplicates", "input": {"values": [3, 1, 3, 2]}, "expected": [1, 2, 3]},
        {"id": "empty-list", "input": {"values": []}, "expected": []},
        {"id": "negative-values", "input": {"values": [-1, 0, -1, 2]}, "expected": [-1, 0, 2]},
        {"id": "fractional-values", "input": {"values": [2.5, 1.5, 2.5]}, "expected": [1.5, 2.5]},
    ],
    "python-json-word-count-v1": [
        {"id": "ordinary-text", "input": {"text": "Hello, world! Hello"}, "expected": 3},
        {"id": "empty-text", "input": {"text": ""}, "expected": 0},
        {"id": "multiple-whitespace", "input": {"text": "one\t two  three\n"}, "expected": 3},
        {"id": "punctuation-tokens", "input": {"text": "red,blue !!!"}, "expected": 2},
    ]
}


def list_exercises() -> list[dict[str, Any]]:
    """Return public exercise instructions without hidden grading cases."""
    return [
        {key: value for key, value in item.items() if key != "topic_keywords"}
        for item in EXERCISES.values()
    ]


def validate_practical_job(job_id: int, exercise_id: str) -> dict[str, Any]:
    """Ensure a completed, relevant lesson exists before consuming sandbox resources."""
    exercise = EXERCISES.get(exercise_id)
    if exercise is None:
        raise KeyError(exercise_id)
    with _learning_connection() as conn:
        job = conn.execute(
            """SELECT j.id, j.status, j.topic, j.path_topic_id, p.curriculum_slug
               FROM learning_jobs AS j
               LEFT JOIN learning_path_topics AS t ON t.id=j.path_topic_id
               LEFT JOIN learning_paths AS p ON p.id=t.path_id
               WHERE j.id=?""",
            (job_id,),
        ).fetchone()
    if job is None:
        raise KeyError(job_id)
    if job["status"] != "completed":
        raise ValueError("Practical assessment requires a completed lesson.")
    topic = str(job["topic"]).casefold()
    curriculum_slug = str(job["curriculum_slug"] or "").casefold()
    if not any(keyword in topic for keyword in exercise["topic_keywords"]) and curriculum_slug != "python":
        raise ValueError("This practical exercise does not match the lesson topic.")
    return {"id": int(job["id"]), "topic": str(job["topic"]), "path_topic_id": job["path_topic_id"], "curriculum_slug": curriculum_slug}


def build_grader_source(exercise_id: str, source_code: str) -> str:
    """Validate the exercise and learner source before the trusted host-side grader runs.

    The learner source is returned unchanged. Expected outputs and grading logic
    remain in the host process and are never embedded in the learner container.
    """
    if exercise_id not in EXERCISES:
        raise KeyError(exercise_id)
    if (
        not isinstance(source_code, str) or not source_code.strip()
        or "\x00" in source_code or len(source_code.encode("utf-8")) > 32 * 1024
    ):
        raise ValueError("Practical source must be non-empty, NUL-free, and at most 32 KiB.")
    return source_code


def get_test_cases(exercise_id: str) -> list[dict[str, Any]]:
    """Return the server-side grading cases to the trusted task handler only."""
    if exercise_id not in _TEST_CASES:
        raise KeyError(exercise_id)
    return copy.deepcopy(_TEST_CASES[exercise_id])


def grade_case_output(exercise_id: str, case_id: str, status: str, exit_code: int | None, stdout: str) -> bool:
    """Grade one child-process output in the trusted host process."""
    cases = _TEST_CASES.get(exercise_id)
    case = next((item for item in cases or [] if item["id"] == case_id), None)
    if case is None or status != "succeeded" or exit_code != 0 or not isinstance(stdout, str):
        return False
    if len(stdout.encode("utf-8", errors="replace")) > 4096:
        return False
    try:
        actual = json.loads(stdout)
    except (TypeError, ValueError, json.JSONDecodeError):
        return False
    expected = case["expected"]
    if (
        isinstance(actual, (int, float)) and not isinstance(actual, bool)
        and isinstance(expected, (int, float)) and not isinstance(expected, bool)
    ):
        return math.isclose(float(actual), float(expected), rel_tol=1e-9, abs_tol=1e-9)
    return type(actual) is type(expected) and actual == expected


def build_grade_report(exercise_id: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    """Create a validated, output-free grading report from server-side case outcomes."""
    exercise = EXERCISES.get(exercise_id)
    if exercise is None:
        raise KeyError(exercise_id)
    expected_ids = {item["id"] for item in _TEST_CASES[exercise_id]}
    if (
        not isinstance(results, list) or len(results) != len(expected_ids)
        or any(not isinstance(item, dict) or set(item) != {"case_id", "passed"}
               or not isinstance(item.get("case_id"), str) or not isinstance(item.get("passed"), bool)
               for item in results)
        or {item["case_id"] for item in results} != expected_ids
    ):
        raise ValueError("Practical case results failed validation.")
    return {
        "schema_version": 1,
        "exercise_id": exercise_id,
        "grading_version": exercise["grading_version"],
        "total": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "results": results,
    }


def record_practical_attempt(
    job_id: int,
    exercise_id: str,
    report: dict[str, Any],
    source_code: str,
    idempotency_key: str | None = None,
    task_context: Any | None = None,
    expected_task_type: str | None = None,
    expected_payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist a completed sandbox grade once, even if its durable task is retried."""
    if isinstance(job_id, bool) or not isinstance(job_id, int) or job_id < 1:
        raise ValueError("job_id must be a positive integer.")
    if idempotency_key is not None and (
        not isinstance(idempotency_key, str)
        or not 16 <= len(idempotency_key) <= 128
        or re.fullmatch(r"[A-Za-z0-9._:-]+", idempotency_key) is None
    ):
        raise ValueError("Idempotency key must be 16–128 safe ASCII characters.")
    exercise = EXERCISES.get(exercise_id)
    if exercise is None:
        raise KeyError(exercise_id)
    if (
        not isinstance(source_code, str) or not source_code.strip()
        or "\x00" in source_code or len(source_code.encode("utf-8")) > 32 * 1024
    ):
        raise ValueError("Practical source must be non-empty, NUL-free, and at most 32 KiB.")
    if not isinstance(report, dict) or report.get("schema_version") != 1 or report.get("exercise_id") != exercise_id:
        raise ValueError("Practical grading report is invalid.")
    results = report.get("results")
    total = report.get("total")
    passed = report.get("passed")
    expected_ids = {item["id"] for item in _TEST_CASES[exercise_id]}
    if (
        not isinstance(results, list) or not isinstance(total, int) or isinstance(total, bool)
        or not isinstance(passed, int) or isinstance(passed, bool)
        or total != len(expected_ids) or len(results) != total or not 0 <= passed <= total
        or {item.get("case_id") for item in results if isinstance(item, dict)} != expected_ids
        or any(not isinstance(item, dict) or not isinstance(item.get("passed"), bool) for item in results)
        or sum(item["passed"] for item in results) != passed
        or report.get("grading_version") != exercise["grading_version"]
    ):
        raise ValueError("Practical grading report failed validation.")

    score = round(100 * passed / total, 2)
    source_hash = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
    attempt_payload = {
        "exercise_id": exercise_id,
        "grading_version": exercise["grading_version"],
        "source_sha256": source_hash,
        "results": results,
    }
    serialized_payload = json.dumps(attempt_payload, ensure_ascii=False, sort_keys=True)

    def replay(existing: Any) -> dict[str, Any]:
        if (
            existing["scoring_method"] != "sandbox_practical_v1"
            or existing["answers_json"] != serialized_payload
        ):
            raise ValueError("Idempotency key was already used with different practical assessment data.")
        try:
            details = json.loads(existing["result_details_json"] or "{}")
        except (TypeError, json.JSONDecodeError) as exc:
            raise ValueError("Stored practical assessment result details are invalid.") from exc
        if (
            not isinstance(details, dict)
            or not isinstance(details.get("mastery_achieved"), bool)
            or not isinstance(details.get("prerequisites_met"), bool)
            or details.get("mastery_threshold") != MASTERY_SCORE_THRESHOLD
            or not isinstance(details.get("note"), str)
        ):
            raise ValueError("Stored practical assessment result details are invalid.")
        return {
            "attempt_id": int(existing["id"]),
            "job_id": job_id,
            "exercise_id": exercise_id,
            "score": float(existing["score"]),
            "passed_tests": int(existing["correct_count"]),
            "total_tests": int(existing["question_count"]),
            "case_results": results,
            "scoring_method": "sandbox_practical_v1",
            "mastery_achieved": details["mastery_achieved"],
            "mastery_threshold": MASTERY_SCORE_THRESHOLD,
            "prerequisites_met": details["prerequisites_met"],
            "source_sha256": source_hash,
            "independent_execution": True,
            "independent_scientific_verification": False,
            "idempotent_replay": True,
            "note": details["note"],
        }

    with _learning_connection() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if task_context is not None:
            if expected_task_type is None or expected_payload is None:
                raise ValueError("Practical sandbox task ownership contract is incomplete.")
            task_context.assert_current(
                conn,
                expected_task_type=expected_task_type,
                expected_payload=expected_payload,
            )
        job = conn.execute(
            """SELECT j.status, j.topic, j.path_topic_id, p.curriculum_slug
               FROM learning_jobs AS j
               LEFT JOIN learning_path_topics AS t ON t.id=j.path_topic_id
               LEFT JOIN learning_paths AS p ON p.id=t.path_id
               WHERE j.id=?""",
            (job_id,),
        ).fetchone()
        if job is None:
            raise KeyError(job_id)
        if job["status"] != "completed":
            raise ValueError("Practical assessment requires a completed lesson.")
        topic = str(job["topic"]).casefold()
        curriculum_slug = str(job["curriculum_slug"] or "").casefold()
        if not any(keyword in topic for keyword in exercise["topic_keywords"]) and curriculum_slug != "python":
            raise ValueError("This practical exercise does not match the lesson topic.")
        path_topic_id = job["path_topic_id"]

        if idempotency_key is not None:
            existing = conn.execute(
                """SELECT id, answers_json, score, correct_count, question_count,
                          scoring_method, result_details_json
                   FROM assessment_attempts WHERE job_id=? AND idempotency_key=?""",
                (job_id, idempotency_key),
            ).fetchone()
            if existing is not None:
                return replay(existing)

        blockers = 0
        if path_topic_id is not None:
            blockers = conn.execute(
                """SELECT COUNT(*) AS count FROM learning_path_topics AS prior
                   JOIN learning_path_topics AS current ON current.path_id=prior.path_id
                   WHERE current.id=? AND prior.position < current.position AND prior.status != 'completed'""",
                (int(path_topic_id),),
            ).fetchone()["count"]
        mastery = path_topic_id is not None and score >= MASTERY_SCORE_THRESHOLD and int(blockers) == 0
        note = (
            "امتیاز از اجرای کد در sandbox و عبور آزمون‌های ورودی/خروجی نسخه‌بندی‌شده به دست آمده است؛ "
            "این نتیجه فقط مهارت همین تمرین را می‌سنجد."
        )
        result_details = {
            "mastery_achieved": mastery,
            "mastery_threshold": MASTERY_SCORE_THRESHOLD,
            "prerequisites_met": int(blockers) == 0,
            "note": note,
        }
        cursor = conn.execute(
            """INSERT INTO assessment_attempts(
                   job_id, answers_json, score, correct_count, question_count,
                   scoring_method, idempotency_key, result_details_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT DO NOTHING""",
            (
                job_id, serialized_payload, score, passed, total, "sandbox_practical_v1",
                idempotency_key, json.dumps(result_details, ensure_ascii=False, sort_keys=True),
            ),
        )
        if cursor.rowcount == 0:
            if idempotency_key is not None:
                existing = conn.execute(
                    """SELECT id, answers_json, score, correct_count, question_count,
                              scoring_method, result_details_json
                       FROM assessment_attempts WHERE job_id=? AND idempotency_key=?""",
                    (job_id, idempotency_key),
                ).fetchone()
                if existing is not None:
                    return replay(existing)
            raise ValueError("Practical assessment conflicted with an existing record.")

        attempt_id = int(cursor.lastrowid)
        if path_topic_id is not None:
            conn.execute(
                """UPDATE learning_path_topics SET latest_score=?, latest_score_source='sandbox_practical_v1',
                   status=CASE WHEN status='completed' THEN status WHEN ? THEN 'completed' ELSE 'in_progress' END,
                   updated_at=CURRENT_TIMESTAMP WHERE id=?""",
                (score, int(mastery), int(path_topic_id)),
            )
    return {
        "attempt_id": attempt_id,
        "job_id": job_id,
        "exercise_id": exercise_id,
        "score": score,
        "passed_tests": passed,
        "total_tests": total,
        "case_results": results,
        "scoring_method": "sandbox_practical_v1",
        "mastery_achieved": mastery,
        "mastery_threshold": MASTERY_SCORE_THRESHOLD,
        "prerequisites_met": int(blockers) == 0,
        "source_sha256": source_hash,
        "independent_execution": True,
        "independent_scientific_verification": False,
        "idempotent_replay": False,
        "note": note,
    }

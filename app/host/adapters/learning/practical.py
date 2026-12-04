"""Host adapter configuring Learning's optional storage port for practical assessment."""
from app import db
from app.modules.learning.application.ports import configure_port

configure_port("db", db)

from app.modules.learning.application.practical import (
    EXERCISES,
    _TEST_CASES,
    EXERCISE_ID,
    MASTERY_SCORE_THRESHOLD,
    build_grade_report,
    build_grader_source,
    get_test_cases,
    grade_case_output,
    list_exercises,
    record_practical_attempt,
    validate_practical_job,
)

__all__ = [
    "EXERCISES", "_TEST_CASES", "EXERCISE_ID", "MASTERY_SCORE_THRESHOLD",
    "build_grade_report", "build_grader_source", "get_test_cases",
    "grade_case_output", "list_exercises", "record_practical_attempt",
    "validate_practical_job",
]

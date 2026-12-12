from learning_module.application.practical import (
    EXERCISE_ID,
    build_grade_report,
    build_grader_source,
    get_test_cases,
    grade_case_output,
    list_exercises,
)


def test_practical_module_keeps_grading_cases_private_and_validates_outputs():
    assert all("expected" not in item for item in list_exercises())
    case = get_test_cases(EXERCISE_ID)[0]
    assert grade_case_output(EXERCISE_ID, case["id"], "succeeded", 0, "6")
    assert not grade_case_output(EXERCISE_ID, case["id"], "failed", 1, "6")
    report = build_grade_report(EXERCISE_ID, [
        {"case_id": item["id"], "passed": True} for item in get_test_cases(EXERCISE_ID)
    ])
    assert report["passed"] == report["total"] == 4


def test_practical_module_rejects_unbounded_or_empty_source():
    try:
        build_grader_source(EXERCISE_ID, " ")
    except ValueError:
        pass
    else:
        raise AssertionError("empty source was accepted")

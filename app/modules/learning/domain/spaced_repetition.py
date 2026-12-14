"""Pure Learning-owned spaced-repetition policy."""
from __future__ import annotations

import math


def schedule_after_review(
    previous_repetitions: int,
    previous_interval_days: int,
    previous_ease_factor: float,
    rating: int,
) -> tuple[int, int, float]:
    """Return the deterministic next SM-2-style schedule for a 0-5 recall rating."""
    if isinstance(rating, bool) or not isinstance(rating, int) or not 0 <= rating <= 5:
        raise ValueError("rating must be an integer from 0 through 5.")
    if (
        isinstance(previous_repetitions, bool)
        or not isinstance(previous_repetitions, int)
        or previous_repetitions < 0
        or isinstance(previous_interval_days, bool)
        or not isinstance(previous_interval_days, int)
        or previous_interval_days < 0
        or isinstance(previous_ease_factor, bool)
        or not isinstance(previous_ease_factor, (int, float))
        or not math.isfinite(previous_ease_factor)
        or previous_ease_factor < 1.3
    ):
        raise ValueError("Previous review state is invalid.")

    if rating < 3:
        repetitions = 0
        interval_days = 1
        ease_factor = max(1.3, float(previous_ease_factor) - 0.2)
    else:
        repetitions = previous_repetitions + 1
        if previous_repetitions == 0:
            interval_days = 1
        elif previous_repetitions == 1:
            interval_days = 6
        else:
            interval_days = max(1, round(previous_interval_days * previous_ease_factor))
        difficulty = 5 - rating
        ease_factor = max(
            1.3,
            previous_ease_factor + (0.1 - difficulty * (0.08 + difficulty * 0.02)),
        )
    return repetitions, interval_days, float(ease_factor)


def rating_for_assessment_score(score: float) -> int:
    """Map a validated 0-100 assessment score to the deterministic review scale."""
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score) or not 0 <= score <= 100:
        raise ValueError("score must be a number from 0 to 100.")
    numeric_score = float(score)
    if numeric_score < 40:
        return 0
    if numeric_score < 60:
        return 2
    if numeric_score < 80:
        return 3
    if numeric_score < 90:
        return 4
    return 5

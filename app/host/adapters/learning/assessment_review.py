"""Host adapter for Learning assessment data and model configuration."""
from __future__ import annotations

import sys

from app import db as _host_db
from app import ollama as _host_ollama
from app.modules.learning import assessment_review as _implementation
from app.modules.learning.infrastructure.database import learning_connection as _learning_connection


def _load_assessment_attempt(job_id: int, attempt_id: int):
    # Learning jobs and attempts are owned by the Learning module's private DB.
    # Host settings and Ollama transport remain injected through the Host ports.
    with _learning_connection() as connection:
        row = connection.execute(
            """SELECT j.status, j.assessment_json, a.answers_json, a.score,
                      a.correct_count, a.question_count
               FROM learning_jobs AS j
               JOIN assessment_attempts AS a ON a.job_id=j.id
               WHERE j.id=? AND a.id=?""",
            (job_id, attempt_id),
        ).fetchone()
    return dict(row) if row is not None else None


_implementation.configure_runtime(
    settings_provider=_host_db.get_settings,
    ollama_provider=_host_ollama,
    assessment_attempt_provider=_load_assessment_attempt,
)

sys.modules[__name__] = _implementation

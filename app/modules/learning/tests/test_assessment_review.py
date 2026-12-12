import json

import sqlite3
from learning_module.infrastructure.migrations import initialize_learning_store
from learning_module import assessment_review
from learning_module.infrastructure.database import learning_connection


class FakeOllama:
    class OllamaError(RuntimeError):
        pass

    @staticmethod
    def model_identity(purpose, model, *, settings):
        identity = "review-digest" if purpose == "factual_review" else "primary-" + purpose
        return {"identity": identity, "identity_kind": "test-provider-identity"}

    @staticmethod
    def list_models():
        return []

    @staticmethod
    def chat(*_args, **_kwargs):
        return json.dumps({
            "items": [{
                "index": 1,
                "judgment": "matches",
                "rationale": "Equivalent meaning.",
                "missing_concepts": [],
            }],
            "overall_note": "Advisory only.",
        })


def test_semantic_review_persists_to_learning_module_database(tmp_path, monkeypatch):
    database_path = tmp_path / "learning-module.sqlite3"
    monkeypatch.setenv("LEARNING_MODULE_DB_PATH", str(database_path))
    settings = {
        "factual_review_ollama_model": "review-model",
        "chat_ollama_model": "chat-model",
        "research_plan_ollama_model": "plan-model",
        "learning_ollama_model": "learning-model",
        "programming_ollama_model": "programming-model",
    }
    with learning_connection() as connection:
        job_id = int(connection.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES (?, ?, ?)",
            ("Semantic review fixture", "completed", "user_text"),
        ).lastrowid)
        attempt_id = int(connection.execute(
            """INSERT INTO assessment_attempts(
                   job_id, answers_json, score, correct_count, question_count
               ) VALUES (?, ?, ?, ?, ?)""",
            (job_id, json.dumps(["It makes lookups faster."]), 100.0, 1, 1),
        ).lastrowid)
    attempt = {
        "status": "completed",
        "assessment_json": json.dumps({
            "questions": ["What does an index improve?"],
            "answer_key": ["It can improve lookup performance."],
        }),
        "answers_json": json.dumps(["It makes lookups faster."]),
        "score": 100.0,
        "correct_count": 1,
        "question_count": 1,
    }
    initialize_learning_store()
    conn = sqlite3.connect(database_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        job_id = int(conn.execute(
            "INSERT INTO learning_jobs(topic, status, source_kind) VALUES ('review test', 'completed', 'user_text')"
        ).lastrowid)
        attempt_id = int(conn.execute(
            """INSERT INTO assessment_attempts(
                   job_id, answers_json, score, correct_count, question_count
               ) VALUES (?, '[]', 100, 1, 1)""",
            (job_id,),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()

    assessment_review.configure_runtime(
        settings_provider=lambda: dict(settings),
        ollama_provider=FakeOllama(),
        assessment_attempt_provider=lambda _job_id, _attempt_id: dict(attempt),
    )

    result = assessment_review.review_assessment_attempt(job_id, attempt_id)
    saved = assessment_review.get_assessment_review(job_id, attempt_id)

    assert result["kind"] == "model_assisted_advisory"
    assert result["score_changed"] is False
    assert saved["review"] == result["review"]
    assert assessment_review.get_assessment_reviews_for_attempts([attempt_id, attempt_id + 1]) == {
        attempt_id: json.dumps(saved, ensure_ascii=False)
    }
    assert database_path.is_file()

from app.modules.ai_learning.config import database_path, is_enabled, retrieval_is_enabled


def test_feature_gates_and_database_path_are_environment_driven(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_ENABLED", "true")
    monkeypatch.setenv("AI_LEARNING_RETRIEVAL_ENABLED", "1")
    monkeypatch.setenv("AI_LEARNING_DB_PATH", "var/test-ai-learning.db")
    assert is_enabled() is True
    assert retrieval_is_enabled() is True
    assert database_path() == "var/test-ai-learning.db"


def test_retrieval_gate_cannot_override_disabled_parent_feature(monkeypatch):
    monkeypatch.setenv("AI_LEARNING_ENABLED", "false")
    monkeypatch.setenv("AI_LEARNING_RETRIEVAL_ENABLED", "true")
    assert retrieval_is_enabled() is False

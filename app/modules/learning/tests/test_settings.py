from __future__ import annotations

import json

import pytest

from learning_module.infrastructure.settings import get_settings


def test_learning_settings_use_module_owned_defaults(monkeypatch):
    monkeypatch.delenv("LEARNING_SETTINGS_JSON", raising=False)
    assert get_settings()["learning_source_max_chars"] == 12000
    assert get_settings()["learning_ollama_model"] == "gpt-oss:20b"
    assert get_settings()["learning_task_budget_microusd"] is None


def test_learning_settings_accept_valid_module_environment_overrides(monkeypatch):
    monkeypatch.setenv("LEARNING_SOURCE_MAX_CHARS", "24000")
    monkeypatch.setenv("LEARNING_MODEL_MINIMUM_QUALITY_SCORE", "0.75")
    monkeypatch.setenv("LEARNING_MODEL_COST_PROFILES", json.dumps({"local": {"cost": 0}}))
    values = get_settings()
    assert values["learning_source_max_chars"] == 24000
    assert values["learning_model_minimum_quality_score"] == 0.75
    assert values["learning_model_cost_profiles"] == {"local": {"cost": 0}}


def test_learning_settings_reject_unknown_json_keys(monkeypatch):
    monkeypatch.setenv("LEARNING_SETTINGS_JSON", json.dumps({"host_secret": "not-allowed"}))
    with pytest.raises(ValueError, match="Unknown Learning settings"):
        get_settings()


def test_learning_settings_reject_invalid_profile_json(monkeypatch):
    monkeypatch.setenv("LEARNING_MODEL_COST_PROFILES", "not-json")
    with pytest.raises(json.JSONDecodeError):
        get_settings()


def test_learning_settings_accept_standard_ollama_environment_names(monkeypatch):
    monkeypatch.setenv("OLLAMA_NUM_CTX", "16384")
    monkeypatch.setenv("OLLAMA_NUM_THREAD", "8")
    monkeypatch.setenv("OLLAMA_TIMEOUT_SECONDS", "600")
    values = get_settings()
    assert values["learning_ollama_num_ctx"] == 16384
    assert values["learning_ollama_num_thread"] == 8
    assert values["learning_ollama_timeout_seconds"] == 600

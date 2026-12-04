"""Fixtures local to the installed Autonomous Engineering package tests."""

import pytest


@pytest.fixture
def shared_state_tmp_path(tmp_path, monkeypatch):
    state_root = tmp_path / "shared-state"
    state_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state_root))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_STATE_BACKEND", raising=False)
    return state_root

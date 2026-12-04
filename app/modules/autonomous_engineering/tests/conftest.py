from pathlib import Path
import sys

MODULE_ROOT = Path(__file__).resolve().parents[1]
MODULES_ROOT = MODULE_ROOT.parent
for path in (MODULE_ROOT, MODULES_ROOT):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


import pytest


@pytest.fixture
def shared_state_tmp_path(tmp_path, monkeypatch):
    """Provide an isolated module-owned state root without Host fixtures."""
    state_root = tmp_path / "shared-state"
    state_root.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", str(state_root))
    monkeypatch.delenv("AUTONOMOUS_ENGINEERING_STATE_BACKEND", raising=False)
    return state_root

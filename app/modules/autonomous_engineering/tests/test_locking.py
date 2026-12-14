from pathlib import Path

import pytest

from engineering_module.infrastructure.checkpoint_lock import (
    LOCK_FILE_NAME,
    checkpoint_store_lock,
)
from engineering_module.infrastructure.locking import exclusive_file_lock


def test_exclusive_file_lock_creates_and_releases_module_owned_lock(tmp_path: Path):
    lock_path = tmp_path / "module-state.lock"

    with exclusive_file_lock(
        lock_path,
        timeout_seconds=1,
        timeout_message="lock acquisition timed out",
    ):
        assert lock_path.is_file()
        assert lock_path.stat().st_size == 1

    with exclusive_file_lock(
        lock_path,
        timeout_seconds=1,
        timeout_message="lock reacquisition timed out",
    ):
        assert lock_path.is_file()


def test_exclusive_file_lock_rejects_non_finite_timeout(tmp_path: Path):
    with pytest.raises(ValueError, match="finite non-negative"):
        with exclusive_file_lock(
            tmp_path / "invalid.lock",
            timeout_seconds=float("nan"),
            timeout_message="unreachable",
        ):
            pytest.fail("A non-finite timeout must be rejected before lock acquisition.")


def test_checkpoint_store_lock_uses_the_module_owned_lock_primitive(tmp_path: Path):
    with checkpoint_store_lock(tmp_path):
        lock_path = tmp_path / LOCK_FILE_NAME
        assert lock_path.is_file()
        assert lock_path.stat().st_size == 1


def test_windows_manual_task_script_uses_machine_scoped_state():
    module_root = Path(__file__).resolve().parents[1]
    script = (
        module_root
        / "scripts"
        / "windows"
        / "persist_autonomous_manual_task.ps1"
    ).read_text(encoding="utf-8")

    assert '[Environment]::GetEnvironmentVariable("AUTONOMOUS_ENGINEERING_PROGRESS_DIR", "Machine")' in script
    assert "process/user-scoped" in script
    assert "Machine AUTONOMOUS_ENGINEERING_PROGRESS_DIR must be an absolute shared path" in script
    assert "[System.IO.Path]::IsPathRooted($expandedStateDir)" in script

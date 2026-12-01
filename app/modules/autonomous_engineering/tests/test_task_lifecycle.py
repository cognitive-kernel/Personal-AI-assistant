import json
import time

from engineering_module.task_lifecycle import archive_task, list_archived, list_pending, restore_task
from engineering_module.task_owner import claim_pending_task_owner_unlocked


def test_pending_task_archive_and_restore_preserve_expired_owner_fence(tmp_path):
    state = tmp_path / "state"
    state.mkdir(mode=0o700)
    task = "portable lifecycle task"
    (state / "pending-manual-task.txt").write_text(task, encoding="utf-8")
    owner = claim_pending_task_owner_unlocked(
        state, task, "run-1", 1, source="manual_dispatch"
    )
    now = time.time()
    owner["claimed_at"] = now - 10
    owner["created_at"] = now - 10
    owner["lease_expires_at"] = now - 1
    (state / "pending-manual-task-owner.json").write_text(
        json.dumps(owner, sort_keys=True), encoding="utf-8"
    )

    pending = list_pending(state)
    assert len(pending) == 1
    assert pending[0]["lease_active"] is False
    archived = archive_task(state, pending[0]["task_id"], pending[0]["revision"])
    assert archived["status"] == "archived"
    archive = list_archived(state)
    assert len(archive) == 1
    restored = restore_task(state, archive[0]["task_id"], archive[0]["revision"])
    assert restored["status"] == "restored"
    assert (state / "pending-manual-task.txt").read_text(encoding="utf-8") == task

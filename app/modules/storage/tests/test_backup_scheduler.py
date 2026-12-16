import pytest

from storage.backup_scheduler import BackupScheduler, validate_backup_manifest


def test_backup_scheduler_requires_a_valid_interval_and_injected_operation(tmp_path):
    with pytest.raises(ValueError, match="between 1 and 168"):
        BackupScheduler(0, tmp_path, lambda _destination: {})
    with pytest.raises(ValueError, match="backup operation"):
        BackupScheduler(1, tmp_path, None)


def test_backup_scheduler_can_stop_before_start(tmp_path):
    scheduler = BackupScheduler(1, tmp_path, lambda _destination: {})
    assert scheduler.stop() is True



def test_backup_scheduler_accepts_only_complete_v3_manifest():
    roles = {
        "settings": {},
        "learning": {},
        "cloud_resources": {},
        "task_runtime": {},
    }
    validate_backup_manifest({"format_version": 3, "databases": roles})


@pytest.mark.parametrize(
    "manifest",
    [
        {"format_version": 2, "databases": {
            "settings": {}, "learning": {}, "cloud_resources": {}
        }},
        {"format_version": 3, "databases": {
            "settings": {}, "learning": {}, "cloud_resources": {}
        }},
        {"format_version": 3, "databases": {
            "settings": {}, "learning": {}, "cloud_resources": {}, "task_runtime": None
        }},
        {"format_version": 3, "databases": []},
        None,
    ],
)
def test_backup_scheduler_rejects_incomplete_or_malformed_manifest(manifest):
    with pytest.raises(RuntimeError):
        validate_backup_manifest(manifest)

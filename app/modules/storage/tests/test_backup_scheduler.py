import pytest

from schema_migrations.backup_scheduler import BackupScheduler


def test_backup_scheduler_requires_a_valid_interval_and_injected_operation(tmp_path):
    with pytest.raises(ValueError, match="between 1 and 168"):
        BackupScheduler(0, tmp_path, lambda _destination: {})
    with pytest.raises(ValueError, match="backup operation"):
        BackupScheduler(1, tmp_path, None)


def test_backup_scheduler_can_stop_before_start(tmp_path):
    scheduler = BackupScheduler(1, tmp_path, lambda _destination: {})
    assert scheduler.stop() is True

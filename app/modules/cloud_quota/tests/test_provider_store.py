from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
import sys

import pytest

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from cloud_quota import provider_store


def _snapshot():
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        observed_at=now,
        refresh_at=now + timedelta(hours=1),
        gpu=SimpleNamespace(used_hours=1.5, remaining_hours=8.5, total_hours=10.0),
        tpu=None,
    )


def _setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(tmp_path / "quota.sqlite3"))
    cli = tmp_path / "kaggle"
    cli.write_text("test executable", encoding="utf-8")
    return cli


def test_consent_and_quota_are_persisted_only_in_cloud_quota_database(tmp_path, monkeypatch):
    cli = _setup(tmp_path, monkeypatch)

    provider_store.initialize_store()
    consent = provider_store.record_provider_consent(
        enabled=True, user_consent=True, executable_path=str(cli)
    )
    snapshots = provider_store.save_provider_quota_snapshot(
        _snapshot(),
        expected_executable_path=consent["executable_path"],
        expected_consented_at=consent["consented_at"],
    )

    assert consent["enabled"] is True
    assert [row["resource"] for row in snapshots] == ["GPU"]
    assert (tmp_path / "quota.sqlite3").is_file()


def test_changed_cli_identity_invalidates_old_snapshot_and_consent_generation(tmp_path, monkeypatch):
    first_cli = _setup(tmp_path, monkeypatch)
    consent = provider_store.record_provider_consent(
        enabled=True, user_consent=True, executable_path=str(first_cli)
    )
    provider_store.save_provider_quota_snapshot(_snapshot())

    second_cli = tmp_path / "kaggle-second"
    second_cli.write_text("replacement executable", encoding="utf-8")
    changed = provider_store.record_provider_consent(
        enabled=True, user_consent=True, executable_path=str(second_cli)
    )

    assert changed["executable_path"] == str(second_cli)
    assert changed["consented_at"] != consent["consented_at"]
    assert provider_store.list_provider_quota_snapshots() == []
    with pytest.raises(provider_store.CloudQuotaStoreError, match="identity changed"):
        provider_store.save_provider_quota_snapshot(
            _snapshot(),
            expected_executable_path=consent["executable_path"],
            expected_consented_at=consent["consented_at"],
        )


def test_revocation_clears_snapshots_but_retains_audit_events(tmp_path, monkeypatch):
    cli = _setup(tmp_path, monkeypatch)
    provider_store.record_provider_consent(
        enabled=True, user_consent=True, executable_path=str(cli)
    )
    provider_store.save_provider_quota_snapshot(_snapshot())

    revoked = provider_store.record_provider_consent(enabled=False, user_consent=False)

    assert revoked["enabled"] is False
    assert provider_store.list_provider_quota_snapshots() == []
    events = provider_store.list_provider_consent_events()
    assert [event["event_type"] for event in events] == ["consent_revoked", "consent_granted"]


def test_snapshot_write_fails_closed_without_current_consent(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    with pytest.raises(provider_store.CloudQuotaStoreError, match="without current provider consent"):
        provider_store.save_provider_quota_snapshot(_snapshot())

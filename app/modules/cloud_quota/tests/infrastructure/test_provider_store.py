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


def _oci_snapshot(region="us-ashburn-1"):
    from cloud_quota.oci_quota import OciQuotaSnapshot, OciServiceLimit
    now = datetime.now(timezone.utc)
    return OciQuotaSnapshot(
        observed_at=now,
        region=region,
        limits=(OciServiceLimit(
            name="core-count", value=4.0, used=1.0, available=3.0,
            scope_type="AD", scope_value="AD-1",
        ),),
    )


def _oci_setup(tmp_path, monkeypatch):
    monkeypatch.setenv("CLOUD_QUOTA_DB_PATH", str(tmp_path / "cloud_quota.sqlite3"))
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("test cli", encoding="utf-8")
    config.write_text("[DEFAULT]", encoding="utf-8")
    return executable, config


def test_oci_consent_and_limits_are_owned_by_cloud_quota_database(tmp_path, monkeypatch):
    executable, config = _oci_setup(tmp_path, monkeypatch)
    consent = provider_store.record_oci_limit_consent(
        enabled=True, user_consent=True, executable_path=str(executable),
        config_file=str(config), profile="DEFAULT", region="us-ashburn-1",
        compartment_id="ocid1.compartment.oc1..exampleuniqueID",
    )
    rows = provider_store.save_oci_limit_snapshot(
        _oci_snapshot(),
        expected_consent={key: consent[key] for key in (
            "executable_path", "config_file", "profile", "region",
            "compartment_id", "consented_at",
        )},
    )

    assert consent["enabled"] is True
    assert rows[0]["resource_name"] == "core-count"
    assert (tmp_path / "cloud_quota.sqlite3").is_file()


def test_oci_scope_change_invalidates_snapshots_and_rejects_stale_generation(tmp_path, monkeypatch):
    executable, config = _oci_setup(tmp_path, monkeypatch)
    consent = provider_store.record_oci_limit_consent(
        enabled=True, user_consent=True, executable_path=str(executable),
        config_file=str(config), profile="DEFAULT", region="us-ashburn-1",
        compartment_id="ocid1.compartment.oc1..exampleuniqueID",
    )
    expected = {key: consent[key] for key in (
        "executable_path", "config_file", "profile", "region",
        "compartment_id", "consented_at",
    )}
    provider_store.save_oci_limit_snapshot(_oci_snapshot())

    changed = provider_store.record_oci_limit_consent(
        enabled=True, user_consent=True, executable_path=str(executable),
        config_file=str(config), profile="DEFAULT", region="us-phoenix-1",
        compartment_id="ocid1.compartment.oc1..exampleuniqueID",
    )

    assert changed["region"] == "us-phoenix-1"
    assert changed["consented_at"] != consent["consented_at"]
    assert provider_store.list_oci_limit_snapshots() == []
    with pytest.raises(provider_store.CloudQuotaStoreError, match="scope changed"):
        provider_store.save_oci_limit_snapshot(_oci_snapshot(), expected_consent=expected)


def test_oci_revocation_clears_limits_and_preserves_audit_history(tmp_path, monkeypatch):
    executable, config = _oci_setup(tmp_path, monkeypatch)
    provider_store.record_oci_limit_consent(
        enabled=True, user_consent=True, executable_path=str(executable),
        config_file=str(config), profile="DEFAULT", region="us-ashburn-1",
        compartment_id="ocid1.compartment.oc1..exampleuniqueID",
    )
    provider_store.save_oci_limit_snapshot(_oci_snapshot())

    revoked = provider_store.record_oci_limit_consent(enabled=False, user_consent=False)

    assert revoked["enabled"] is False
    assert provider_store.list_oci_limit_snapshots() == []
    assert [event["event_type"] for event in provider_store.list_oci_limit_consent_events()] == [
        "consent_revoked", "consent_granted"
    ]


def test_oci_snapshot_write_fails_closed_without_consent(tmp_path, monkeypatch):
    _oci_setup(tmp_path, monkeypatch)
    with pytest.raises(provider_store.CloudQuotaStoreError, match="without current consent"):
        provider_store.save_oci_limit_snapshot(_oci_snapshot())

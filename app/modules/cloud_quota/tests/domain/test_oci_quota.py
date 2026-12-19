from pathlib import Path
import sys

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

import json
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from cloud_quota import oci_quota_client
from cloud_quota.oci_quota import OciQuotaError, parse_limits_json
from cloud_quota.oci_quota_client import OciQuotaClientError, fetch_service_limits


REGION = "us-ashburn-1"
COMPARTMENT = "ocid1.compartment.oc1..aaaaaaaaexample"
PAYLOAD = {
    "data": [
        {
            "name": "standard-a1-core-count",
            "value": 2,
            "used": 1,
            "available": 1,
            "scope-type": "REGION",
            "scope-value": REGION,
        },
        {
            "name": "standard-a1-memory-count",
            "value": 12,
            "used": 4,
            "available": 8,
            "scope-type": "REGION",
            "scope-value": REGION,
        },
    ]
}


def test_parse_oci_limits_json_and_freshness():
    observed = datetime(2026, 10, 16, 8, 0, tzinfo=timezone.utc)
    snapshot = parse_limits_json(
        json.dumps(PAYLOAD),
        observed_at=observed,
        region=REGION,
    )

    assert snapshot.region == REGION
    assert [item.name for item in snapshot.limits] == [
        "standard-a1-core-count",
        "standard-a1-memory-count",
    ]
    assert snapshot.limits[0].value == 2
    assert snapshot.limits[0].used == 1
    assert snapshot.limits[0].available == 1
    assert snapshot.is_fresh(now=observed + timedelta(minutes=4))
    assert not snapshot.is_fresh(now=observed + timedelta(minutes=6))


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"data": []},
        {"data": [{"name": "limit", "value": float("nan")}]},
        {"data": [{"name": "limit", "value": 1, "used": 2}]},
        {
            "data": [
                {"name": "limit", "value": 2, "scope-type": "REGION", "scope-value": REGION},
                {"name": "limit", "value": 2, "scope-type": "REGION", "scope-value": REGION},
            ]
        },
        {"data": ["not an object"]},
    ],
)
def test_parser_rejects_malformed_or_ambiguous_limits(payload):
    with pytest.raises(OciQuotaError):
        parse_limits_json(
            json.dumps(payload),
            observed_at=datetime.now(timezone.utc),
            region=REGION,
        )


def test_client_requires_explicit_enablement_and_consent_before_command(tmp_path, monkeypatch):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    called = []
    monkeypatch.setattr(oci_quota_client.subprocess, "run", lambda *args, **kwargs: called.append(args))

    with pytest.raises(OciQuotaClientError, match="explicitly enabled"):
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=False,
        )
    assert called == []


def test_client_runs_only_fixed_read_only_compute_limits_command(tmp_path, monkeypatch):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    captured = {}
    monkeypatch.setenv("OCI_PRIVATE_KEY", "must-not-be-forwarded")
    monkeypatch.setenv("KAGGLE_API_TOKEN", "must-not-be-forwarded")

    def fake_run(args, **kwargs):
        captured["args"] = args
        captured["kwargs"] = kwargs
        return subprocess.CompletedProcess(args, 0, json.dumps(PAYLOAD), "")

    monkeypatch.setattr(oci_quota_client.subprocess, "run", fake_run)
    snapshot = fetch_service_limits(
        executable_path=executable,
        config_file=config,
        profile="DEFAULT",
        region=REGION,
        compartment_id=COMPARTMENT,
        enabled=True,
        user_consent=True,
    )

    args = captured["args"]
    assert args[:7] == [
        str(executable), "--config-file", str(config), "--profile",
        "DEFAULT", "--region", REGION,
    ]
    assert args[args.index("limits") : args.index("limits") + 3] == [
        "limits", "value", "list"
    ]
    assert "--service-name" in args and args[args.index("--service-name") + 1] == "compute"
    assert "--output" in args and args[args.index("--output") + 1] == "json"
    assert captured["kwargs"]["shell"] is False
    assert captured["kwargs"]["timeout"] == 15
    assert "OCI_PRIVATE_KEY" not in captured["kwargs"]["env"]
    assert "KAGGLE_API_TOKEN" not in captured["kwargs"]["env"]
    assert len(snapshot.limits) == 2


def test_client_does_not_expose_cli_stderr(tmp_path, monkeypatch):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    monkeypatch.setattr(
        oci_quota_client.subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, 2, "", "sensitive account details"),
    )

    with pytest.raises(OciQuotaClientError) as exc:
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=True,
        )
    assert "sensitive account details" not in str(exc.value)


@pytest.mark.parametrize(
    "overrides",
    [
        {"profile": "bad profile"},
        {"region": "region; echo unsafe"},
        {"compartment_id": "--help"},
    ],
)
def test_client_rejects_cli_argument_injection_inputs(tmp_path, monkeypatch, overrides):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    called = []
    monkeypatch.setattr(oci_quota_client.subprocess, "run", lambda *args, **kwargs: called.append(args))
    arguments = {
        "executable_path": executable,
        "config_file": config,
        "profile": "DEFAULT",
        "region": REGION,
        "compartment_id": COMPARTMENT,
        "enabled": True,
        "user_consent": True,
    }
    arguments.update(overrides)
    with pytest.raises(ValueError):
        fetch_service_limits(**arguments)
    assert called == []


def test_client_reports_timeout_without_leaking_process_details(tmp_path, monkeypatch):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")

    def timeout(args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    monkeypatch.setattr(oci_quota_client.subprocess, "run", timeout)
    with pytest.raises(OciQuotaClientError, match="timed out"):
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=True,
        )


def test_client_maps_cli_startup_oserror_to_safe_error(tmp_path, monkeypatch):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")

    def fail_to_start(*args, **kwargs):
        raise OSError("private executable path and host details")

    monkeypatch.setattr(oci_quota_client.subprocess, "run", fail_to_start)
    with pytest.raises(OciQuotaClientError, match="could not be started") as error:
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=True,
        )

    assert "private executable path" not in str(error.value)



@pytest.mark.parametrize(
    "missing",
    ["executable", "config"],
)
def test_client_rejects_missing_cli_or_config_before_process_start(
    tmp_path, monkeypatch, missing
):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    if missing == "executable":
        executable = tmp_path / "missing-oci"
    else:
        config = tmp_path / "missing-config"

    monkeypatch.setattr(
        oci_quota_client.subprocess,
        "run",
        lambda *args, **kwargs: pytest.fail("must not start CLI with missing files"),
    )
    with pytest.raises(OciQuotaClientError, match="valid absolute OCI"):
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=True,
        )


@pytest.mark.parametrize("timeout_seconds", [0, 31, True, 1.5])
def test_client_rejects_timeout_outside_supported_integer_range(
    tmp_path, monkeypatch, timeout_seconds
):
    executable = tmp_path / "oci"
    config = tmp_path / "config"
    executable.write_text("placeholder", encoding="utf-8")
    config.write_text("[DEFAULT]\n", encoding="utf-8")
    monkeypatch.setattr(
        oci_quota_client.subprocess,
        "run",
        lambda *args, **kwargs: pytest.fail("must not start CLI with invalid timeout"),
    )

    with pytest.raises(ValueError, match="timeout_seconds"):
        fetch_service_limits(
            executable_path=executable,
            config_file=config,
            profile="DEFAULT",
            region=REGION,
            compartment_id=COMPARTMENT,
            enabled=True,
            user_consent=True,
            timeout_seconds=timeout_seconds,
        )

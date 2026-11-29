# OCI Quota

Standalone OCI service-limit parser and read-only official CLI adapter. Runtime dependencies: Python standard library only.

## Install

    python -m pip install .

## API

    from oci_quota import parse_limits_json, fetch_service_limits
    snapshot = parse_limits_json(json_text, observed_at=aware_utc_datetime, region="us-ashburn-1")
    snapshot = fetch_service_limits(executable_path="/absolute/path/to/oci", config_file="/absolute/path/to/config", profile="DEFAULT", region="us-ashburn-1", compartment_id="ocid1.compartment...", enabled=True, user_consent=True)

The client issues only the fixed read-only Compute service-limit listing, never uses a shell, validates CLI arguments, bounds the timeout, passes a restricted environment, and suppresses sensitive stderr. Service limits are not proof of free capacity or permission to provision resources.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel

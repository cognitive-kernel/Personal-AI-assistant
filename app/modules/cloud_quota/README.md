# Cloud Quota module

Portable, host-independent parsers and opt-in read-only CLI clients for Oracle Cloud Infrastructure service limits and Kaggle account quotas.

## Install and transfer

Copy this directory into a project, then run `python -m pip install .` from this directory. Import the `cloud_quota` package. It uses only the Python standard library; OCI CLI and Kaggle CLI are optional external executables used only by their respective clients.

## Safety and behavior

- Parsers do not execute commands, access credentials, or persist raw provider output.
- CLI clients require both `enabled=True` and `user_consent=True` on every call.
- Commands use fixed read-only arguments, `shell=False`, bounded timeouts, and allow-listed environments.
- CLI stderr and credentials are not included in raised error messages.
- Snapshots are time-bounded; quota/limit values are account- and region-specific and are not a guarantee of provisioning availability or free-tier eligibility.

## API

- `parse_limits_json`, `fetch_service_limits`
- `parse_quota_csv`, `fetch_quota_snapshot`

## Test

Run `python -m pytest tests` from this directory. Packaging/import isolation is tested without importing the host application.

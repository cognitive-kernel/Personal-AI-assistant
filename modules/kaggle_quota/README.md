# Kaggle Quota

Standalone parser and read-only Kaggle CLI adapter. Runtime dependencies: Python standard library only.

## Install

    python -m pip install .

## API

    from kaggle_quota import parse_quota_csv, fetch_quota_snapshot
    snapshot = parse_quota_csv(csv_text, observed_at=aware_utc_datetime)
    snapshot = fetch_quota_snapshot(executable_path="/absolute/path/to/kaggle", enabled=True, user_consent=True)

The client runs only the fixed `kaggle quota --csv` command, never uses a shell, bounds the timeout, passes a limited environment, and does not expose stderr or store credentials/output. Snapshots are freshness-bounded and must not be treated as guaranteed future capacity.

## Test/build

    python -m pip install '.[test]' build
    python -m pytest -q tests
    python -m build --wheel

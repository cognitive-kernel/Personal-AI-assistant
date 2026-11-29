from datetime import datetime, timezone
from pathlib import Path
import sys

_MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(_MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(_MODULE_ROOT))

from cloud_quota.kaggle_quota import parse_quota_csv
from cloud_quota.oci_quota import parse_limits_json


def test_kaggle_parser_runs_standalone():
    parsed = parse_quota_csv(
        "resource,used,remaining,total,refreshAt\nGPU,1h,9h,10h,2099-10-17T00:00:00Z\n",
        observed_at=datetime(2099, 10, 16, tzinfo=timezone.utc),
    )
    assert parsed.gpu.remaining_hours == 9


def test_oci_parser_runs_standalone():
    parsed = parse_limits_json(
        '{"data":[{"name":"core-count","value":2,"used":1,"available":1}]}',
        observed_at=datetime(2099, 10, 16, tzinfo=timezone.utc),
        region="us-ashburn-1",
    )
    assert parsed.limits[0].available == 1

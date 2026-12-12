from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_repository(tmp_path: Path) -> None:
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(module_root)],
        check=True,
        capture_output=True,
        text=True,
    )
    isolated_env = os.environ.copy()
    isolated_env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-I", "-c", "import sys; sys.path.insert(0, r'%s'); import cloud_quota; from cloud_quota.api.routes import create_router; from cloud_quota.api.app import create_app; assert callable(create_router) and callable(create_app); import cloud_quota.oci_quota_client; import cloud_quota.kaggle_quota_client; assert callable(cloud_quota.fetch_service_limits); assert callable(cloud_quota.fetch_quota_snapshot); assert callable(cloud_quota.get_provider_consent); assert callable(cloud_quota.save_oci_limit_snapshot)" % target],
        check=True,
        capture_output=True,
        text=True,
        env=isolated_env,
    )


def test_cloud_quota_manifest_keeps_standalone_disabled_until_all_gates_pass():
    from pathlib import Path
    manifest = (Path(__file__).resolve().parents[1] / "module.toml").read_text(encoding="utf-8")
    assert "standalone = false" in manifest
    assert "standalone = true" not in manifest
    assert "external = [\"fastapi>=0.110,<1\", \"pydantic>=2\"]" in manifest
    assert "[optional_dependencies.kaggle_cli]" in manifest
    assert "[optional_dependencies.oci_cli]" in manifest
    assert 'authentication = "module_owned_loopback_peer_and_optional_bearer"' in manifest

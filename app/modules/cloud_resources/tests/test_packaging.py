import os
import subprocess
import sys
from pathlib import Path


def test_cloud_resources_primitives_install_and_initialize_private_schema(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "cloud-resources.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--no-build-isolation", "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["CLOUD_RESOURCES_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); import cloud_resources; "
        "assert callable(cloud_resources.extract_resource_claims); "
        "assert callable(cloud_resources.assess_candidate); "
        "assert callable(cloud_resources.build_selection_plan); "
        "from cloud_resources import database,schema; "
        "database.initialize_store(schema.MIGRATIONS); "
        "conn=database.connect(); "
        "assert conn.execute('SELECT MAX(version) FROM module_schema_migrations').fetchone()[0]==10; "
        "assert conn.execute('SELECT COUNT(*) FROM cloud_resource_candidates').fetchone()[0]==0; "
        "conn.close()"
    ) % target
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()

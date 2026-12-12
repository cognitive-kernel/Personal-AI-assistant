"""Cross-platform acceptance for the distributable Quality package."""
import os
import subprocess
import sys
from pathlib import Path


def test_quality_wheel_installs_and_exposes_cli_without_host(tmp_path):
    repository_root = Path(__file__).resolve().parents[1]
    module_root = repository_root / "app" / "modules" / "quality"
    target = tmp_path / "quality-install"
    target.mkdir()

    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--target",
            str(target),
            str(module_root),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["QUALITY_DB_PATH"] = str(tmp_path / "quality.sqlite3")
    probe = r"""
import sys
sys.path.insert(0, sys.argv[1])
import answer_quality
from answer_quality.cli import main
from importlib.metadata import distribution

cases = answer_quality.load_cases()
assert len(cases) >= 8
assert {case["language"] for case in cases} >= {"fa", "en"}
entries = distribution("portable-answer-quality-primitives").entry_points
assert any(entry.name == "quality-evaluate" and entry.value == "answer_quality.cli:main" for entry in entries)
try:
    main(["--help"])
except SystemExit as exc:
    assert exc.code == 0
else:
    raise AssertionError("CLI --help did not exit successfully")
assert not any(name == "app" or name.startswith("app.") for name in sys.modules)
"""
    subprocess.run(
        [sys.executable, "-I", "-c", probe, str(target)],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )

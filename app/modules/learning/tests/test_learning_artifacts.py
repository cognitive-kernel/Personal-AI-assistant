import subprocess
import sys
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[4]


def test_generated_learning_artifacts_match_canonical_source():
    result = subprocess.run(
        [sys.executable, "-m", "app.modules.learning.scripts.generate_learning_artifacts", "--check"],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "up to date" in result.stdout

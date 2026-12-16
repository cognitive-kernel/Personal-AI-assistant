import os
import subprocess
import sys
from pathlib import Path


def _git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True, capture_output=True, text=True,
    )
    return result.stdout.strip()


def test_self_improvement_package_installs_and_validates_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    database = tmp_path / "self-improvement.sqlite3"
    repository = tmp_path / "candidate-repository"
    (repository / "app").mkdir(parents=True)
    (repository / "tests").mkdir()
    (repository / "app" / "a.py").write_text("value = 1\n", encoding="utf-8")
    (repository / "tests" / "test_a.py").write_text("def test_value():\n    assert True\n", encoding="utf-8")
    _git(repository, "init", "-q")
    _git(repository, "config", "core.autocrlf", "false")
    _git(repository, "config", "user.name", "Portable Self Improvement Test")
    _git(repository, "config", "user.email", "portable-test@example.invalid")
    _git(repository, "add", ".")
    _git(repository, "commit", "-m", "baseline")

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--no-deps", "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    patch = (
        "diff --git a/app/a.py b/app/a.py\n"
        "--- a/app/a.py\n"
        "+++ b/app/a.py\n"
        "@@ -1 +1 @@\n"
        "-value = 1\n"
        "+value = 2\n"
    )
    probe = (
        "import sys; sys.path.insert(0, %r); "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); import self_improvement; "
        "from self_improvement import service; "
        "proposal=service.create_proposal('probe','portable service',%r); "
        "validated=service.validate_proposal(proposal['id']); "
        "assert validated['status']=='validated'; "
        "assert service.proposal_events(proposal['id'])[-1]['event_type']=='validated'; "
        "\ntry:\n    service.static_check_proposal(proposal['id'],confirm=True)\n"
        "except service.ProposalError as exc:\n    assert 'Sandbox consent is disabled or unavailable' in str(exc)\n"
        "else:\n    raise AssertionError('Sandbox execution must fail closed without explicit Sandbox consent')\n"
        "print('ok')"
    ) % (str(target), patch)
    try:
        subprocess.run(
            [sys.executable, "-I", "-c", probe],
            check=True, capture_output=True, text=True,
            env={
                **env,
                "SELF_IMPROVEMENT_DB_PATH": str(database),
                "SELF_IMPROVEMENT_REPO_ROOT": str(repository),
                "SELF_IMPROVEMENT_SANDBOX_ENABLED": "0",
            },
        )
    except subprocess.CalledProcessError as exc:
        diagnostic = (exc.stderr or exc.stdout or "")[-4000:]
        raise AssertionError(
            f"Portable package probe failed with exit code {exc.returncode}: {diagnostic}"
        ) from exc
    assert database.is_file()

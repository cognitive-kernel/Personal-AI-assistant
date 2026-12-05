import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_and_imports_without_host_sources(tmp_path):
    module_root = Path(__file__).resolve().parents[1]
    target = tmp_path / "site"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    subprocess.run(
        [sys.executable, "-m", "pip", "install",  "--target", str(target), str(module_root)],
        check=True, capture_output=True, text=True, env=env,
    )
    probe = subprocess.run(
        [
            sys.executable, "-I", "-c",
            "import sys; sys.path.insert(0, " + repr(str(target)) + "); from pathlib import Path; "
            "import experience; from experience import source_checks, feedback, embedding_cache, records, retrieval, service, task_handlers, routes; "
            "print(experience.normalize_source_url('https://example.com/#x')); "
            "print(callable(source_checks.refresh_experience_sources)); print(callable(feedback.set_feedback)); print(callable(embedding_cache.save_embeddings)); print(embedding_cache.cache_metrics()['rows']); print(callable(records.update_experience)); print(callable(retrieval.search_relevant_experiences)); print(callable(retrieval.configure_runtime)); print(callable(service.propose_hypotheses)); print(callable(service.update_experience)); print(callable(service.configure_runtime)); print(callable(task_handlers.validate_test_harness)); print(callable(task_handlers.handler_from_environment)); print(task_handlers.handler_from_environment() is None); print(task_handlers.sandbox_consent.is_enabled()); print(bool(routes.router.prefix)); print((Path(experience.__file__).parent / 'assets' / 'ui' / 'experience.html').is_file()); print((Path(experience.__file__).parent / 'assets' / 'ui' / 'experience.js').is_file())",
        ],
        check=False, capture_output=True, text=True,
        env={**env, "EXPERIENCE_DB_PATH": str(tmp_path / "standalone.sqlite3")},
    )
    assert probe.returncode == 0, (
        f"Experience isolated import probe failed.\\nstdout:\\n{probe.stdout}\\nstderr:\\n{probe.stderr}"
    )
    assert probe.stdout.splitlines() == ["https://example.com/", "True", "True", "True", "0", "True", "True", "True", "True", "True", "True", "True", "True", "True", "False", "True", "True", "True"]

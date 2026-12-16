import os
import subprocess
import sys
from pathlib import Path


def test_package_installs_runs_and_persists_without_host(tmp_path):
    root = Path(__file__).resolve().parents[1]
    target = tmp_path / "target"
    target.mkdir()
    database = tmp_path / "quality.sqlite3"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "--target", str(target), str(root)],
        check=True, capture_output=True, text=True,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["QUALITY_DB_PATH"] = str(database)
    probe = (
        "import sys; sys.path.insert(0, r'%s'); "
        "import answer_quality; cases=answer_quality.load_cases(); "
        "assert len(cases)>=8; assert callable(answer_quality.evaluate_answer_surface); "
        "assert callable(answer_quality.run_evaluation); "
        "assert callable(answer_quality.evaluate_learning_value); "
        "from answer_quality.cli import main; "
        "from answer_quality.adjudication_cli import main as adjudication_main; "
        "assert callable(adjudication_main); "
        "from importlib.metadata import distribution; "
        "assert any(ep.name == 'quality-adjudicate' for ep in distribution('portable-answer-quality-primitives').entry_points); "
        "from answer_quality.adapters.http_json import HttpAnswerGenerator; "
        "assert callable(main) and callable(HttpAnswerGenerator); "
        "assert not any(name == 'app' or name.startswith('app.') for name in sys.modules); "
        "from answer_quality.repository import save_report,get_report; "
        "rid=save_report({'dataset_version':'v1','dataset_sha256':'%s',"
        "'model':{'configured_name':'standalone'},'run_status':'completed'}); "
        "assert get_report(rid)['run_status']=='completed'"
    ) % (target, "a" * 64)
    subprocess.run(
        [sys.executable, "-I", "-c", probe],
        check=True, capture_output=True, text=True, env=env,
    )
    assert database.is_file()

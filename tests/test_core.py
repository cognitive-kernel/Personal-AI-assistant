from types import SimpleNamespace

import pytest
from app import db, hardware, learning, ollama

def test_databases_are_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    with db.settings_connection() as conn:
        tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    with learning.learning_connection() as conn:
        learning_tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "settings" in tables and "learning_jobs" not in tables
    assert "learning_jobs" in learning_tables and "settings" not in learning_tables

def test_runtime_limits_respect_cpu_and_memory():
    limits = hardware.runtime_limits({"ollama_num_thread": 20, "ollama_num_ctx": 8192},
                                     {"logical_cpu_count": 6, "total_ram_gb": 8})
    assert limits == {"cpu_threads": 5, "num_ctx": 8192}

def test_settings_reject_unknown_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    try:
        db.update_settings({"arbitrary_key": "value"})
    except ValueError as exc:
        assert "Unsupported settings" in str(exc)
    else:
        raise AssertionError("Unknown setting should be rejected")

def test_learning_job_records_source_provenance(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("Python decorators", "A decorator wraps a function.")
    assert job["status"] == "queued"
    assert job["source_kind"] == "user_provided_text"
    assert job["evidence"][0]["content_hash"]
    assert job["evidence"][0]["evidence_type"] == "user_text"

def test_knowledge_is_not_automatically_verified(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("HTTP fundamentals")
    with learning.learning_connection() as conn:
        conn.execute(
            "INSERT INTO knowledge_items(topic, content, source_kind, version, job_id) VALUES (?, ?, ?, ?, ?)",
            ("HTTP fundamentals", "Generated note", job["source_kind"], 1, job["id"]),
        )
        row = conn.execute("SELECT status FROM knowledge_items WHERE job_id=?", (job["id"],)).fetchone()
    assert row["status"] == "unverified"

def test_learning_source_limit_is_configurable_and_enforced(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    try:
        learning.create_job("Long source", "x" * 12001)
    except ValueError as exc:
        assert "current limit: 12000" in str(exc)
    else:
        raise AssertionError("Oversized source should be rejected")


def test_ollama_rejects_non_loopback_endpoint(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    db.update_settings({"ollama_base_url": "http://example.com:11434"})
    try:
        ollama._base_url()
    except ollama.OllamaError as exc:
        assert "loopback" in str(exc)
    else:
        raise AssertionError("Remote Ollama endpoints should be rejected")


def test_learning_quality_gate_rejects_source_failure_reports():
    lesson = """VERSION TARGET: 2026-current. Source Unavailability and Network Restrictions. A client error 403 Forbidden prevented fetching the requested source. Local/private/reserved network targets are blocked. Recommendations for Future Actions: use alternative sources, retry later, and check network configuration. The source could not be reached and no actual lesson content was extracted. These notes describe the failed retrieval attempt, rather than explaining the requested topic. The same issue was reported for multiple URLs and the output repeats generic advice without teaching the target concepts."""
    result = learning.evaluate_learning_value(lesson, ["What failed?", "Which source?", "What next?"], ["Retrieval failed.", "A web source.", "Try another source."])
    assert result["accepted"] is False
    assert result["score"] < 65
    assert "محتوا بیشتر گزارش خطا/دسترسی منبع است تا آموزش موضوعی." in result["reasons"]


def test_learning_quality_gate_accepts_substantive_lesson():
    lesson = ("Python decorators let a program wrap a function with reusable behavior. A decorator receives a callable and returns another callable, often preserving metadata with functools.wraps. The @ syntax applies the decorator when the function is defined. Decorators are useful for logging, caching, authorization, and measuring execution time. A simple decorator defines an inner wrapper, calls the original function, and returns its result. Arguments can be forwarded with *args and **kwargs. Decorator order matters because decorators are applied from the nearest function outward. For methods, the wrapper must preserve descriptor behavior expected by the class. Use a decorator when behavior should be shared across functions; avoid it when it hides important control flow. For example, a timing decorator can record elapsed time before returning the original result. A wrapper should forward positional and keyword arguments and preserve exceptions unless the API explicitly changes them. Tests should cover both the wrapped return value and metadata so that a convenient abstraction does not silently change the function contract. If decorators are stacked, inspect their order because the outer wrapper receives the inner wrapper rather than the original callable directly.")
    result = learning.evaluate_learning_value(lesson, ["What does a decorator receive?", "Why use wraps?", "When are decorators useful?"], ["A callable.", "To preserve metadata.", "For reusable cross-cutting behavior."])
    assert result["accepted"] is True
    assert result["score"] >= 65


def _load_startup_bootstrap():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "run.py"
    spec = importlib.util.spec_from_file_location("startup_bootstrap", path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_startup_bootstrap_reads_project_dependencies():
    bootstrap = _load_startup_bootstrap()
    assert bootstrap.DEFAULT_LEARNING_MODEL == "gpt-oss:20b"

    requirements = bootstrap._requirements(dev=False)
    assert any(item.startswith("fastapi") for item in requirements)
    assert any(item.startswith("uvicorn") for item in requirements)
    assert bootstrap.MIN_PYTHON == (3, 11)


def test_startup_bootstrap_does_not_forward_pythonhome_to_child_processes(monkeypatch):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    captured = {}
    monkeypatch.setenv("PYTHONHOME", r"C:\\Program Files\\Python311")
    monkeypatch.setenv("APP_SETTING_FOR_CHILD", "preserved")

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["env"] = kwargs["env"]
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(bootstrap.subprocess, "run", fake_run)

    result = bootstrap._run(["python", "-c", "pass"])

    assert result.returncode == 0
    assert "PYTHONHOME" not in captured["env"]
    assert captured["env"]["APP_SETTING_FOR_CHILD"] == "preserved"


def test_managed_env_does_not_recursively_relaunch_when_venv_detection_fails(monkeypatch):
    bootstrap = _load_startup_bootstrap()
    monkeypatch.setattr(bootstrap, "_inside_project_venv", lambda: False)
    monkeypatch.setattr(bootstrap.sys, "argv", ["run.py", "--managed-env"])
    monkeypatch.setattr(
        bootstrap, "_run",
        lambda *_args, **_kwargs: pytest.fail("managed environment must not spawn another interpreter"),
    )

    assert bootstrap.main() == 2


def test_startup_handoff_targets_the_project_virtualenv(monkeypatch, tmp_path):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    python = tmp_path / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_bytes(b"test interpreter")
    captured = {}
    monkeypatch.setattr(bootstrap, "_inside_project_venv", lambda: False)
    monkeypatch.setattr(bootstrap, "_python_in_venv", lambda: python)
    monkeypatch.setattr(bootstrap.sys, "argv", ["run.py"])

    def fake_run(command, **_kwargs):
        captured["command"] = command
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(bootstrap, "_run", fake_run)

    assert bootstrap.main() == 0
    assert captured["command"][0] == str(python)
    assert captured["command"][1].endswith("run.py")
    assert captured["command"][2] == "--managed-env"


def test_startup_bootstrap_detects_missing_distribution():
    bootstrap = _load_startup_bootstrap()

    assert not bootstrap._installed("a-package-that-does-not-exist-anywhere-987654")


def test_learning_model_setting_migrates_only_the_previous_builtin_default(tmp_path, monkeypatch):
    monkeypatch.delenv("LEARNING_OLLAMA_MODEL", raising=False)
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    db.update_settings({"learning_ollama_model": "qwen3:8b"})
    db.init_databases()
    assert db.get_settings()["learning_ollama_model"] == "gpt-oss:20b"

    db.update_settings({"learning_ollama_model": "custom-learning:latest"})
    db.init_databases()
    assert db.get_settings()["learning_ollama_model"] == "custom-learning:latest"

    monkeypatch.setenv("LEARNING_OLLAMA_MODEL", "env-learning:latest")
    db.init_databases()
    assert db.get_settings()["learning_ollama_model"] == "custom-learning:latest"


def test_research_curriculum_schema_migration_is_registered_and_applied(tmp_path, monkeypatch):
    from app.schema_registry import LEARNING_MIGRATIONS

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    assert LEARNING_MIGRATIONS[-1].version == 59
    with db.legacy_learning_connection() as connection:
        tables = {
            row["name"] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
    assert "learning_path_research" in tables
    assert "learning_research_source_text" in tables
    assert "learning_path_coverage" in tables
    with db.legacy_learning_connection() as connection:
        columns = {
            row["name"] for row in connection.execute(
                "PRAGMA table_info(learning_path_research)"
            )
        }
    assert "model_selection_json" in columns


def test_learning_curriculum_catalog_includes_requested_system_tracks():
    from app import curricula

    listed = {item["slug"] for item in curricula.list_curricula()}
    assert {"python", "sql-server", "forex-metatrader", "mcse-windows-server",
            "mikrotik-routeros", "vmware-esxi"} <= listed


def test_learning_curriculum_aliases_and_topics():
    from app.curricula import get_curriculum

    assert get_curriculum("MCSE")["slug"] == "mcse-windows-server"
    assert get_curriculum("MikroTik")["slug"] == "mikrotik-routeros"
    esx = get_curriculum("ESX")
    assert esx["slug"] == "vmware-esxi"
    assert any("vMotion" in topic for topic in esx["topics"])
    for course in (get_curriculum("Python"), get_curriculum("MCSE"),
                   get_curriculum("MikroTik"), esx):
        assert [level["level"] for level in course["levels"]] == ["beginner", "intermediate", "advanced"]
        assert [topic for level in course["levels"] for topic in level["topics"]] == course["topics"]
    assert "آشنایی مقدماتی با رایانه و سخت‌افزار" in get_curriculum("MCSE")["prerequisites"]
    assert get_curriculum("not-a-real-course") is None


def test_prerequisite_cache_pins_existing_wheels(tmp_path, monkeypatch):
    bootstrap = _load_startup_bootstrap()
    monkeypatch.setattr(bootstrap, "WHEELHOUSE", tmp_path / "wheels")
    bootstrap.WHEELHOUSE.mkdir()
    (bootstrap.WHEELHOUSE / "fastapi-0.115.0-py3-none-any.whl").write_bytes(b"cached")
    (bootstrap.WHEELHOUSE / "pydantic_core-2.20.0-cp311-cp311-manylinux.whl").write_bytes(b"cached")
    pins = bootstrap._cached_package_pins()
    assert pins["fastapi"] == "0.115.0"
    assert pins["pydantic-core"] == "2.20.0"


def test_prerequisite_manifest_skips_download_when_cache_is_complete(tmp_path, monkeypatch):
    import json

    bootstrap = _load_startup_bootstrap()
    wheelhouse = tmp_path / "wheels"
    wheelhouse.mkdir()
    (wheelhouse / "cached.whl").write_bytes(b"cached")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"fingerprint": "abc", "files": ["cached.whl"]}), encoding="utf-8")
    monkeypatch.setattr(bootstrap, "WHEELHOUSE", wheelhouse)
    monkeypatch.setattr(bootstrap, "CACHE_MANIFEST", manifest)
    assert bootstrap._cache_is_complete("abc")
    assert not bootstrap._cache_is_complete("changed")

def test_expanded_curriculum_catalog_contains_advanced_learning_paths():
    from app import curricula

    ai = curricula.get_curriculum("AI")
    forex = curricula.get_curriculum("Forex")
    python = curricula.get_curriculum("Python")
    assert len(ai["topics"]) >= 120
    assert len(forex["topics"]) >= 115
    assert len(python["topics"]) >= 35
    assert any("MQL5" in topic for topic in forex["topics"])
    assert any("Expert Python capstone" in topic for topic in python["topics"])


def test_partial_prerequisite_cache_downloads_only_missing_distribution(tmp_path, monkeypatch):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    monkeypatch.setattr(bootstrap, "WHEELHOUSE", tmp_path / "wheels")
    bootstrap.WHEELHOUSE.mkdir()
    (bootstrap.WHEELHOUSE / "existing-1.0-py3-none-any.whl").write_bytes(b"cached")
    monkeypatch.setattr(bootstrap, "_cache_is_complete", lambda _fingerprint: False)
    monkeypatch.setattr(bootstrap, "_cached_package_pins", lambda: {"existing": "1.0"})
    probes = [
        subprocess.CompletedProcess([], 1, "", "ERROR: No matching distribution found for missing-dep>=2"),
        subprocess.CompletedProcess([], 0, "", ""),
    ]
    monkeypatch.setattr(bootstrap, "_probe_local_wheelhouse", lambda _requirements: probes.pop(0))
    commands = []

    def fake_run(command, **_kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(bootstrap, "_run", fake_run)
    monkeypatch.setattr(bootstrap, "_write_cache_manifest", lambda _fingerprint: None)
    bootstrap._ensure_wheelhouse(["demo>=1"], "fingerprint")
    assert len(commands) == 1
    assert "--no-deps" in commands[0]
    assert commands[0][-1] == "missing-dep>=2"


def test_assessment_answers_are_persisted_and_answer_key_is_hidden_until_submission(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("Python decorators")
    with learning.learning_connection() as conn:
        conn.execute(
            """UPDATE learning_jobs SET status='completed', lesson=?, assessment_json=?
               WHERE id=?""",
            ("Lesson text", json.dumps({
                "questions": ["What does a decorator receive?", "Why use wraps?", "When is it useful?"],
                "answer_key": ["A callable", "To preserve metadata", "Reusable behavior"],
                "independently_verified": False,
            }), job["id"]),
        )
    before = learning.get_job(job["id"])
    assert before["assessment"]["questions"]
    assert "answer_key" not in before["assessment"]
    result = learning.submit_assessment(job["id"], ["A callable", "wrong", "Reusable behavior"])
    assert result["correct_count"] == 2
    assert result["score"] == 66.67
    assert result["independent_verification"] is False
    after = learning.get_job(job["id"])
    assert after["assessment"]["answer_key"][0] == "A callable"
    assert after["assessment_attempts"][0]["score"] == 66.67


def test_assessment_rejects_wrong_answer_count(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("HTTP")
    with learning.learning_connection() as conn:
        conn.execute(
            "UPDATE learning_jobs SET status='completed', assessment_json=? WHERE id=?",
            (json.dumps({"questions": ["Q1", "Q2"], "answer_key": ["A1", "A2"]}), job["id"]),
        )
    try:
        learning.submit_assessment(job["id"], ["A1"])
    except ValueError as exc:
        assert "count must match" in str(exc)
    else:
        raise AssertionError("Wrong answer count should be rejected")


def test_learning_path_enrollment_and_progress_are_persistent(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    path = learning.enroll_curriculum("Python")
    assert path["topic_count"] > 0
    assert path["completed_count"] == 0
    assert path["progress_percent"] == 0
    first_topic = path["topics"][0]
    # Completion is assessment-gated: a manually supplied score is not
    # evidence of mastery and must not change persisted progress.
    with pytest.raises(ValueError, match="recorded passing assessment"):
        learning.update_path_topic(path["id"], first_topic["id"], "completed", 100)
    again = learning.enroll_curriculum("Python")
    assert again["id"] == path["id"]
    assert again["completed_count"] == 0
    assert again["progress_percent"] == 0
    assert len(again["topics"]) == path["topic_count"]


def test_learning_path_rejects_invalid_status_and_unknown_curriculum(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    path = learning.enroll_curriculum("MCSE")
    try:
        learning.update_path_topic(path["id"], path["topics"][0]["id"], "skipped")
    except ValueError as exc:
        assert "Status must be" in str(exc)
    else:
        raise AssertionError("Invalid progress status should be rejected")
    try:
        learning.enroll_curriculum("unknown-course")
    except KeyError:
        pass
    else:
        raise AssertionError("Unknown curriculum should be rejected")



def test_sync_path_preserves_progress_and_job_history(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    path = learning.enroll_curriculum("sql-server")
    with learning.learning_connection() as conn:
        next_position = conn.execute(
            "SELECT COALESCE(MAX(position), 0) + 1 FROM learning_path_topics WHERE path_id=?",
            (path["id"],),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position) VALUES (?, ?, ?)",
            (path["id"], "Legacy unstarted duplicate", next_position),
        )
        conn.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position, status) VALUES (?, ?, ?, 'completed')",
            (path["id"], "Legacy completed topic", next_position + 1),
        )
        legacy_job_id = conn.execute(
            "INSERT INTO learning_path_topics(path_id, topic, position) VALUES (?, ?, ?)",
            (path["id"], "Legacy topic with job", next_position + 2),
        ).lastrowid
    job = learning.create_job("Legacy topic with job", path_topic_id=legacy_job_id)
    result = learning.sync_curriculum_path(path["id"])
    topics = {item["topic"]: item for item in result["topics"]}
    assert "Legacy unstarted duplicate" not in topics
    assert topics["Legacy completed topic"]["status"] == "completed"
    assert "Legacy topic with job" in topics
    assert learning.get_job(job["id"])["path_topic_id"] == legacy_job_id
    assert result["sync"]["removed_legacy_count"] == 1
    assert result["sync"]["retained_legacy_count"] == 2
    assert result["sync"]["progress_preserved"] is True
    assert len(result["topics"]) == 21


def test_lesson_generation_sets_explicit_output_budget(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    lesson = (
        "در SQL Server، Database Engine مسئول ذخیره‌سازی و اجرای پرس‌وجوها است. "
        "درخواست T-SQL ابتدا تجزیه و بهینه‌سازی می‌شود و سپس برنامه اجرایی مناسب انتخاب می‌شود. "
        "execution plan نشان می‌دهد داده‌ها چگونه خوانده می‌شوند؛ برای نمونه، اسکن جدول ممکن است "
        "در جدول کوچک مناسب باشد، اما برای جست‌وجوی پرتکرار روی ستون انتخابی، ایندکس مناسب می‌تواند "
        "تعداد صفحات خوانده‌شده را کاهش دهد. این بهبود قطعی نیست، زیرا هزینه نگهداری ایندکس و "
        "توزیع داده نیز بر تصمیم بهینه‌ساز اثر می‌گذارند. SSMS ابزار مدیریت و مشاهده برنامه اجرا است، "
        "در حالی که DMVها اطلاعاتی درباره وضعیت و کارایی نمونه سرور ارائه می‌کنند. در عمل، ابتدا "
        "پرس‌وجو را با داده نماینده اجرا کنید، سپس execution plan و آمار ورودی/خروجی را بررسی کنید. "
        "اگر ایندکس جدیدی پیشنهاد شد، اثر آن را با بار کاری واقعی و پس از ثبت خط مبنا بسنجید. "
        "به این دلیل که یک شاخص منفرد تمام شرایط را نشان نمی‌دهد، نتیجه‌گیری باید بر چند شاهد تکیه کند. "
        "مثال عملی این است که برای فیلتر مکرر روی CustomerId، ایندکس آزمایشی بسازید و پیش و پس از "
        "تغییر logical reads و زمان اجرا را مقایسه کنید. در نتیجه، ابزارها شواهد تشخیصی می‌دهند، "
        "نه تضمین خودکار برای درست بودن طراحی."
    )
    payloads = []
    def fake_request(_path, payload, **_kwargs):
        payloads.append(payload)
        return {"message": {"content": json.dumps({
            "lesson": lesson,
            "learning_outcomes": ["توضیح مسیر اجرای پرس‌وجو", "مقایسه اثر ایندکس", "اندازه‌گیری logical reads"],
            "questions": [
                "execution plan چه اطلاعاتی درباره اجرای پرس‌وجو می‌دهد؟",
                "چرا ایندکس همیشه باعث بهبود عملکرد نمی‌شود؟",
                "چطور اثر یک ایندکس آزمایشی را بررسی می‌کنیم؟",
            ],
            "answer_key": [
                "نشان می‌دهد موتور چگونه داده را می‌خواند و چه عملگرهایی را اجرا می‌کند.",
                "زیرا هزینه نگهداری، توزیع داده و انتخاب بهینه‌ساز بر نتیجه اثر می‌گذارند.",
                "با ثبت خط مبنا و مقایسه logical reads و زمان اجرا روی داده نماینده.",
            ],
        }, ensure_ascii=False)}}
    monkeypatch.setattr(learning, "_discover_and_store_sources", lambda *_args, **_kwargs: ("", "model_knowledge_no_external_source"))
    monkeypatch.setattr(learning, "detect_hardware", lambda: {
        "logical_cpu_count": 4, "total_ram_gb": 16, "available_ram_gb": 12,
    })
    monkeypatch.setattr(learning, "_request", fake_request)
    job = learning.create_job("معماری SQL Server و ابزارهای مدیریت")
    learning.run_job(job["id"])
    finished = learning.get_job(job["id"])
    assert payloads[0]["options"]["num_predict"] >= 1000
    assert finished["status"] == "completed"
    assert finished["quality"]["accepted"] is True
    provenance = finished["quality"]["generation_provenance"]
    assert provenance["attempt_count"] == 1
    assert len(provenance["prompt_sha256"]) == 64
    assert finished["assessment"]["independently_verified"] is False

    review = learning.submit_lesson_review(
        job["id"],
        ["mastered", "partial", "review"],
        value_rating=4,
        takeaway="مثال مقایسه logical reads مفید بود.",
        issues="نیاز به مثال دوم دارم.",
    )
    assert review["job_id"] == job["id"]

    # Reinitializing the SQLite stores models a process restart boundary:
    # lesson, assessment, provenance, evidence and learner feedback must survive.
    db.init_databases()
    recovered = learning.get_job(job["id"])
    assert recovered["status"] == "completed"
    assert recovered["lesson"] == lesson
    assert recovered["assessment"]["learning_outcomes"] == [
        "توضیح مسیر اجرای پرس‌وجو", "مقایسه اثر ایندکس", "اندازه‌گیری logical reads"
    ]
    assert recovered["quality"]["generation_provenance"]["prompt_sha256"] == provenance["prompt_sha256"]
    assert recovered["latest_review"]["value_rating"] == 4
    assert recovered["latest_review"]["outcomes"] == ["mastered", "partial", "review"]
    assert any(item["evidence_type"] == "model_output" for item in recovered["evidence"])



def test_learning_job_retains_lesson_when_learning_outcomes_are_missing(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    lesson = (
        "در SQL Server، Database Engine درخواست‌های T-SQL را تجزیه و بهینه‌سازی می‌کند. "
        "execution plan نشان می‌دهد موتور برای خواندن داده از چه عملگرهایی استفاده می‌کند. "
        "برای مثال، شرط WHERE روی CustomerId می‌تواند تعداد ردیف‌های خروجی را کاهش دهد. "
        "اگر ایندکس مناسب وجود داشته باشد، موتور ممکن است به‌جای اسکن کامل جدول از جست‌وجوی ایندکس استفاده کند. "
        "این نتیجه قطعی نیست، زیرا توزیع داده و آمار نیز بر انتخاب برنامه اثر می‌گذارند. "
        "در عمل، پرس‌وجو را با پارامترهای ثابت اجرا کنید و logical reads و زمان اجرا را ثبت کنید. "
        "سپس همان اندازه‌گیری را پس از تغییر ایندکس تکرار کنید تا تفاوت قابل مقایسه باشد. "
        "مثال عملی این است که هزینه خواندن داده را پیش و پس از افزودن ایندکس روی CustomerId بسنجید. "
        "به این دلیل که ایندکس هزینه نگهداری و فضای ذخیره‌سازی دارد، تصمیم نهایی باید بر اساس بار واقعی باشد."
    )
    response_without_outcomes = {
        "lesson": lesson,
        "questions": [
            "execution plan چه چیزی را نشان می‌دهد؟",
            "چرا ایندکس همیشه سریع‌تر نیست؟",
            "چگونه اثر ایندکس را می‌سنجیم؟",
        ],
        "answer_key": [
            "عملگرهای مورد استفاده برای خواندن داده را نشان می‌دهد.",
            "زیرا توزیع داده و هزینه نگهداری بر نتیجه اثر دارند.",
            "با ثبت و مقایسه logical reads و زمان اجرا.",
        ],
    }
    calls = []
    monkeypatch.setattr(learning, "_discover_and_store_sources", lambda *_args, **_kwargs: ("", "model_knowledge_no_external_source"))
    monkeypatch.setattr(learning, "detect_hardware", lambda: {
        "logical_cpu_count": 4, "total_ram_gb": 16, "available_ram_gb": 12,
    })
    monkeypatch.setattr(learning, "_request", lambda *_args, **_kwargs: (
        calls.append(True) or {"message": {"content": json.dumps(response_without_outcomes, ensure_ascii=False)}}
    ))

    job = learning.create_job("آموزش execution plan در SQL Server")
    learning.run_job(job["id"])
    finished = learning.get_job(job["id"])

    assert len(calls) == 2, "missing outcomes must trigger the repair attempt"
    assert finished["status"] == "completed"
    assert finished["quality"]["accepted"] is False
    assert any("هدف یادگیری" in reason for reason in finished["quality"]["reasons"])
    assert finished["quality"]["lesson_retained"] is True
    assert finished["lesson"] == lesson
    assert finished["assessment"]["questions"] == response_without_outcomes["questions"]
    assert finished["assessment"]["learning_outcomes"] is None


def test_concurrent_run_job_calls_only_claim_queued_job_once(tmp_path, monkeypatch):
    import json
    import threading

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    lesson = (
        "در SQL Server، Database Engine مسئول ذخیره‌سازی و اجرای پرس‌وجوها است. "
        "درخواست T-SQL ابتدا تجزیه و بهینه‌سازی می‌شود و سپس برنامه اجرایی مناسب انتخاب می‌شود. "
        "execution plan نشان می‌دهد داده‌ها چگونه خوانده می‌شوند؛ برای نمونه، اسکن جدول ممکن است "
        "در جدول کوچک مناسب باشد، اما برای جست‌وجوی پرتکرار روی ستون انتخابی، ایندکس مناسب می‌تواند "
        "تعداد صفحات خوانده‌شده را کاهش دهد. این بهبود قطعی نیست، زیرا هزینه نگهداری ایندکس و "
        "توزیع داده نیز بر تصمیم بهینه‌ساز اثر می‌گذارند. SSMS ابزار مدیریت و مشاهده برنامه اجرا است، "
        "در حالی که DMVها اطلاعاتی درباره وضعیت و کارایی نمونه سرور ارائه می‌کنند. در عمل، ابتدا "
        "پرس‌وجو را با داده نماینده اجرا کنید، سپس execution plan و آمار ورودی/خروجی را بررسی کنید. "
        "اگر ایندکس جدیدی پیشنهاد شد، اثر آن را با بار کاری واقعی و پس از ثبت خط مبنا بسنجید. "
        "به این دلیل که یک شاخص منفرد تمام شرایط را نشان نمی‌دهد، نتیجه‌گیری باید بر چند شاهد تکیه کند. "
        "مثال عملی این است که برای فیلتر مکرر روی CustomerId، ایندکس آزمایشی بسازید و پیش و پس از "
        "تغییر logical reads و زمان اجرا را مقایسه کنید. در نتیجه، ابزارها شواهد تشخیصی می‌دهند، "
        "نه تضمین خودکار برای درست بودن طراحی."
    )
    response = {
        "lesson": lesson,
        "learning_outcomes": ["توضیح مسیر اجرای پرس‌وجو", "مقایسه اثر ایندکس", "اندازه‌گیری logical reads"],
        "questions": [
            "execution plan چه اطلاعاتی درباره اجرای پرس‌وجو می‌دهد؟",
            "چرا ایندکس همیشه باعث بهبود عملکرد نمی‌شود؟",
            "چطور اثر یک ایندکس آزمایشی را بررسی می‌کنیم؟",
        ],
        "answer_key": [
            "نشان می‌دهد موتور چگونه داده را می‌خواند و چه عملگرهایی را اجرا می‌کند.",
            "زیرا هزینه نگهداری، توزیع داده و انتخاب بهینه‌ساز بر نتیجه اثر می‌گذارند.",
            "با ثبت خط مبنا و مقایسه logical reads و زمان اجرا روی داده نماینده.",
        ],
    }
    started = threading.Event()
    release = threading.Event()
    calls = []
    errors = []
    monkeypatch.setattr(learning, "_discover_and_store_sources", lambda *_args, **_kwargs: ("", "model_knowledge_no_external_source"))
    monkeypatch.setattr(learning, "detect_hardware", lambda: {
        "logical_cpu_count": 4, "total_ram_gb": 16, "available_ram_gb": 12,
    })

    def fake_request(*_args, **_kwargs):
        calls.append(True)
        started.set()
        if not release.wait(30):
            raise RuntimeError("test timed out waiting to release fake model")
        return {"message": {"content": json.dumps(response, ensure_ascii=False)}}

    monkeypatch.setattr(learning, "_request", fake_request)
    job = learning.create_job("آموزش execution plan در SQL Server")

    def run_first_worker():
        try:
            learning.run_job(job["id"])
        except Exception as exc:
            errors.append(exc)

    worker = threading.Thread(target=run_first_worker)
    worker.start()
    assert started.wait(30), "first worker did not reach model inference"
    learning.run_job(job["id"])
    assert len(calls) == 1, "a second worker must not start inference for an already-running job"
    release.set()
    worker.join(35)

    assert not worker.is_alive(), "first worker did not finish"
    assert not errors, f"learning worker failed: {errors}"
    assert learning.get_job(job["id"])["status"] == "completed"


def test_concurrent_path_topic_job_creation_returns_one_active_job(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    path = learning.enroll_curriculum("sql-server")
    topic_id = path["topics"][0]["id"]
    barrier = threading.Barrier(2)

    def create_same_topic_job():
        barrier.wait(timeout=5)
        return learning.create_job("Concurrent path-topic lesson", path_topic_id=topic_id)["id"]

    with ThreadPoolExecutor(max_workers=2) as executor:
        job_ids = list(executor.map(lambda _index: create_same_topic_job(), range(2)))

    assert job_ids[0] == job_ids[1]
    with learning.learning_connection() as conn:
        active = conn.execute(
            "SELECT id FROM learning_jobs WHERE path_topic_id=? AND status IN ('queued', 'running')",
            (topic_id,),
        ).fetchall()
    assert len(active) == 1


def test_path_topic_idempotency_does_not_discard_different_source_text(tmp_path, monkeypatch):
    import pytest

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    path = learning.enroll_curriculum("sql-server")
    topic_id = path["topics"][0]["id"]
    first = learning.create_job("Topic source", "Source text A", path_topic_id=topic_id)
    repeated = learning.create_job("Topic source", "Source text A", path_topic_id=topic_id)
    assert repeated["id"] == first["id"]
    with pytest.raises(ValueError, match="different source text"):
        learning.create_job("Topic source", "Source text B", path_topic_id=topic_id)


def test_learning_job_repairs_malformed_initial_json_response(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    lesson = (
        "در SQL Server، Database Engine مسئول ذخیره‌سازی و اجرای پرس‌وجوها است. "
        "درخواست T-SQL ابتدا تجزیه و بهینه‌سازی می‌شود و سپس برنامه اجرایی مناسب انتخاب می‌شود. "
        "execution plan نشان می‌دهد داده‌ها چگونه خوانده می‌شوند؛ برای نمونه، اسکن جدول ممکن است "
        "در جدول کوچک مناسب باشد، اما برای جست‌وجوی پرتکرار روی ستون انتخابی، ایندکس مناسب می‌تواند "
        "تعداد صفحات خوانده‌شده را کاهش دهد. این بهبود قطعی نیست، زیرا هزینه نگهداری ایندکس و "
        "توزیع داده نیز بر تصمیم بهینه‌ساز اثر می‌گذارند. SSMS ابزار مدیریت و مشاهده برنامه اجرا است، "
        "در حالی که DMVها اطلاعاتی درباره وضعیت و کارایی نمونه سرور ارائه می‌کنند. در عمل، ابتدا "
        "پرس‌وجو را با داده نماینده اجرا کنید، سپس execution plan و آمار ورودی/خروجی را بررسی کنید. "
        "اگر ایندکس جدیدی پیشنهاد شد، اثر آن را با بار کاری واقعی و پس از ثبت خط مبنا بسنجید. "
        "به این دلیل که یک شاخص منفرد تمام شرایط را نشان نمی‌دهد، نتیجه‌گیری باید بر چند شاهد تکیه کند. "
        "مثال عملی این است که برای فیلتر مکرر روی CustomerId، ایندکس آزمایشی بسازید و پیش و پس از "
        "تغییر logical reads و زمان اجرا را مقایسه کنید. در نتیجه، ابزارها شواهد تشخیصی می‌دهند، "
        "نه تضمین خودکار برای درست بودن طراحی."
    )
    valid_response = {
        "lesson": lesson,
        "learning_outcomes": ["توضیح مسیر اجرای پرس‌وجو", "مقایسه اثر ایندکس", "اندازه‌گیری logical reads"],
        "questions": [
            "execution plan چه اطلاعاتی درباره اجرای پرس‌وجو می‌دهد؟",
            "چرا ایندکس همیشه باعث بهبود عملکرد نمی‌شود؟",
            "چطور اثر یک ایندکس آزمایشی را بررسی می‌کنیم؟",
        ],
        "answer_key": [
            "نشان می‌دهد موتور چگونه داده را می‌خواند و چه عملگرهایی را اجرا می‌کند.",
            "زیرا هزینه نگهداری، توزیع داده و انتخاب بهینه‌ساز بر نتیجه اثر می‌گذارند.",
            "با ثبت خط مبنا و مقایسه logical reads و زمان اجرا روی داده نماینده.",
        ],
    }
    calls = []
    monkeypatch.setattr(learning, "_discover_and_store_sources", lambda *_args, **_kwargs: ("", "model_knowledge_no_external_source"))
    monkeypatch.setattr(learning, "detect_hardware", lambda: {
        "logical_cpu_count": 4, "total_ram_gb": 16, "available_ram_gb": 12,
    })

    def fake_request(*_args, **_kwargs):
        calls.append(True)
        content = "{malformed JSON" if len(calls) == 1 else json.dumps(valid_response, ensure_ascii=False)
        return {"message": {"content": content}}

    monkeypatch.setattr(learning, "_request", fake_request)
    job = learning.create_job("آموزش execution plan در SQL Server")
    learning.run_job(job["id"])
    finished = learning.get_job(job["id"])

    assert len(calls) == 2
    assert finished["status"] == "completed"
    assert finished["quality"]["accepted"] is True
    provenance = finished["quality"]["generation_provenance"]
    assert provenance["attempt_count"] == 2
    assert provenance["initial_response_malformed"] is True
    assert provenance["repair_response_valid"] is True
    assert len(provenance["repair_prompt_sha256"]) == 64

def test_learning_job_failure_is_recorded_and_propagated(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("Failure propagation test")

    def fail_request(*_args, **_kwargs):
        raise RuntimeError("model offline")

    monkeypatch.setattr(learning, "_request", fail_request)
    try:
        learning.run_job(job["id"])
    except learning.LearningError as exc:
        assert "model offline" in str(exc)
    else:
        raise AssertionError("Learning execution failure must propagate to the task worker")

    failed = learning.get_job(job["id"])
    assert failed["status"] == "failed"
    assert "model offline" in failed["error"]


def test_learning_job_failure_is_recorded_and_propagated(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    job = learning.create_job("Failure propagation test")

    def fail_request(*_args, **_kwargs):
        raise RuntimeError("model offline")

    monkeypatch.setattr(learning, "_request", fail_request)
    try:
        learning.run_job(job["id"])
    except learning.LearningError as exc:
        assert "model offline" in str(exc)
    else:
        raise AssertionError("Learning execution failure must propagate to the task worker")

    failed = learning.get_job(job["id"])
    assert failed["status"] == "failed"
    assert "model offline" in failed["error"]


def test_ollama_chat_uses_dedicated_profile_settings(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    db.update_settings({
        "chat_ollama_model": "qwen2.5:7b",
        "chat_ollama_num_ctx": 4096,
        "chat_ollama_num_thread": 2,
        "chat_ollama_timeout_seconds": 17,
    })
    monkeypatch.setattr(ollama, "detect_hardware", lambda: {
        "logical_cpu_count": 8, "total_ram_gb": 32, "available_ram_gb": 24,
    })
    captured = {}

    def fake_request(path, payload=None, timeout=None):
        if path == "/api/show":
            return {"details": {"family": "llama"}, "model_info": {
                "llama.context_length": 32768, "llama.block_count": 32,
                "llama.attention.head_count_kv": 8, "llama.attention.key_length": 128,
                "llama.attention.value_length": 128,
            }}
        captured.update(path=path, payload=payload, timeout=timeout)
        return {"message": {"content": "سلام"}}

    monkeypatch.setattr(ollama, "_request", fake_request)
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "qwen2.5:7b", "size": 4_000_000_000}])
    assert ollama.chat("سلام") == "سلام"
    assert captured["path"] == "/api/chat"
    assert captured["payload"]["model"] == "qwen2.5:7b"
    assert captured["payload"]["options"]["num_ctx"] == 4096
    assert captured["payload"]["options"]["num_thread"] == 2
    assert captured["timeout"] == 17


def test_settings_accept_independent_model_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    saved = db.update_settings({
        "chat_ollama_model": "qwen2.5:7b",
        "learning_ollama_model": "gpt-oss:20b",
        "programming_ollama_model": "qwen3:14b",
        "chat_max_concurrent_jobs": 2,
        "learning_max_concurrent_jobs": 3,
        "programming_max_concurrent_jobs": 1,
    })
    assert saved["chat_ollama_model"] == "qwen2.5:7b"
    assert saved["learning_ollama_model"] == "gpt-oss:20b"
    assert saved["programming_ollama_model"] == "qwen3:14b"
    assert saved["chat_max_concurrent_jobs"] == 2
    assert saved["learning_max_concurrent_jobs"] == 3
    assert saved["programming_max_concurrent_jobs"] == 1


def test_existing_generic_ollama_preferences_seed_new_profiles(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    db.update_settings({
        "ollama_model": "custom-local-model:latest",
        "ollama_num_ctx": 3072,
        "ollama_num_thread": 3,
        "ollama_timeout_seconds": 45,
    })
    with db.settings_connection() as conn:
        conn.execute(
            "DELETE FROM settings WHERE key LIKE 'chat_ollama_%' "
            "OR key LIKE 'learning_ollama_%' OR key LIKE 'programming_ollama_%'"
        )
    db.init_databases()
    settings = db.get_settings()
    assert settings["chat_ollama_model"] == "custom-local-model:latest"
    assert settings["learning_ollama_model"] == db.SETTING_DEFAULTS["learning_ollama_model"]
    assert settings["programming_ollama_model"] == db.SETTING_DEFAULTS["programming_ollama_model"]
    for prefix in ("chat", "learning", "programming"):
        assert settings[f"{prefix}_ollama_num_ctx"] == 3072
        assert settings[f"{prefix}_ollama_num_thread"] == 3
        assert settings[f"{prefix}_ollama_timeout_seconds"] == 45



def test_legacy_temporary_codex_variant_seeds_chat_profile_from_base_model(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    monkeypatch.delenv("CHAT_OLLAMA_MODEL", raising=False)
    db.init_databases()
    legacy_variant = "qwen2.5:7b-codex-ctx2048"
    db.update_settings({"ollama_model": legacy_variant})
    with db.settings_connection() as conn:
        conn.execute("DELETE FROM settings WHERE key='chat_ollama_model'")

    db.init_databases()
    settings = db.get_settings()

    assert settings["chat_ollama_model"] == "qwen2.5:7b"
    assert settings["ollama_model"] == legacy_variant


def test_ollama_chat_sends_ram_aware_keep_alive_and_profile_options(monkeypatch):
    captured = {}
    monkeypatch.setattr(ollama, "get_settings", lambda: {
        "chat_ollama_model": "qwen2.5:7b",
        "chat_ollama_num_ctx": 4096,
        "chat_ollama_num_thread": 0,
        "chat_ollama_timeout_seconds": 120,
        "ollama_num_ctx": 2048,
        "ollama_num_thread": 0,
        "ollama_timeout_seconds": 120,
    })
    monkeypatch.setattr(ollama, "detect_hardware", lambda: {
        "logical_cpu_count": 8,
        "total_ram_gb": 32,
        "available_ram_gb": 25,
    })
    def fake_request(path, payload=None, timeout=None):
        if path == "/api/show":
            return {"details": {"family": "llama"}, "model_info": {
                "llama.context_length": 32768, "llama.block_count": 1,
                "llama.attention.head_count_kv": 1, "llama.attention.key_length": 1,
                "llama.attention.value_length": 1,
            }}
        captured.update(path=path, payload=payload, timeout=timeout)
        return {"message": {"content": "ok"}}
    monkeypatch.setattr(ollama, "_request", fake_request)
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "qwen2.5:7b", "size": 4_000_000_000}])

    assert ollama.chat("hello", purpose="chat") == "ok"
    assert captured["payload"]["keep_alive"] == "5m"
    assert captured["payload"]["options"]["num_ctx"] == 4096


def test_ollama_chat_respects_configured_context_when_ram_budget_allows(monkeypatch):
    captured = {}
    monkeypatch.setattr(ollama, "get_settings", lambda: {
        "chat_ollama_model": "qwen2.5:7b",
        "chat_ollama_num_ctx": 8192,
        "chat_ollama_num_thread": 0,
        "chat_ollama_timeout_seconds": 120,
        "ollama_num_ctx": 2048,
        "ollama_num_thread": 0,
        "ollama_timeout_seconds": 120,
        "cpu_resource_limit_percent": 50,
        "ram_budget_max_gb": 9,
        "ram_safety_reserve_gb": 4,
    })
    monkeypatch.setattr(ollama, "detect_hardware", lambda: {
        "logical_cpu_count": 8,
        "total_ram_gb": 32,
        "available_ram_gb": 25,
    })
    monkeypatch.setattr(
        ollama,
        "_request",
        lambda path, payload=None, timeout=None: (
            {"details": {"family": "llama"}, "model_info": {
                "llama.context_length": 32768, "llama.block_count": 1,
                "llama.attention.head_count_kv": 1, "llama.attention.key_length": 1,
                "llama.attention.value_length": 1,
            }}
            if path == "/api/show"
            else captured.update(payload=payload) or {"message": {"content": "ok"}}
        ),
    )
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "qwen2.5:7b", "size": 4_000_000_000}])

    assert ollama.chat("hello", purpose="chat") == "ok"
    assert captured["payload"]["keep_alive"] == "1m"
    assert captured["payload"]["options"]["num_ctx"] == 8192
    assert captured["payload"]["options"]["num_thread"] == 4


def test_ollama_programming_model_is_unloaded_after_request(monkeypatch):
    captured = {}
    monkeypatch.setattr(ollama, "get_settings", lambda: {
        "programming_ollama_model": "qwen3:14b",
        "programming_ollama_num_ctx": 4096,
        "programming_ollama_num_thread": 0,
        "programming_ollama_timeout_seconds": 120,
        "programming_source_max_chars": 12000,
        "ollama_num_ctx": 2048,
        "ollama_num_thread": 0,
        "ollama_timeout_seconds": 120,
    })
    monkeypatch.setattr(ollama, "detect_hardware", lambda: {
        "logical_cpu_count": 8,
        "total_ram_gb": 32,
        "available_ram_gb": 25,
    })
    monkeypatch.setattr(
        ollama, "_request",
        lambda path, payload=None, timeout=None: (
            {"details": {"family": "qwen"}, "model_info": {
                "qwen.context_length": 32768, "qwen.block_count": 1,
                "qwen.attention.head_count_kv": 1, "qwen.attention.key_length": 1,
                "qwen.attention.value_length": 1,
            }}
            if path == "/api/show"
            else captured.update(payload=payload) or {"message": {"content": "ok"}}
        ),
    )
    monkeypatch.setattr(ollama, "list_models", lambda: [{"name": "qwen3:14b", "size": 8_000_000_000}])

    assert ollama.chat("review this code", purpose="programming") == "ok"
    assert captured["payload"]["keep_alive"] == "0"



def test_resource_limit_settings_are_persisted(tmp_path, monkeypatch):
    monkeypatch.setattr(db.defaults, "settings_db_path", str(tmp_path / "settings.db"))
    monkeypatch.setattr(db.defaults, "learning_db_path", str(tmp_path / "learning.db"))
    db.init_databases()
    saved = db.update_settings({
        "cpu_resource_limit_percent": 75,
        "ram_resource_limit_percent": 80,
        "gpu_resource_limit_percent": 65,
        "ram_budget_max_gb": 20,
        "ram_safety_reserve_gb": 5,
        "chat_model_keep_alive": "10m",
        "learning_model_keep_alive": "5m",
        "programming_model_keep_alive": "0",
    })
    assert saved["cpu_resource_limit_percent"] == 75
    assert saved["ram_resource_limit_percent"] == 80
    assert saved["gpu_resource_limit_percent"] == 65
    assert saved["gpu_enabled"] is False
    assert saved["ram_budget_max_gb"] == 20
    assert saved["ram_safety_reserve_gb"] == 5
    assert saved["chat_model_keep_alive"] == "10m"
    assert saved["learning_model_keep_alive"] == "5m"
    assert saved["programming_model_keep_alive"] == "0"


def test_gpu_disabled_forces_cpu_option_on_inference_payload(monkeypatch):
    monkeypatch.setattr(ollama, "get_settings", lambda: {"ollama_base_url": "http://127.0.0.1:11434", "ollama_timeout_seconds": 5, "gpu_enabled": False})
    monkeypatch.setattr(ollama, "_base_url", lambda: "http://127.0.0.1:11434")
    captured = {}
    class Response:
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, size): return b'{"message":{"content":"ok"}}'
    def fake_open(request, timeout):
        captured["payload"] = __import__("json").loads(request.data.decode("utf-8"))
        return Response()
    monkeypatch.setattr(ollama.urllib.request, "build_opener", lambda *args, **kwargs: SimpleNamespace(open=fake_open))
    monkeypatch.setattr(ollama, "_ensure_resource_headroom", lambda: None)
    monkeypatch.setattr(ollama, "_INFERENCE_LOCK", __import__("threading").Lock())
    result = ollama._request("/api/chat", {"model": "test", "options": {"num_ctx": 1024}})
    assert result["message"]["content"] == "ok"
    assert captured["payload"]["options"]["num_gpu"] == 0



def test_windows_ollama_start_prefers_the_installed_desktop_app(monkeypatch, tmp_path):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    install_dir = tmp_path / "Ollama"
    install_dir.mkdir()
    executable = install_dir / "ollama.exe"
    executable.write_bytes(b"test")
    desktop_app = install_dir / "ollama app.exe"
    desktop_app.write_bytes(b"test")
    captured = {}
    process = object()

    monkeypatch.setattr(bootstrap.platform, "system", lambda: "Windows")

    def fake_popen(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs
        return process

    monkeypatch.setattr(bootstrap.subprocess, "Popen", fake_popen)

    assert bootstrap._start_ollama_runtime(str(executable)) is process
    assert captured["command"] == [str(desktop_app), "--hide", "--fast-startup"]
    assert captured["kwargs"]["stdin"] is subprocess.DEVNULL
    assert captured["kwargs"]["stdout"] is subprocess.DEVNULL
    assert captured["kwargs"]["stderr"] is subprocess.DEVNULL
    assert captured["kwargs"]["creationflags"] == (
        getattr(subprocess, "CREATE_NO_WINDOW", 0)
        | getattr(subprocess, "DETACHED_PROCESS", 0)
    )


def test_windows_ollama_cli_only_install_starts_serve_without_desktop_app(monkeypatch, tmp_path):
    bootstrap = _load_startup_bootstrap()
    executable = tmp_path / "ollama.exe"
    executable.write_bytes(b"test")
    captured = {}
    monkeypatch.setattr(bootstrap.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        bootstrap.subprocess, "Popen",
        lambda command, **kwargs: captured.update(command=command, kwargs=kwargs) or object(),
    )

    bootstrap._start_ollama_runtime(str(executable))

    assert captured["command"] == [str(executable), "serve"]


def test_posix_ollama_start_uses_a_detached_user_process(monkeypatch, tmp_path):
    bootstrap = _load_startup_bootstrap()
    executable = tmp_path / "ollama"
    executable.write_bytes(b"test")
    captured = {}
    monkeypatch.setattr(bootstrap.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        bootstrap.subprocess, "Popen",
        lambda command, **kwargs: captured.update(command=command, kwargs=kwargs) or object(),
    )

    bootstrap._start_ollama_runtime(str(executable))

    assert captured["command"] == [str(executable), "serve"]
    assert captured["kwargs"]["start_new_session"] is True


def test_ollama_readiness_starts_runtime_once_and_waits_for_api(monkeypatch):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    attempts = []
    starts = []
    responses = iter([
        subprocess.CompletedProcess(["ollama", "list"], 1, "", "server unavailable"),
        subprocess.CompletedProcess(["ollama", "list"], 0, "NAME ID SIZE\n", ""),
    ])
    monkeypatch.setattr(
        bootstrap, "_ollama_list",
        lambda _executable, **_kwargs: attempts.append(True) or next(responses),
    )
    monkeypatch.setattr(
        bootstrap, "_start_ollama_runtime",
        lambda _executable: starts.append(True) or object(),
    )
    monkeypatch.setattr(bootstrap.time, "sleep", lambda _seconds: None)

    result = bootstrap._ensure_ollama_server("ollama", wait_seconds=2, poll_interval=0)

    assert result.returncode == 0
    assert len(attempts) == 2
    assert len(starts) == 1


def test_ollama_readiness_fails_closed_when_started_runtime_never_becomes_ready(monkeypatch):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    monkeypatch.setattr(
        bootstrap, "_ollama_list",
        lambda _executable, **_kwargs: subprocess.CompletedProcess(
            ["ollama", "list"], 1, "", "server unavailable"
        ),
    )
    monkeypatch.setattr(bootstrap, "_start_ollama_runtime", lambda _executable: object())
    monkeypatch.setattr(bootstrap.time, "sleep", lambda _seconds: None)

    with pytest.raises(RuntimeError, match="API"):
        bootstrap._ensure_ollama_server("ollama", wait_seconds=0.02, poll_interval=0)

def test_startup_keeps_local_ui_available_when_runtime_prerequisites_are_unavailable(monkeypatch, capsys):
    import subprocess

    bootstrap = _load_startup_bootstrap()
    captured = {}
    monkeypatch.setattr(bootstrap, "_inside_project_venv", lambda: True)
    monkeypatch.setattr(bootstrap, "_ensure_dependencies", lambda _dev: None)
    monkeypatch.setattr(bootstrap, "_ensure_state_broker", lambda: False)

    def fail_ollama():
        raise subprocess.TimeoutExpired("ollama list", timeout=30)

    monkeypatch.setattr(bootstrap, "_ensure_ollama", fail_ollama)
    monkeypatch.setattr(bootstrap.sys, "argv", ["run.py"])

    def fake_run(command, **_kwargs):
        captured["command"] = command
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(bootstrap, "_run", fake_run)

    assert bootstrap.main() == 0
    assert captured["command"][1:3] == ["-m", "uvicorn"]
    output = capsys.readouterr()
    assert "حالت محدود" in output.err or "حالت محدود" in output.out


def test_check_only_reports_unavailable_runtime_prerequisites_without_starting_ui(monkeypatch):
    bootstrap = _load_startup_bootstrap()
    monkeypatch.setattr(bootstrap, "_inside_project_venv", lambda: True)
    monkeypatch.setattr(bootstrap, "_ensure_dependencies", lambda _dev: None)
    monkeypatch.setattr(bootstrap, "_ensure_state_broker", lambda: False)
    monkeypatch.setattr(bootstrap, "_ensure_ollama", lambda: [])
    monkeypatch.setattr(bootstrap.sys, "argv", ["run.py", "--check-only"])
    monkeypatch.setattr(
        bootstrap, "_run",
        lambda *_args, **_kwargs: pytest.fail("check-only must not start Uvicorn"),
    )

    assert bootstrap.main() == 2


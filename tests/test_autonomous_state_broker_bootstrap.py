from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


def test_startup_uses_native_user_state_without_broker_or_shell():
    source = (ROOT / "run.py").read_text(encoding="utf-8")
    bootstrap = source[source.index("def _ensure_state_broker"):source.index("\ndef main()")]
    main = source[source.index("def main()"):]

    assert "from app.autonomous_engineering_native_transport import setup_native_state" in bootstrap
    assert "setup_native_state()" in bootstrap
    assert 'os.environ["AUTONOMOUS_ENGINEERING_STATE_BACKEND"] = "native"' in main
    assert "ensure_autonomous_state_broker.ps1" not in bootstrap
    assert "ensure_autonomous_state_broker_posix.py" not in bootstrap
    assert "Start-Process" not in bootstrap
    assert "subprocess.run" not in bootstrap
    assert main.index('load_dotenv(ROOT / ".env", override=False)') < main.index(
        'os.environ["AUTONOMOUS_ENGINEERING_STATE_BACKEND"] = "native"'
    )
    assert main.index('os.environ["AUTONOMOUS_ENGINEERING_STATE_BACKEND"] = "native"') < main.index(
        "_ensure_state_broker()"
    )


def test_native_state_bootstrap_reports_setup_failure_without_elevation(monkeypatch, capsys):
    from app import autonomous_engineering_native_transport as native
    import run

    monkeypatch.setattr(native, "setup_native_state", lambda: (_ for _ in ()).throw(PermissionError()))
    assert run._ensure_state_broker() is False
    output = capsys.readouterr()
    assert "فضای بومی ثبت وضعیت آماده نشد" in output.err


def test_native_state_bootstrap_initializes_current_user_storage(monkeypatch):
    from app import autonomous_engineering_native_transport as native
    import run

    monkeypatch.setattr(native, "setup_native_state", lambda: {
        "ready": True, "runtime": "native-python"
    })
    assert run._ensure_state_broker() is True


def test_native_runtime_has_no_machine_state_or_service_identity_contract():
    source = (ROOT / "app" / "autonomous_engineering_native_config.py").read_text(encoding="utf-8")
    resolver = source[source.index("def resolve_native_state_directory"):source.index(
        "def validate_native_state_root"
    )]
    assert "machine_state()" not in resolver
    assert "PROGRAMDATA" not in resolver
    assert "user_data_path" in resolver
    assert "AUTONOMOUS_ENGINEERING_PROGRESS_DIR" in resolver

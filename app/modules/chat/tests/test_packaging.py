from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


MODULE_ROOT = Path(__file__).resolve().parents[1]


def test_chat_module_builds_and_runs_without_host_package(tmp_path):
    target = tmp_path / "installed"
    conversation_db = tmp_path / "chat.sqlite3"
    audit_db = tmp_path / "chat-audit.sqlite3"
    subprocess.run(
        [
            sys.executable, "-m", "pip", "install",
            
            "--target", str(target), str(MODULE_ROOT),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=120,
    )
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["CHAT_MODULE_DB_PATH"] = str(conversation_db)
    env["CHAT_MODULE_AUDIT_DB_PATH"] = str(audit_db)
    subprocess.run(
        [
            sys.executable, "-I", "-c",
            (
                "import sys; "
                f"sys.path.insert(0, {str(target)!r}); "
                "import chat; chat.configure(); "
                "from chat import audit, feedback, history, storage; "
                "assert callable(storage.configure); "
                "conversation=history.create_conversation(); "
                "user=history.append_user_message(conversation['id'],'portable question'); "
                "answer=history.append_assistant_message(conversation['id'],'portable answer'); "
                "feedback.set_message_feedback(conversation['id'],answer['id'],1); "
                "assert history.list_messages(conversation['id'])[1]['feedback_rating']==1; "
                "audit_id=audit.record_research_run(question='q',answer='a',"
                "sources=[],review_status='no_sources',review=None,duration_ms=1); "
                "assert audit_id>0; "
                "assert user['content']=='portable question'"
            ),
        ],
        cwd=tmp_path,
        env=env,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert conversation_db.is_file()
    assert audit_db.is_file()
    installed_package = target / "chat"
    assert (installed_package / "api" / "app.py").is_file()
    assert (installed_package / "templates" / "index.html").is_file()
    assert (installed_package / "templates" / "conversations.html").is_file()
    assert (installed_package / "assets" / "ui" / "chat-conversations.js").is_file()
    assert (installed_package / "assets" / "ui" / "chat-conversations.css").is_file()


def test_chat_manifest_declares_verified_standalone_contract():
    root = Path(__file__).resolve().parents[1]
    manifest = (root / "module.toml").read_text(encoding="utf-8")
    assert "standalone = true" in manifest
    assert "standalone = false" not in manifest
    assert "external = []" in manifest
    assert 'entrypoint = "chat.api.app:create_app"' in manifest
    assert "[database]" in manifest
    assert "owned = true" in manifest
    assert "audit_schema_migrations = \"checksummed\"" in manifest
    assert "settings_schema_migrations = \"checksummed\"" in manifest
    assert "[dependencies.learning]" in manifest
    assert "optional = true" in manifest
    assert "protocol = \"http\"" in manifest
    assert "fallback = \"no_op_without_crash_when_disabled_or_unavailable\"" in manifest
    assert "remote_authentication = \"required_bearer_token_env:CHAT_API_TOKEN\"" in manifest
    assert 'ownership = "chat"' in manifest

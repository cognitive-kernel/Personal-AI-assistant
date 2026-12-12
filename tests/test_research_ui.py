from pathlib import Path


def test_chat_ui_uses_persistent_research_queue_and_polls_task_result():
    page = (Path(__file__).parents[1] / "app" / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert '"/api/research/tasks"' in page
    assert '"/api/tasks/"+taskId' in page
    assert 'document.getElementById("chat-conversation-select")' in page
    assert 'current.status==="succeeded"' in page
    assert '"پاسخ ذخیره شد."' in page
    assert 'در حال ثبت پیام و صف‌بندی پاسخ…' in page
    assert 'در حال ثبت پیام و صف‌بندی پاسخ…' in page
    assert 'id="task-manager-section"' in page
    assert 'new URLSearchParams({limit:"50"})' in page
    assert 'query.set("cursor",taskNextCursor)' in page
    assert 'id="load-more-tasks"' in page
    assert '"/api/tasks/"+task.id+"/pause"' in page
    assert '"/api/tasks/"+task.id+"/resume"' in page
    assert '"/api/tasks/"+task.id+"/cancel"' in page
    assert 'در حال پاسخ‌گویی' not in page

def test_task_manager_ui_exposes_confirmed_deletion_for_inactive_tasks():
    page = (Path(__file__).parents[1] / "app" / "static" / "index.html").read_text(
        encoding="utf-8"
    )
    assert 'textContent="حذف وظیفه"' in page
    assert 'api("/api/tasks/"+encodeURIComponent(task.id),{method:"DELETE"})' in page
    assert '["queued","paused","cancelled","succeeded","failed"].includes(task.status)' in page
    assert 'window.confirm("وظیفهٔ #"+task.id' in page



def test_research_form_uses_versioned_chat_conversation_contract():
    page = (Path(__file__).resolve().parents[1] / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert 'api("/api/chat/v1/conversations"' in page
    assert "X-Contract-Version" in page

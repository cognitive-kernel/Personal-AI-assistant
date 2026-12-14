from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "app" / "modules" / "chat"


def test_chat_feedback_ui_is_owned_and_served_by_the_chat_module():
    template = (MODULE / "templates" / "conversations.html").read_text(encoding="utf-8")
    script = (MODULE / "assets" / "ui" / "chat-conversations.js").read_text(encoding="utf-8")
    stylesheet = (MODULE / "assets" / "ui" / "chat-conversations.css").read_text(encoding="utf-8")
    page = (ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")

    assert 'id="chat-conversation-select"' in template
    assert 'id="chat-messages"' in template
    assert '"/api/chat/v1/conversations/"' in script
    assert '"/api/chat/v1/ui"' in script
    assert "dashboardCore" not in script
    assert "innerHTML" not in script
    assert ".chat-message" in stylesheet
    assert 'id="chat-module-root"' in page
    assert 'src="/api/chat/v1/ui.js"' in page
    assert "function renderChatMessages" not in page
    assert "refreshConversations();" not in page

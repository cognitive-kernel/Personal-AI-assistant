from pathlib import Path

from chat.api.routes import router, chat_module_ui


MODULE_ROOT = Path(__file__).resolve().parents[1]


def test_chat_ui_assets_and_template_are_module_owned():
    assert (MODULE_ROOT / "templates" / "conversations.html").is_file()
    assert (MODULE_ROOT / "assets" / "ui" / "chat-conversations.js").is_file()
    assert (MODULE_ROOT / "assets" / "ui" / "chat-conversations.css").is_file()
    response = chat_module_ui()
    assert 'id="chat-conversation-select"' in response.body.decode("utf-8")


def test_chat_ui_routes_are_versioned_and_module_owned():
    routes = {(route.path, tuple(sorted(route.methods or ()))) for route in router.routes}
    assert ("/api/chat/v1/ui", ("GET",)) in routes
    assert ("/api/chat/v1/ui.js", ("GET",)) in routes
    assert ("/api/chat/v1/ui.css", ("GET",)) in routes


def test_chat_browser_client_does_not_depend_on_host_dashboard_primitives():
    source = (MODULE_ROOT / "assets" / "ui" / "chat-conversations.js").read_text(encoding="utf-8")
    assert "dashboardCore" not in source
    assert "X-Contract-Version" in source
    assert "innerHTML" not in source
    assert "fetch(" in source

from pathlib import Path


def test_ai_learning_ui_uses_only_the_host_navigation_entrypoint():
    module_root = Path(__file__).resolve().parents[1]
    page = (module_root / "assets" / "dashboard" / "index.html").read_text(encoding="utf-8")
    navigation = page.split('<nav class="main-nav" aria-label="ناوبری ماژول">', 1)[1].split("</nav>", 1)[0]
    assert '<a href="/">بازگشت به فرم اصلی</a>' in navigation
    assert "/autonomous-engineering" not in navigation
    assert "/page/" not in navigation
    assert 'href="/ai-learning"' not in navigation

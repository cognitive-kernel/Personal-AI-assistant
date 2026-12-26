from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_broker_setup_is_explicit_and_does_not_require_a_runner_or_fixed_shell_version():
    static = ROOT / "assets" / "ui"
    status = (static / "autonomous-engineering-status.js").read_text(encoding="utf-8")
    controls = (static / "autonomous-engineering-controls.js").read_text(encoding="utf-8")
    page = (static / "index.html").read_text(encoding="utf-8")

    assert 'id="setup-state-broker"' in page
    assert 'request("broker/setup"' in controls
    assert "timeoutMs: 300000" in controls
    assert "فقط پس از فشردن دکمهٔ زیر" in status
    assert "Runner برای نصب Broker لازم نیست" in status
    assert "Runner فقط قابلیت اجرای Workflow را فراهم می‌کند" in status
    assert "در صورت ردشدن UAC یا نبود Runner" not in status
    assert "powershell.exe" not in status
    assert "برنامه هنگام شروع برای نصب یا ترمیم" not in status


def test_autonomous_engineering_ui_navigates_only_back_to_the_host():
    navigation = (ROOT / "assets" / "ui" / "index.html").read_text(encoding="utf-8")
    nav = navigation.split('<nav class="main-nav" aria-label="ناوبری ماژول">', 1)[1].split("</nav>", 1)[0]
    assert '<a href="/">بازگشت به فرم اصلی</a>' in nav
    assert "/ai-learning" not in nav
    assert "/page/" not in nav


def test_local_queue_blocker_copy_does_not_claim_to_disable_cloud_dispatch():
    status = (ROOT / "assets" / "ui" / "autonomous-engineering-status.js").read_text(encoding="utf-8")

    assert '"صف اجرای محلی مسدود است"' in status
    assert '"وظیفهٔ محلی غیرفعال است؛ اجرای ابری مستقل' not in status
    assert 'ارسال وظیفهٔ محلی غیرفعال است؛ اجرای ابری مستقل از این صف و checkpointهای محلی است.' in status
    assert '"وظیفهٔ جدید مسدود است"' not in status
    assert '"صف مهندسی متوقف است؛ برای ادامه از آخرین وضعیت"' not in status
    assert '"صف اجرای محلی/زمان‌بندی‌شده متوقف است؛ ارسال وظیفهٔ ابری مستقل است.' in status

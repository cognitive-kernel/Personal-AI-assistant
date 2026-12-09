# AI Learning — گزارش تفکیک و استقلال ماژول

## وضعیت جاری

- Module: `app/modules/ai_learning`
- Branch: `module/ai-learning-independence`
- Base: `refactor/independent-module-layout`
- Distribution: `portable-ai-learning`
- Import package: `ai_learning`
- Python: `>=3.10`
- Core mandatory third-party dependencies: none
- Private persistence: SQLite، schema version 7
- Package entrypoint: `ai_learning.api.app:create_app`
- Standalone CLI: `portable-ai-learning`
- Manifest: `standalone=false` تا تکمیل پذیرش repository-level و Host composition

## تغییرات انجام‌شده

### 1. بسته‌بندی مستقل
- `pyproject.toml` برای توزیع مستقل `portable-ai-learning` تنظیم شد.
- لایه‌های `api`، `domain`، `application`، `adapters` و `infrastructure` به package map صریح اضافه شدند.
- `dependencies = []`؛ نصب core نباید FastAPI، Pydantic، Uvicorn، HTTP client یا Playwright را نصب کند.
- extras مجزا تعریف شدند:
  - `http`: FastAPI/Pydantic و HTTP client
  - `server`: FastAPI/Pydantic/Uvicorn
  - `test`: pytest و نیازمندی‌های API test
  - `browser`: Playwright
  - `web`: وابستگی‌های اختیاری HTTP
- command line entrypoint برای `portable-ai-learning` تعریف شد.
- dashboard و browser extension به‌عنوان package data تعریف شدند.

### 2. مستندات و مرز مسئولیت
- README نصب core و extras، API مستقل، loopback-only binding، database اختصاصی، Ollama HTTP adapter و layout لایه‌ها را شرح می‌دهد.
- تنظیمات Ollama از طریق environment variables به ماژول می‌رسند؛ Host نباید callable یا import داخلی خود را به core تزریق کند.
- Playwright/Chromium فقط برای visible browser automation لازم است و پیش‌نیاز نصب/import/evaluation core نیست.

### 3. تست‌های معماری و بسته‌بندی
- `tests/test_architecture.py`: منع import مستقیم Host و sibling modules در runtime package.
- `tests/test_packaging.py`: نصب core بدون dependency، نصب HTTP extra، نصب server extra و بررسی package assets و CLI.
- dedicated workflow فایل `.github/workflows/ai-learning-standalone.yml` اضافه شده است.
- workflow فقط پوشه AI Learning را خارج از checkout مخزن کپی می‌کند؛ سپس تست‌ها و core smoke test را در محیط جدا اجرا می‌کند.

## شواهد GitHub Actions

- Dedicated workflow run: [#48220462690](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462690)
- Linux: **225 passed**؛ core clean-install smoke test موفق.
- Windows: **225 passed**؛ core clean-install smoke test موفق.
- Windows job: [148019013686](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462690)
- هر دو سیستم:
  - فقط پوشه ماژول خارج از checkout استفاده شد.
  - نصب و اجرای تست‌های خود ماژول موفق بود.
  - core با `python -I -S` و بدون optional dependencies import و اجرا شد.
  - نبود Host namespace و نبود API/Playwright در core بررسی شد.
  - SQLite schema version 7 و dashboard/browser-extension package assets بررسی شدند.

## وضعیت تست یکپارچه مخزن

موفقیت تست مستقل ماژول به معنی سبز بودن کل مخزن نیست:

- [Independent Module Tests run #48220462696](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462696): job مربوط به `ai_learning (isolated)` موفق است.
- در همان run، job مجزای `Legacy schema registry Host orchestration` شکست خورده؛ full-project acceptance suite به علت آن اجرا نشده است.
- [General tests run #48220462762](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462762): تست کلی Windows و Linux شکست خورده‌اند؛ این نتیجه مستقل از dedicated AI Learning workflow است و نباید به‌عنوان شکست 225 تست خود ماژول گزارش شود.
- [Dependency audit run #48220462627](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462627): موفق.

## کارهای باقی‌مانده

- [ ] بررسی کامل تمام runtime imports و dependency edges با تمرکز بر compatibility facades.
- [ ] بررسی کامل Host adapter و route registration؛ تأیید شود Host صرفاً از API/HTTP contract استفاده کند.
- [ ] تکمیل تست contract برای Ollama HTTP، DNS-pinned network transport و خطاهای provider.
- [ ] بازبینی security boundary: loopback enforcement، remote bind denial و API route exposure.
- [ ] بازبینی migration upgrade/rollback از schemaهای قدیمی به schema v7 و عدم دسترسی به Host DB.
- [ ] بررسی browser subprocess lifecycle، timeout، recovery و resource cleanup در Windows/Linux.
- [ ] رفع و بازاجرای Legacy schema registry Host-orchestration gate در سطح مخزن.
- [ ] اجرای full-project acceptance پس از رفع schema gate.
- [ ] بررسی کامل diff و PR قبل از تغییر `standalone=false`.
- [ ] local Windows validation در صورت نیاز پروژه.
- [ ] عدم merge به `main` تا تکمیل تمام gates و بازبینی نهایی.

## معیار انتخاب ماژول بعدی

Dedicated GitHub Actions هر دو سیستم Linux و Windows برای AI Learning موفق شده است (225/225 در هر سیستم). بنابراین شرط تست مستقل ویندوز برقرار است و می‌توان ماژول بعدی را انتخاب کرد. با این حال، این تأیید به معنی پذیرش کامل repository-level نیست؛ blocker مربوط به legacy schema registry باید جداگانه پیگیری شود.

## اصل ایمنی انتشار

`standalone=false` باقی می‌ماند تا Host composition، migration ownership و full-project acceptance تأیید شوند. این گزارش صرفاً وضعیت شاخه کاری را ثبت می‌کند؛ هیچ merge به `main` انجام نشده است.

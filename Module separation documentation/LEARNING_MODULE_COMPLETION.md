# گزارش تفکیک و استقلال ماژول Learning

## وضعیت فعلی

- Module: `app/modules/learning`
- Branch: `module/learning-independence`
- PR: [#922](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-learning`
- Import package: `learning_module`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `test`
- Private database: SQLite schema version 4
- HTTP: route factories for Learning review, source and verification contracts
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / LEGACY_HOST_SCHEMA_GATE_BLOCKED`
- `standalone=false` تا تکمیل بازبینی consumerها و migration gates

## مرز مسئولیت

Learning مالک:
- learning domain، curriculum/prerequisite graph، rubric/assessment review و candidate lifecycle.
- task orchestration adapters و module-owned Task Runtime HTTP client.
- source discovery/review integration clients.
- private persistence و schema/migrations.
- oracle/rubric evaluation، golden fixtures و generated artifacts.
- UI assets، docs و prompt package data.

Learning با Knowledge reviewer، Sandbox، Task Runtime، Research و Experience از طریق HTTP clients نسخه‌دار یا injected ports ارتباط می‌گیرد. مدل/LLM و Host settings از طریق adapter/port تزریق می‌شوند. runtime package به Host یا sibling module import وابسته نیست.

## تغییرات انجام‌شده

- حذف FastAPI، Pydantic و OpenTelemetry از mandatory runtime dependencies؛ core بدون third-party runtime dependency.
- انتقال FastAPI/Pydantic و HTTP TestClient به optional `http`/`test` extras.
- اصلاح test-only imports از `app.modules.learning` به public package `learning_module`.
- اصلاح generated-artifact test و diagnostic command برای اجرای package مستقل.
- افزودن AST boundary test برای ممنوعیت Host و sibling imports.
- تفکیک packaging tests به core clean install و optional HTTP install.
- core smoke test با Python `-I -S`، private DB schema v4، نبود Host و نبود FastAPI/Pydantic/httpx/OpenTelemetry.
- حفظ UI assets، docs، prompts، fixtures و scripts به‌عنوان package data.

## Database و legacy compatibility

- دیتابیس اختصاصی از طریق `LEARNING_MODULE_DB_PATH` و schema version 4.
- legacy schema fragments و source-index transfer قراردادهای versioned متعلق به package هستند؛ Host registry فقط برای upgrade از دیتابیس مشترک قدیمی آن‌ها را compose می‌کند.
- Knowledge factual-data transfer، Sandbox/Task Runtime ports و Learning reviewer HTTP client در سطح module boundary تعریف شده‌اند.

**اصلاح وضعیت ممیزی در ۲۰۲۶-۱۲-۲۱:** موارد ۴۰/۳۸ و باقی‌ماندن جدول‌های Self Improvement، گزارش‌های تاریخی هستند و نباید به‌عنوان blocker جاری تکرار شوند. تست فعلی `tests/test_schema_registry.py` چهل fingerprint متمایز برای migrationهای Learning از نسخه ۱ تا ۴۰ را بررسی می‌کند. در کد فعلی، cutover نسخه ۵۹ و تابع `apply_legacy_learning_schema_cutover` برای انتقال مالکیت و حذف جدول‌های legacy پس از تطبیق fingerprint تعریف شده‌اند. با این حال، اجرای پذیرش Host روی SHA جاری و بررسی انتقال داده/rollback همچنان باید جداگانه مستند شود.

## شواهد تست

- Dedicated workflow: [Learning Standalone run #48128038723](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038723)
- Linux: **282 passed**؛ core clean-install smoke test موفق.
- Windows: **282 passed**؛ core clean-install smoke test موفق.
- Independent Module Tests: job `learning (isolated)` موفق در [run #48128039261](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128039261).
- Learning Host composition and review integration job نیز موفق است.
- Dependency Audit موفق در [run #48128038721](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038721).
- گزارش شکست قدیمی Host legacy schema registry با وضعیت کد فعلی منطبق نیست؛ این مورد از فهرست blockerهای جاری حذف شده است. Full Test Suite همچنان طبق سیاست پروژه تا استقلال کامل ۱۷ ماژول اجرا نمی‌شود.

## موارد باقی‌مانده

- [ ] اجرای مجدد پذیرش هدفمند Host legacy schema registry روی SHA جاری، شامل fingerprint، backup، row preservation، migration و integrity.
- [ ] تکمیل بررسی factual-data transfer/rollback و اثبات cutover روی دیتابیس disposable.
- [ ] بازبینی legacy Learning factual-data transfer/rollback و Host task-ownership cutover.
- [ ] بازبینی injected Sandbox/Task Runtime ports و lease/checkpoint fencing.
- [ ] بازبینی Learning reviewer HTTP contract و Research/Experience integrations.
- [ ] full-project integration فقط پس از پاس شدن معیار استقلال هر ۱۷ ماژول و ادغام آن‌ها در main؛ تا آن زمان Full Test Suite اجرا نشود.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows ثابت می‌کنند Learning package بدون Host قابل نصب، import، تست و ارزیابی است. موفقیت Host composition نیز در شواهد تاریخی ثبت شده است. موانع جاری این ماژول، factual-data transfer/rollback، task ownership و fencing، قرارداد reviewer و پذیرش واقعی Windows هستند؛ خطای قدیمی ۴۰/۳۸ blocker جاری محسوب نمی‌شود.

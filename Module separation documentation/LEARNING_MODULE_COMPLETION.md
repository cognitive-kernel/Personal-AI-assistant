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

**محدودیت مهم:** Host legacy schema registry هنوز دو gate را fail می‌کند:
1. تست canonical fingerprint تعداد 40 fingerprint یکتا می‌بیند، در حالی که assertion فعلی 38 را انتظار دارد.
2. جدول `self_improvement_proposals` هنوز در schema قدیمی Learning ایجاد می‌شود؛ انتقال و حذف آن باید در migration مالکیت Self Improvement تکمیل شود. این مورد در محدوده runtime package مستقل Learning نیست، اما مانع پذیرش یکپارچه کل پروژه است.

## شواهد تست

- Dedicated workflow: [Learning Standalone run #48128038723](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038723)
- Linux: **282 passed**؛ core clean-install smoke test موفق.
- Windows: **282 passed**؛ core clean-install smoke test موفق.
- Independent Module Tests: job `learning (isolated)` موفق در [run #48128039261](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128039261).
- Learning Host composition and review integration job نیز موفق است.
- Dependency Audit موفق در [run #48128038721](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038721).
- Legacy schema registry Host-orchestration job شکست خورده و full project acceptance suite به علت آن skip شده است.

## موارد باقی‌مانده

- [ ] اصلاح و بازبینی legacy schema registry fingerprint baseline (38 در برابر 40).
- [ ] تکمیل انتقال و حذف `self_improvement_proposals` از Learning legacy schema در Self Improvement ownership migration.
- [ ] بازبینی legacy Learning factual-data transfer/rollback و Host task-ownership cutover.
- [ ] بازبینی injected Sandbox/Task Runtime ports و lease/checkpoint fencing.
- [ ] بازبینی Learning reviewer HTTP contract و Research/Experience integrations.
- [ ] full-project integration پس از رفع blockerهای schema registry.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows ثابت می‌کنند Learning package بدون Host قابل نصب، import، تست و ارزیابی است. موفقیت Learning Host composition نیز ثبت شده؛ اما legacy schema registry و migration مالکیت Self Improvement هنوز مانع پذیرش نهایی integration هستند.

# AI Learning — گزارش تفکیک و استقلال ماژول

## وضعیت

- ماژول: `app/modules/ai_learning`
- شاخه: `module/ai-learning-independence`
- PR: [#923 — feat(ai-learning): isolate portable AI Learning module](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-ai-learning`
- Import package: `ai_learning`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `web`, `server`, `test`, `browser`
- Private persistence: SQLite; migration schema version 7
- API contract version: 1
- Release flag: `standalone=false` (integration acceptance gate remains open)

## مرز بسته

- Core package از Python standard library استفاده می‌کند و mandatory third-party runtime dependency ندارد.
- FastAPI/Pydantic و HTTP client در extra اختیاری `http`/`web` قرار دارند.
- Uvicorn فقط با extra اختیاری `server` نصب می‌شود.
- Playwright فقط با extra اختیاری `browser` و هنگام فعال‌سازی browser automation لازم است.
- CLI: `portable-ai-learning`؛ entry point: `ai_learning.api.app:main`.
- ASGI factory مستقل: `ai_learning.api.app:create_app`.
- پایگاه داده خصوصی و migrationهای checksummed در مالکیت ماژول هستند.
- Ollama embedding از adapter HTTP متعلق به خود ماژول استفاده می‌کند.
- Dashboard و browser-extension assets به‌صورت package data توزیع می‌شوند.
- هیچ import اجباری از Host یا sibling module در core مجاز نیست.

## تغییرات پیاده‌سازی

1. تبدیل `pyproject.toml` به package mapping استاندارد و معتبر TOML؛ تعریف package-dir به‌صورت جدول مستقل.
2. حذف mandatory third-party dependencies از core.
3. انتقال HTTP، server، test و browser dependencies به optional extras.
4. افزودن AST architecture-boundary test برای منع import از Host و sibling modules.
5. افزودن dedicated GitHub Actions workflow برای نصب و تست Linux و Windows.
6. اجرای هر تست خارج از repository checkout، از روی یک کپی شامل فقط پوشه AI Learning.
7. افزودن clean-install smoke test با Python isolated mode؛ بررسی عدم بارگذاری Host، FastAPI، Pydantic، Uvicorn، HTTP client و Playwright در core.
8. بررسی migration schema v7 و وجود dashboard/browser-extension assets در بسته نصب‌شده.
9. اصلاح تست evaluation برای استفاده از public package import به‌جای Host namespace.
10. اصلاح probeهای HTTP/server تا optional dependencies نصب‌شده را در subprocess حفظ کنند؛ بررسی dashboard از طریق router، نه OpenAPI، چون routeهای UI از schema مخفی هستند.

## شواهد تست مستقل

Workflow: [AI Learning Standalone — run #48220237889](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220237889)

| آزمون | Linux | Windows |
|---|---:|---:|
| نصب تست‌ها و اجرای مجموعه AI Learning | موفق | موفق |
| تست‌های ماژول | 225 passed | 225 passed |
| نصب core بدون dependencies اختیاری | موفق | موفق |
| import و بررسی APIهای core بدون Host | موفق | موفق |
| ایجاد پایگاه داده خصوصی و schema v7 | موفق | موفق |
| بررسی dashboard و browser-extension assets | موفق | موفق |
| بررسی نبود Host/HTTP/browser imports در core | موفق | موفق |

Independent Module Tests:
- job `ai_learning (isolated)` موفق در [run #48220242660](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220242660).
- Dependency Audit موفق در [run #48220242653](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220242653).

## موانع پذیرش یکپارچه مخزن

Job جداگانه `Legacy schema registry Host orchestration` هنوز شکست می‌خورد:
- تعداد fingerprintهای یکتای مشاهده‌شده 40 است، در حالی که تست baseline مقدار 38 را انتظار دارد.
- جدول `self_improvement_proposals` هنوز در مجموعه schemaهای legacy Learning مشاهده می‌شود؛ انتقال مالکیت و حذف آن باید در migration ماژول Self Improvement تکمیل شود.

این شکست در Host legacy schema registry رخ می‌دهد، نه در بسته مستقل AI Learning. بااین‌حال full-project acceptance suite به‌دلیل این gate اجرا/پذیرفته نشده است.

## موارد باز پیش از انتشار مستقل نهایی

- [ ] تکمیل migration مالکیت `self_improvement_proposals` در Self Improvement.
- [ ] اصلاح و بازبینی baseline fingerprintهای legacy schema (40 در برابر 38).
- [ ] بازبینی Host compatibility adapter و route composition؛ adapter فعلی خارج از بسته است و تنظیمات Ollama را به‌صورت مقادیر serializable در environment ماژول قرار می‌دهد. Host از in-process embedding callable استفاده نمی‌کند.
- [ ] بازبینی مسیرهای UI و API در Host composition و احراز هویت loopback.
- [ ] اجرای full-project acceptance suite پس از رفع blockerهای legacy schema.
- [ ] بازبینی نهایی diff و تصمیم درباره `standalone`.

## تصمیم

تست مستقل Linux و Windows برای AI Learning موفق است و بسته بدون Host به‌صورت clean install قابل نصب و اجراست. به‌علت باقی‌ماندن migrationهای legacy در Host registry و بازبینی نهایی Host adapter و route composition، مقدار `standalone=false` حفظ می‌شود. PR #923 باز و draft باقی می‌ماند؛ ادغام به `main` انجام نشده است.

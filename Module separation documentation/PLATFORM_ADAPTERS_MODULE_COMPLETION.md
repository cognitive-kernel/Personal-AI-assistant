# گزارش تفکیک و استقلال ماژول Platform Adapters

## وضعیت فعلی

- Module: `app/modules/platform_adapters`
- Branch: `module/platform-adapters-independence`
- PR: [#916](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/916)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-platform-adapters`
- Import package: `platform_module`
- CLI: `platform-adapters` و `python -m platform_module`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extra: `metrics` برای `psutil`
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`
- `standalone=false` تا تکمیل بازبینی consumerها و integration gates

## مرز مسئولیت

ماژول مالک این قابلیت‌هاست:
- کشف PowerShell Core/Desktop و بررسی قابلیت‌های لازم.
- کشف CPU/RAM/GPU و محاسبه budget منابع.
- private SQLite connection lifecycle و migration-history foundation.
- CLI تشخیصی JSON با قرارداد `platform-adapters.diagnostics.v1`.

ماژول به Host یا sibling module import وابسته نیست. تنظیمات سطح برنامه و lifecycle اتصال سرویس‌ها در Host composition root باقی می‌ماند. LLM Runtime مالک telemetry مصرف مدل است و نباید به این ماژول به‌عنوان shared internal dependency وابسته شود.

## تغییرات انجام‌شده

- افزودن console script مستقل `platform-adapters`.
- افزودن `python -m platform_module`.
- افزودن `build_diagnostics()` و خروجی JSON نسخه‌دار برای platform، hardware و PowerShell compatibility.
- ثبت `schema_version = 0`؛ پایگاه داده فعلی migration-history foundation دارد و هنوز domain table ندارد.
- صریح‌کردن اختیاری‌بودن `psutil`؛ نصب core و import بدون آن ممکن است. resource guard در نبود telemetry لازم fail-closed باقی می‌ماند.
- افزودن test extra مستقل و تثبیت import تست database روی public package به‌جای `app.modules...`.
- افزودن AST boundary test برای ممنوعیت import از Host و sibling modules.
- افزودن dedicated clean-copy CI برای Linux و Windows.
- smoke test نصب `--no-deps`، import بدون `site-packages)، نبود `app` و نبود `psutil/pytest` در core.
- تست نصب console entrypoint و module entrypoint.

## شواهد تست

- Dedicated workflow: [Platform Adapters Standalone run #48116488488](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488488)
- Linux: **62 passed**؛ core clean-install smoke test موفق؛ CLI entrypoint موفق.
- Windows: **62 passed**؛ core clean-install smoke test موفق؛ CLI entrypoint موفق.
- Independent Module Tests: job `platform_adapters (isolated)` موفق با **62 passed** در [run #48116488247](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488247).
- Dependency Audit: موفق در PR workflow [run #48116488412](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488412).
- در همان Independent Module Tests، job جداگانه Legacy schema registry Host orchestration شکست خورده است؛ شکست‌های Learning migration fingerprint و مالکیت جدول Self Improvement مربوط به Host/Schema Registry هستند، نه job مستقل Platform Adapters.
- نتیجه full-project suite هنگام ثبت این گزارش هنوز pending است.

## موارد باقی‌مانده

- [ ] بازبینی تمام consumerهای فعلی `app.hardware` و compatibility aliasها.
- [ ] تأیید عدم ایجاد dependency معکوس از LLM Runtime یا سایر ماژول‌ها.
- [ ] بررسی behavior واقعی PowerShell در Windows با runner واقعی (تست‌های فعلی discovery و probing را با fixture و runner مستقل پوشش می‌دهند).
- [ ] بررسی سیاست آینده schema migration؛ فعلاً schema version برابر 0 و بدون domain tables است.
- [ ] full-project integration suite و رفع شکست‌های مرتبط در مالک اصلی آن‌ها.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

موفقیت تست‌های مستقل Linux/Windows ثابت می‌کند package به‌تنهایی نصب و اجرا می‌شود و به Host import وابسته نیست. این شواهد به‌تنهایی پذیرش نهایی consumerهای پروژه یا integration کل برنامه را اثبات نمی‌کند.

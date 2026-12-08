# گزارش مهاجرت و تصمیم‌های تفکیک ماژول‌ها

## هدف
ثبت پیوسته تغییرات معماری و اجرایی از مرحله ممیزی PRها تا پایان استقلال ماژول‌ها. این فایل باید هم‌زمان با هر تغییر به‌روزرسانی شود.

## قواعد ثبت

هر رویداد باید شامل تاریخ، PR/ماژول، شرح اقدام، دلیل، فایل‌ها و commitها، تست اجراشده، نتیجه، وضعیت مشکل و گام بعدی باشد. پیشنهادها و اقدامات انجام‌شده از یکدیگر تفکیک شوند.

## Baseline اولیه بر اساس بررسی‌های قبلی

> این موارد خلاصه بررسی‌های قبلی گفتگو هستند و باید با وضعیت فعلی شاخه و commitها تطبیق داده شوند؛ آن‌ها را بدون بازبینی به‌عنوان وضعیت جاری مخزن در نظر نگیرید.

- در بررسی قبلی گزارش شد هر ۱۷ ماژول دارای `module.toml`، `pyproject.toml` و پوشه تست هستند؛ این موضوع به‌تنهایی استقلال را اثبات نمی‌کند.
- در همان بررسی، `standalone=false` برای همه ۱۷ ماژول گزارش شد.
- بسته توزیع ماژول `autonomous-engineering` برابر `portable-autonomous-engineering-primitives` و نام import آن `engineering_module` گزارش شده بود.
- نصب editable این ماژول در محیط محلی انجام شده بود.
- تست‌های انتخابی و سپس مجموعه تست‌های `autonomous-engineering` در اجرای گزارش‌شده پاس شده بودند؛ چند تست skip شده نیز وجود داشت.
- هشدارهای setuptools درباره package data مسیرهای `engineering_module.assets.ui` و `engineering_module.scripts.windows.bin` گزارش شده بود؛ باید بررسی و اصلاح یا مستند شوند.
- مستندات آن ماژول باقی‌ماندن orchestration سطح بالا، اتصال GitHub/Codex، بخشی از عملیات Ollama و Host lifecycle wiring را به‌عنوان کارهای انتقال‌نیافته به module-owned ports معرفی می‌کردند.

## گزارش اقدامات

| تاریخ | PR/ماژول | اقدام انجام‌شده | فایل/commit/شاهد | تست و نتیجه | موارد باز و گام بعدی |
|---|---|---|---|---|---|
| 2026-12-08 | `autonomous-engineering` | نصب editable و اجرای تست‌های انتخابی و کل تست‌ها طبق گزارش محلی | SHA و لینک CI باید ثبت شود | تست‌ها پاس؛ تعدادی skip گزارش شده | رفع هشدار package-data، تکمیل ports و تکرار clean install |

## تصمیم‌های معماری باز

- [ ] تعیین public API و سیاست versioning هر ماژول
- [ ] تعیین مالک قراردادهای مشترک
- [ ] تعیین policy برای runtime dependencies و extras
- [ ] تعیین الگوی پیکربندی و مدیریت secrets
- [ ] تعیین الگوی logging، telemetry و error handling
- [ ] تعیین lifecycle، startup و shutdown مستقل
- [ ] تعیین قرارداد persistence، migrations و ownership داده
- [ ] تعیین policy امنیتی sandbox و دسترسی به منابع
- [ ] تعیین سازگاری سیستم‌عامل و نسخه‌های Python پشتیبانی‌شده

## الگوی ثبت رویداد جدید

### YYYY-MM-DD — نام ماژول یا PR

- وضعیت: `PROPOSED` / `IN_PROGRESS` / `BLOCKED` / `DONE`
- هدف و شرح تغییر:
- دلیل فنی/معماری:
- فایل‌های تغییرکرده:
- branch و commit:
- PR مرتبط:
- تست‌ها و نتیجه:
- شواهد (CI، log یا لینک):
- مشکلات باز:
- گام بعدی:
- معیار خروج از این مرحله:


### 2026-12-08 — Quality / PR #913

- وضعیت: `IN_PROGRESS / QUALITY_TESTS_PASS / GLOBAL_GATE_BLOCKED`
- شاخه: `module/quality-independence`؛ مقصد PR: `refactor/independent-module-layout` (PR #905)
- تغییرات: HTTP/JSON adapters و قراردادهای `quality.answer.v1`، `quality.audit.v1` و `quality.models.v1`؛ CLI مستقل `quality-evaluate`؛ ثبت package entry point و adapters؛ تست‌های boundary، HTTP و isolated install.
- مستندات: [گزارش تکمیل Quality](QUALITY_MODULE_COMPLETION.md) و PR [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913).
- تست: Dependency Audit موفق؛ Independent Module Tests و تست‌های کامل Linux/Windows در زمان ثبت هنوز در حال اجرا بودند. نتیجه پاس اعلام نمی‌شود تا اجرای نهایی ثبت شود.
- موارد باز: CI نهایی، Windows package-data، مسیر legacy runner و سپس تصمیم standalone.

- Full-project acceptance اجرا نشد؛ standalone gate همچنان بسته است. مسیر legacy runner هنوز blocker است.

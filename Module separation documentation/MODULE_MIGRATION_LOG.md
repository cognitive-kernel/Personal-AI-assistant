# گزارش مهاجرت ماژول‌ها

## 2026-12-08 — Quality

- وضعیت: `IN_PROGRESS / UBUNTU_MODULE_TESTS_PASS / WINDOWS_VALIDATION_PENDING`
- شاخه: `module/quality-independence`
- PR: [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913)
- مبنا: `refactor/independent-module-layout` در SHA `c742432f2dc1d281ac0b9c928832330f3d77394f`
- هدف: تکمیل بسته‌بندی و ارتباط بیرونی مستقل ماژول Quality، بدون تغییر ماژول‌های دامنه‌ای دیگر.
- تغییرات: افزودن HTTP/JSON adapters و قراردادهای `quality.answer.v1`، `quality.audit.v1` و `quality.models.v1`؛ افزودن CLI مستقل `quality-evaluate`؛ ثبت CLI و adapters در بسته؛ تقویت تست‌های مرز معماری، HTTP contract و نصب ایزوله؛ مستندسازی.
- تست مستقل: **۵۳ passed** روی SHA `269e8bbb700efca415651c8788a96ba9375d78ef`.
- Dependency Audit: موفق روی همان SHA.
- CI کلی: job مستقل Quality موفق است. شکست workflow کلی به jobهای جداگانه Host/schema و تست‌های سراسری مربوط است؛ این نتایج نباید به‌عنوان شکست تست خود بسته Quality گزارش شوند.
- مرز legacy: `scripts/run_answer_quality_eval.py` یک Host-owned compatibility/orchestration adapter است؛ خارج از توزیع Quality قرار دارد و از داخل بسته import نمی‌شود. این مورد blocker استقلال بسته نیست.
- تغییر تکمیلی CI: workflow مستقل Windows در commit `0e7e16410865001819fe0a047a74620350324de1` اضافه شد تا کپی فقط-Quality را خارج از checkout نصب و تست کند.
- موارد باز: اجرای موفق workflow مستقل Windows روی آخرین SHA و بررسی نهایی package-data در Windows.
- گام بعدی: دریافت نتیجه Windows؛ در صورت موفقیت، بازبینی نهایی PR #913 و ثبت شواهد پذیرش. در صورت شکست، فقط همان خطای مربوط به Quality اصلاح و مجدداً تست شود.

## قاعده توقف

تا زمانی که Windows clean install و تست مستقل Quality موفق نشده‌اند، این ماژول در وضعیت پذیرش نهایی قرار نمی‌گیرد و ماژول بعدی شروع نمی‌شود.

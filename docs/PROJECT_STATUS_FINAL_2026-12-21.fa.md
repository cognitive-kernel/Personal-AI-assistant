# وضعیت اجرایی پروژه Personal-AI-assistant — ۲۰۲۶-۱۲-۲۱

مبنای این snapshot: شاخه `main`، commit `505698a27e541babecc965cd2e7a32a1dd7e9a1c`.

## نتیجه هدف اصلی

**استقلال عملیاتی ۱۷ از ۱۷ ماژول تکمیل و در main ادغام شده است.** هر ۱۷ فایل `app/modules/<module>/module.toml` در main مقدار `standalone = true` دارند. این مقدار برای هر ۱۷ ماژول مستقیماً از فایل‌های جاری بررسی شده است:

`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

هدف استقلال و ادغام ماژول‌ها دیگر backlog نیست؛ تمرکز بعدی روی پذیرش سراسری محصول و شواهد عملیاتی است.

## انجام‌شده

- [x] استقلال و ادغام ۱۷/۱۷ ماژول در `main`.
- [x] تست‌های مستقل ماژول‌ها و Host compositionهای مرتبط.
- [x] Full Project Acceptance Suite روی Linux در commit `705d853f73dde6f3dd5d84441dc6bb88b9d8f88e`: **۲۵۶۷ passed، ۱۷ skipped، ۸۳ deselected، ۸ warnings**؛ زمان اجرا ۴۰۲٫۹۶ ثانیه.
- [x] Learning artifact verification، اعتبارسنجی لینک‌های ۱۷۹ فایل Markdown، import-cycle boundary و benchmarkهای ساختاری پذیرش.
- [x] CodeQL و Dependency Audit در اعتبارسنجی PR #1111 موفق شدند.
- [x] اصلاح سیاست CI از طریق PR #1111 و ادغام در main با commit `505698a27e541babecc965cd2e7a32a1dd7e9a1c`.
- [x] PR #1089 بسته شد؛ قابلیت انتقال legacy audit در پیاده‌سازی فعلی main از قبل وجود داشت و نسخه تکراری پیشنهادی PR ادغام نشد.
- [x] در زمان این snapshot هیچ PR بازی در مخزن مشاهده نشد.

## وضعیت درحال‌انجام

- [ ] CI پس از ادغام PR #1111 روی commit جاری main هنوز در حال اجراست؛ runهای مرتبط:
  - Independent Module Tests: `50794614676`
  - Task Runtime Standalone: `50794614675`
  - CodeQL: `50794614708`
  - Dependency Audit: `50794614710`
- [ ] بررسی ریشه‌ای workflow مربوط به Autonomous Engineering؛ runهای push روی main با `failure` و **صفر job** ثبت شده‌اند. metadata موجود علت دقیق را مشخص نمی‌کند؛ تا اثبات علت، این مورد حل‌شده محسوب نمی‌شود.
- [ ] اجرای Full Test Suite کامل Windows در نقطه کنترل نهایی. در PR #1111 این job عمداً skipped بود؛ تست‌های هدفمند Windows جایگزین Full Suite نیستند.

## باقی‌مانده‌های سطح محصول و انتشار

### امنیت — Issue #52
نیازمند بازبینی مستقل امنیتی با ثبت reviewer، commit بررسی‌شده، یافته‌ها، شدت، اصلاحات و retest است. محدوده شامل loopback Ollama، IPv4/IPv6، DNS rebinding، redirect/proxy، Origin/Host، SSRF، TLS، حدود پاسخ/timeout، sandbox و redaction اسرار است. CodeQL و تست خودکار جای reviewer مستقل را نمی‌گیرند.

### پذیرش محصول، UI و عملیات — Issue #290
- [ ] اجرای Browser E2E کامل برای مسیرهای اصلی، حالت‌های خطا، responsive و RTL/LTR.
- [ ] بازبینی دستی accessibility: صفحه‌خوان، کنتراست، focus و پیمایش کامل با صفحه‌کلید.
- [ ] اجرای benchmark زنده فارسی/انگلیسی با model digest و تنظیمات ثابت و داوری انسانی.
- [ ] آزمون روی Windows target host: baseline، بار/soak، crash/restart و بازیابی چندفرایندی.
- [ ] تمرین backup، staging restore و rollback روی محیط هدف.
- [ ] تطبیق نهایی feature-to-test و ثبت شواهد release gate.

### کنترل‌های مخزن
- [ ] فعال‌سازی branch protection و Required Status Checks برای `main`. در بررسی فعلی GitHub، `main.protected=false` گزارش شد؛ دسترسی مدیریتی لازم برای تغییر آن باید از تنظیمات مخزن اعمال شود.
- [ ] رفع وضعیت failure/zero-job در Autonomous Engineering و اثبات اجرای workflow با jobهای واقعی.

## سیاست CI و تست

- تغییر یک ماژول: تست همان ماژول و وابستگی‌های مستقیم.
- تغییر مشترک یا قرارداد: تست مصرف‌کنندگان متأثر و قراردادهای ارتباطی.
- تغییر دیتابیس: migration، schema compatibility/fingerprint، integrity، rollback و integration مرتبط.
- تغییر امنیتی: regressionهای مرز امنیتی، CodeQL و Dependency Audit مرتبط.
- نقطه کنترل نهایی/انتشار: Full Test Suite و Full Project Acceptance.
- تست‌های مستقل در صورت استقلال fixture و منابع موازی اجرا می‌شوند.
- `skipped` به معنی `passed` نیست و تست لازم از scope حذف نمی‌شود.

## دیتابیس

در این دور هیچ تغییری در دیتابیس انجام نشده است.

## معیار تکمیل پروژه

هدف ۱۷/۱۷ ماژول بسته شده است؛ اما پروژه در سطح محصول/انتشار هنوز کامل اعلام نمی‌شود تا گیت‌های امنیت مستقل، Windows target-host، live-model/human evaluation، accessibility و backup/restore/rollback با شواهد واقعی بسته شوند.

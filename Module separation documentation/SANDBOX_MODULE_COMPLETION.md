# گزارش تفکیک و استقلال ماژول Sandbox

## وضعیت فعلی

- Module: `app/modules/sandbox`
- Branch: `module/sandbox-independence`
- PR: [#918](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-sandbox-runner`
- Import package: `sandbox_runner`
- Standalone server: `sandbox-server` و `python -m sandbox_runner`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `server`, `test`
- API contract: `/api/sandbox`, version 1
- Private database: SQLite schema version 1؛ tables: `sandbox_execution_consent` و `sandbox_execution_consent_events`
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_PASS / REAL_DOCKER_PASS`
- `standalone=true` پس از پذیرش PR #1080

## مرز مسئولیت

Sandbox مالک:
- اجرای Docker با image digest ثابت، network disabled، read-only mounts، محدودیت CPU/memory/PIDs، timeout و خروجی محدود.
- consent صریح کاربر و audit eventهای grant/revoke.
- task handlerهای Sandbox و کنترل lease/checkpoint از طریق Task Runtime HTTP contract v1.
- orphan cleanup از طریق Task Runtime terminal-IDs HTTP contract.
- FastAPI route factory و standalone loopback service.
- SQLite اختصاصی برای consent و audit history.

Task Runtime مالک task queue، task state، lease و checkpoint است و Sandbox فقط از HTTP contract استفاده می‌کند. Learning grading از طریق HTTP API انجام می‌شود. هیچ importی از Host، Task Runtime یا Learning در runtime package وجود ندارد.

## تغییرات انجام‌شده

- حذف FastAPI، Pydantic و OpenTelemetry از mandatory runtime dependencies؛ حذف OpenTelemetry چون در package مصرف نمی‌شد.
- تعریف extras اختیاری `http` و `server` و test extra.
- اصلاح test-only imports از `app.modules.sandbox` به public package `sandbox_runner`.
- افزودن AST boundary test برای ممنوعیت Host و sibling imports.
- افزودن standalone FastAPI app factory و server entrypoint.
- محدودکردن bind address سرور به loopback؛ ردکردن هر آدرس غیر-loopback و پورت نامعتبر.
- تفکیک packaging tests برای core بدون dependencies، HTTP extra و server extra.
- افزودن clean-copy CI اختصاصی Linux و Windows.
- core smoke test نصب `--no-deps)، اجرای `python -I -S`، نبود Host import و نبود FastAPI/Pydantic/Uvicorn/httpx.
- حفظ no-host-fallback؛ Docker unavailable به معنی execution unavailable است، نه اجرای کد روی Host.

## Database و legacy compatibility

- Sandbox مالک SQLite خود از طریق `SANDBOX_DB_PATH` است.
- schema version 1 شامل دو جدول consent و audit event است.
- `api/legacy_schema.py` فقط migration fragment نسخه‌دار برای انتقال consent از Settings database قدیمی است؛ runtime Sandbox آن را اجرا نمی‌کند و به Settings DB متصل نمی‌شود.
- Task records، leases و checkpoints متعلق به Task Runtime هستند و در Sandbox DB ذخیره نمی‌شوند.

## شواهد تست

- Dedicated workflow: [Sandbox Standalone run #48120908075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120908075)
- Linux: **65 passed**؛ core clean-install smoke test موفق.
- Windows: **65 passed**؛ core clean-install smoke test موفق.
- هر دو job فقط پوشه Sandbox را خارج از checkout کپی، نصب و تست کردند.
- Independent Module Tests: job `sandbox (isolated)` موفق با **65 passed** در [run #48120907969](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120907969).
- Real Docker integration CI: موفق در [run #48120907989](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120907989)، با image رسمی Python که با digest ثابت pin شده است.
- Dependency Audit موفق در [run #48120908003](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120908003).
- گزارش تاریخی شکست Host legacy schema registry دیگر blocker جاری مستندشده نیست؛ تست فعلی ۴۰ fingerprint متمایز را بررسی می‌کند و cutover نسخه ۵۹ تعریف شده است. پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود؛ این موضوع از نتیجه job مستقل Sandbox جداست.
- Full Test Suite طبق سیاست استقلال ۱۷ ماژول deferred است؛ وضعیت skipped به معنی passed نیست.

## موارد باقی‌مانده

- [x] بازبینی consumerهای Host و compatibility facadeها از طریق route/task/consumer tests.
- [x] Task Runtime HTTP contract برای managed-task creation، lease/checkpoint و terminal cleanup در module tests و Host integration بررسی شد.
- [x] انتقال consent از Settings قدیمی و سازگاری migration از طریق schema tests بررسی شد.
- [x] Security policy، loopback و bearer behavior در module/Host route tests بررسی شد.
- [ ] full-project integration فقط پس از استقلال و ادغام هر ۱۷ ماژول در main.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows و real-Docker integration نشان می‌دهند Sandbox package مستقل نصب می‌شود و اجرای کانتینری واقعی با محدودیت‌های تعریف‌شده کار می‌کند. این شواهد به‌تنهایی پذیرش نهایی تمام Host consumerها یا integration کل برنامه را اثبات نمی‌کند.


## پذیرش نهایی — ۲۰۲۶-۱۲-۲۱ / PR #1080

- Host route/task/consumer tests برای Sandbox، Learning practical و Experience موفق شدند.
- Dedicated clean-install و تست‌های مالکیتی Linux/Windows و core smoke بدون Host/optional dependencies موفق شدند.
- Real Docker integration با image رسمی Python و digest ثابت در workflow اختصاصی اجرا می‌شود؛ نتیجه آن قبل از merge بررسی خواهد شد.
- پس از موفقیت گیت‌های Host و isolated، manifest به standalone = true تغییر کرد.
- Full Test Suite همچنان تا استقلال و ادغام همه ۱۷ ماژول deferred است.

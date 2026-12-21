# گزارش تفکیک و استقلال ماژول Cloud Quota

## وضعیت فعلی

- Module: `app/modules/cloud_quota`
- Branch: `module/cloud-quota-independence`
- PR: [#920](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-cloud-quota-module`
- Import package: `cloud_quota`
- Server command: `portable-cloud-quota`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `server`, `test`
- API contract: `/api/cloud-resources`, version 1
- Private database: SQLite schema version 2
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`
- `standalone=false` تا تکمیل بازبینی consumerها و integration gates

## مرز مسئولیت

Cloud Quota مالک:
- pure parsers برای Kaggle quota CSV و OCI service-limit JSON.
- opt-in، read-only CLI adapters برای Kaggle و OCI.
- consent state، audit events و quota/service-limit snapshots.
- private SQLite database و checksummed migrations.
- versioned HTTP API و standalone loopback service.

این ماژول هیچ resource provisioning یا mutation انجام نمی‌دهد. Kaggle و OCI executableها optional هستند و هر query نیازمند هر دو شرط `enabled=True` و `user_consent=True` در همان فراخوانی است. CLIها با argument list ثابت، `shell=False`، allow-listed environment و timeout محدود اجرا می‌شوند. stderr و credentialها به error message منتقل نمی‌شوند.

## تغییرات انجام‌شده

- حذف FastAPI/Pydantic از mandatory runtime dependencies.
- تعریف `http`، `server` و `test` extras اختیاری.
- انتقال HTTP TestClient dependency به extra/requirements test-only.
- تکمیل setuptools package mapping برای API، domain، adapters و infrastructure.
- اصلاح test-only imports از `app.modules.cloud_quota` به public package `cloud_quota`.
- اصلاح database test import به public package.
- افزودن AST boundary test برای ممنوعیت Host و sibling imports.
- تفکیک packaging tests برای core بدون optional dependencies، HTTP extra و server extra.
- core smoke test با Python `-I -S`، private database initialization و نبود Host/HTTP optional imports.
- حفظ standalone server روی loopback و عدم فعال‌سازی provider CLIها به‌صورت پیش‌فرض.

## Database و امنیت

- دیتابیس اختصاصی از طریق `CLOUD_QUOTA_DB_PATH` و schema version 2.
- ذخیره Kaggle/OCI consent، audit events و snapshots در همین دیتابیس.
- CLI credentials فقط از allow-listed environment به child process منتقل می‌شوند.
- Kaggle و OCI فقط read-only queryهای ثابت اجرا می‌کنند.
- API فقط loopback client را می‌پذیرد؛ bearer token در صورت تنظیم الزامی است.
- OCI API همواره `execution_authorized: false` برمی‌گرداند.

## شواهد تست

- Dedicated workflow: [Cloud Quota Standalone run #48124157002](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124157002)
- Linux: **63 passed**؛ core clean-install smoke test موفق.
- Windows: **63 passed**؛ core clean-install smoke test موفق.
- در هر دو سیستم‌عامل فقط پوشه Cloud Quota خارج از checkout کپی، نصب و تست شد.
- Independent Module Tests: job `cloud_quota (isolated)` موفق در [run #48124165253](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124165253).
- Dependency Audit موفق در [run #48124165025](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124165025).
- گزارش تاریخی شکست Host legacy schema registry دیگر blocker جاری مستندشده نیست؛ تست فعلی ۴۰ fingerprint متمایز را بررسی می‌کند و cutover نسخه ۵۹ تعریف شده است. پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود؛ این موضوع از نتیجه job مستقل Cloud Quota جداست.
- Full Test Suite طبق سیاست استقلال ۱۷ ماژول عمداً deferred است؛ وضعیت skipped به معنی passed نیست.

## موارد باقی‌مانده

- [ ] بازبینی Host consumers و compatibility facadeهای قدیمی Cloud Resources.
- [ ] بررسی migration از consent/snapshotهای legacy و ترتیب اجرای upgrade.
- [ ] تست عملی active/unavailable/timeout/malformed behavior با executableهای واقعی، بدون استفاده از credentialهای کاربر.
- [ ] بازبینی loopback API security و token configuration در deployment.
- [ ] full-project integration فقط پس از استقلال و ادغام هر ۱۷ ماژول در main.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows ثابت می‌کنند package بدون Host قابل نصب، import و تست است و provider CLIها تا زمان consent صریح غیرفعال می‌مانند. این شواهد به‌تنهایی سازگاری تمام Host consumerها یا integration کل برنامه را اثبات نمی‌کند.

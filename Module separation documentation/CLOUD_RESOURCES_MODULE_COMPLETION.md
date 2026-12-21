# گزارش تفکیک و استقلال ماژول Cloud Resources

## وضعیت فعلی

- Module: `app/modules/cloud_resources`
- Branch: `module/cloud-resources-independence`
- PR: [#919](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-cloud-resource-primitives`
- Import package: `cloud_resources`
- CLI/server command: `cloud-resources-api`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `test`
- API contract: `/api/cloud-resources`, version 1
- Private database: SQLite schema version 10
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`
- `standalone=false` تا تکمیل بازبینی consumerها و integration gates

## مرز مسئولیت

Cloud Resources مالک:
- استخراج claimها و evidence از منابع عمومی و normalized HTTPS URLs.
- classification و policy evaluation برای free-tier/provider eligibility.
- candidate discovery، review، claims و selection planning.
- private SQLite database، checksummed migrations و repository.
- discovery lifecycle و task handler.
- HTTP API و CLI standalone.

این ماژول هیچ resource provisioning یا execution authorization انجام نمی‌دهد. Task Runtime، Research و Cloud Quota فقط از طریق HTTP contract version 1 مصرف می‌شوند. Cloud Resources به DB یا Python implementation آن‌ها دسترسی ندارد و import مستقیم از Host یا sibling modules ندارد.

## تغییرات انجام‌شده

- تکمیل package mapping برای domain، application، infrastructure و adapters.
- نگه‌داشتن core runtime بدون third-party dependency.
- انتقال FastAPI، Pydantic، Uvicorn و HTTP TestClient به optional extras.
- اصلاح test-only import از Host package به public package.
- افزودن AST boundary test برای ممنوعیت Host و sibling imports.
- تقویت clean-install test با Python `-I -S`، نبود Host/peer imports، نبود optional HTTP packages، schema version 10 و عملیات repository.
- اصلاح API entrypoint در manifest به `cloud_resources.api.app.create_app`.
- تثبیت direct dependency metadata و console script `cloud-resources-api`.
- اصلاح default URLs در README مطابق manifest.

## Database و optional services

- دیتابیس اختصاصی از طریق `CLOUD_RESOURCES_DB_PATH` و schema version 10.
- Task Runtime پیش‌فرض: `http://127.0.0.1:8081`.
- Research پیش‌فرض: `http://127.0.0.1:8000`.
- Cloud Quota پیش‌فرض: `http://127.0.0.1:8012`.
- هر peer با environment flag مستقل قابل غیرفعال‌سازی است.
- clientها timeout و response size محدود و contract version را validate می‌کنند.
- peer disabled/unreachable به typed unavailable error تبدیل می‌شود؛ هیچ partial task state یا foreign quota mutation انجام نمی‌شود.

## شواهد تست

- Dedicated workflow: [Cloud Resources Standalone run #48122298073](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48122298073)
- Linux: **64 passed**؛ core clean-install smoke test موفق.
- Windows: **64 passed**؛ core clean-install smoke test موفق.
- در هر دو سیستم‌عامل، فقط پوشه Cloud Resources خارج از checkout کپی، نصب و تست شد.
- Independent Module Tests: job `cloud_resources (isolated)` موفق با **64 passed** در [run #48122298091](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48122298091).
- Dependency Audit موفق در [run #48122297954](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48122297954).
- گزارش تاریخی شکست Host legacy schema registry دیگر blocker جاری مستندشده نیست؛ تست فعلی ۴۰ fingerprint متمایز را بررسی می‌کند و cutover نسخه ۵۹ تعریف شده است. پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود؛ این موضوع از نتیجه job مستقل Cloud Resources جداست.
- Full Test Suite طبق سیاست استقلال ۱۷ ماژول deferred است؛ وضعیت skipped به معنی passed نیست.

## موارد باقی‌مانده

- [ ] بازبینی Host consumerها و compatibility adapters.
- [ ] بررسی Task Runtime managed-task، lease/checkpoint و stale lease behavior در integration واقعی.
- [ ] بررسی Research discover/fetch source contract و provenance handling.
- [ ] بررسی Cloud Quota read/consent contract و اطمینان از عدم mutation foreign state.
- [ ] بررسی migration/legacy history adoption در upgrade واقعی.
- [ ] full-project integration فقط پس از استقلال و ادغام هر ۱۷ ماژول در main.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows ثابت می‌کنند package بدون Host و peer modules نصب و اجرا می‌شود و قراردادهای HTTP اختیاری را با test server پوشش می‌دهد. این شواهد به‌تنهایی پذیرش نهایی consumerهای Host یا integration کل برنامه را اثبات نمی‌کند.

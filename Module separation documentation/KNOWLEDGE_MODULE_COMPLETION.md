# گزارش تفکیک و استقلال ماژول Knowledge

## وضعیت فعلی

- Module: `app/modules/knowledge`
- Branch: `module/knowledge-independence`
- PR: [#921](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-knowledge-primitives`
- Import package: `knowledge`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `http`, `test`
- HTTP contracts: source index v1 و factual review/verification v1
- Private database: SQLite schema version 3
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`
- `standalone=false` تا تکمیل بازبینی consumerها و integration gates

## مرز مسئولیت

Knowledge مالک:
- factual claim policy، evidence/test records و lifecycle transitions.
- immutable claim revisions و review/lifecycle audit history.
- source freshness history و source-attributed HTML indexing.
- FTS5 index و DNS-pinned HTTPS source transport.
- deterministic semantic-review contracts و retrieval metrics.
- private SQLite schema و checksummed migration history.
- benchmark fixtures و acceptance/evaluation scripts.

مدل inference، settings، Sandbox execution، consent و Task Runtime lease fencing از طریق callable/portهای تزریق‌شده دریافت می‌شوند. Learning reviewer integration فقط از طریق HTTP contract نسخه‌دار و اختیاری است. هیچ import مستقیمی از Host، Learning، Research، Storage یا سایر sibling modules در runtime package وجود ندارد.

## تغییرات انجام‌شده

- حذف FastAPI، Pydantic و OpenTelemetry از mandatory runtime dependencies؛ core بدون third-party runtime dependency.
- انتقال FastAPI/Pydantic و HTTP TestClient به optional `http`/`test` extras.
- تکمیل setuptools package mapping برای `knowledge.api` و تمام لایه‌های داخلی.
- اصلاح test-only Host imports در public API، legacy schema و source-index transfer tests.
- افزودن AST boundary test برای ممنوعیت Host و sibling imports.
- تفکیک packaging tests به core clean install و optional HTTP install.
- core smoke test با Python `-I -S`، private DB schema v3، نبود Host و نبود FastAPI/Pydantic/httpx/OpenTelemetry.
- حفظ benchmark fixtures به‌عنوان package data و بررسی acceptance benchmark در نصب مستقل.

## Database و API

- دیتابیس اختصاصی از طریق `KNOWLEDGE_DB_PATH` و schema version 3.
- API route factories برای source indexing و factual review؛ FastAPI اختیاری است.
- source routes از injected ingest/list/search و authentication ports استفاده می‌کنند.
- factual verification از injected Sandbox، consent، source fetch و Task Runtime fencing ports استفاده می‌کند.
- Learning reviewer از طریق HTTP client نسخه‌دار و opt-in مصرف می‌شود؛ بدون import یا دسترسی به Learning DB.

## شواهد تست

- Dedicated workflow: [Knowledge Standalone run #48125787143](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787143)
- Linux: **95 passed**؛ core clean-install smoke test موفق.
- Windows: **95 passed**؛ core clean-install smoke test موفق.
- Acceptance benchmark: **10/10 cases passed** در نصب مستقل.
- Independent Module Tests: job `knowledge (isolated)` موفق در [run #48125787218](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787218).
- Dependency Audit موفق در [run #48125787081](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787081).
- گزارش تاریخی شکست Host legacy schema registry دیگر blocker جاری مستندشده نیست؛ تست فعلی ۴۰ fingerprint متمایز را بررسی می‌کند و cutover نسخه ۵۹ تعریف شده است. پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود؛ این موضوع از نتیجه job مستقل Knowledge جداست.
- Full Test Suite طبق سیاست استقلال ۱۷ ماژول عمداً deferred است؛ وضعیت skipped به معنی passed نیست.

## وضعیت نهایی پذیرش standalone — PR #1096

**standalone = true** در module.toml ثبت شده و PR #1096 در main ادغام شده است.

- [x] Learning factual data از دیتابیس قدیمی به دیتابیس خصوصی Knowledge منتقل می‌شود.
- [x] row count همه جدول‌های factual پیش از retirement تطبیق داده می‌شود.
- [x] migration نسخه ۶۰ جدول‌های legacy را فقط پس از import موفق حذف می‌کند.
- [x] backup تأییدشده پیش از migration نگه داشته می‌شود.
- [x] تست rollback ثابت می‌کند شکست import جداول منبع را حفظ می‌کند و اجرای مجدد می‌تواند انتقال را کامل کند.
- [x] Task Runtime lease fencing در مرز Knowledge انجام می‌شود؛ تراکنش خصوصی Knowledge تا بررسی نهایی lease باز می‌ماند و در صورت lease loss rollback می‌شود.
- [x] Linux/Windows clean-install و تست‌های مستقل Knowledge موفق شدند.
- [x] Host schema registry و تست‌های انتقال/rollback روی Linux و Windows موفق شدند.
- [x] Module Isolation Audit، تست‌های مستقل هر ۱۷ ماژول، Dependency Audit، CodeQL و dashboard smoke موفق شدند.
- [x] PR #1096 در main ادغام شد؛ merge SHA: 806455313c315a802eec1a32788edd71664a921f.

### گیت‌های سطح پروژه که همچنان باز هستند
- Issue #52: بازبینی امنیتی مستقل کل پروژه.
- Issue #290: UI، دسترس‌پذیری، RTL/LTR، benchmark و human adjudication.
- Full Test Suite و Full Project Acceptance تا استقلال همه ۱۷ ماژول اجرا نمی‌شوند.

## محدودیت ادعا

تست‌های مستقل Linux/Windows و benchmark موفق ثابت می‌کنند Knowledge package بدون Host قابل نصب، import، تست و ارزیابی است. این شواهد به‌تنهایی تکمیل migration از shared Learning database یا پذیرش نهایی Host integration را اثبات نمی‌کند.

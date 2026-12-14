# ممیزی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۰۷

## مبنای ممیزی exact-head

- شاخه: `refactor/independent-module-layout`
- SHA دقیق: `288a30304b0b22704b88224dfe83ec0b319d724e`
- ابزار: `python scripts/module_migration/audit.py --output artifacts/module-isolation-audit.json`
- اجرای CI: [Module Isolation Audit — run 47744457619](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457619)
- artifact ممیزی: [module-isolation-audit — artifact 16027253178](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457619/artifacts/16027253178)
- اجرای تست‌های اصلی: [run 47744457575](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457575) — موفق
- تست بسته‌های مستقل: [run 47744457576](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457576) — موفق
- CodeQL: [run 47744457588](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457588) — موفق
- Node Runtime: [run 47744457645](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457645) — موفق
- Sandbox Integration: [run 47744457627](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47744457627) — موفق
- گیت نهایی ممیزی معماری ناموفق است؛ تست قواعد audit موفق بود اما تولید گزارش با exit code 1 خاتمه یافت، زیرا چهار دسته blocker در گزارش باقی مانده‌اند.

## مالکیت و موجودی فایل‌ها

درخت Git در این SHA بدون truncation خوانده شد. inventory شامل ۱٬۵۷۶ فایل tracked است و گزارش مالکیت برای همهٔ آن‌ها تولید شده است.

| دسته | تعداد |
|---|---:|
| کد و سایر فایل‌ها | ۷۳۶ |
| تنظیمات | ۶۸ |
| مستندات | ۱۴۳ |
| تست‌ها | ۴۶۰ |
| Assets | ۲۵ |
| Scripts | ۱۳۸ |
| داده و fixture | ۶ |
| **جمع** | **۱٬۵۷۶** |

- فایل‌های Python تحلیل‌شده در `app/`، `tests/` و `scripts/`: ۱٬۲۷۲
- فایل‌های tracked غیر Python: ۳۰۳
- ورودی‌های صریح ownership: ۶۷۹
- فایل بی‌مالک: ۰
- فایل ماژول‌مالک خارج از پوشهٔ ماژول: ۰
- خطای ownership manifest: ۰
- خطای parse: ۰
- هر ۱۷ ماژول دارای `module.toml`، `requirements.txt`، `pyproject.toml`، `README.md` و تست پذیرش بسته‌بندی است.

ماژول‌های موجود: `ai_learning`، `autonomous_engineering`، `chat`، `cloud_quota`، `cloud_resources`، `experience`، `knowledge`، `learning`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `research`، `sandbox`، `self_improvement`، `storage` و `task_runtime`.

تمام ۱۷ manifest در SHA ممیزی‌شده مقدار `standalone = false` دارند؛ هیچ ادعای استقلال فعالی وجود ندارد.

## شمارنده‌های ممیزی ایستا

| شاخص | نتیجه |
|---|---:|
| یال‌های import ایستا/پویا | ۶٬۵۰۸ |
| فایل‌های دارای محل dynamic import | ۹۵ |
| فراخوانی‌های dynamic import | ۱۱۵ |
| targetهای dynamic حل‌نشده به‌صورت ایستا | ۲۹ |
| محل‌های `spec_from_file_location` | ۸، همگی در تست‌ها |
| محل‌های path-sensitive | ۵۴۴ |
| رخداد markerهای path/runtime | ۶٬۱۰۳ |
| فایل‌های UI داخل ماژول‌ها | ۲۵ |
| نقض مرز UI | ۰ |
| یال‌های import ممنوع از ماژول به ماژول/Host | ۰ |
| یال‌های Legacy ماژول به Host | ۰ |
| فایل‌های ماژولی بیرون package مالک | ۰ |
| قراردادهای ساختاری دیتابیس معتبر | ۱۷ از ۱۷ |
| خطاهای ساختاری دیتابیس | ۰ |
| یال‌های Host composition | ۲۶۹ |

صفر بودن نقض import از ماژول‌ها، صفر بودن فایل بی‌مالک یا موفقیت تست‌های بسته‌بندی، استقلال کامل را اثبات نمی‌کند. بررسی reflection، مسیرهای runtime، state، lock، checkpoint، cache، تنظیمات، DB و رفتارهای مقصد غیرفعال هنوز لازم است.

## Blockerهای واقعی در exact-head

### ۱. importهای Host به internals ماژول‌ها — ۷۱ یال

گزارش ۷۱ import از کد Host به مسیرهای داخلی package ماژول‌ها ثبت کرده است. این مورد با قانون استفاده از entrypoint عمومی ماژول سازگار نیست. بیشترین تراکم در adapterهای Learning است:

- `app/host/adapters/learning/capabilities.py`: سه یال
- `app/host/adapters/learning/review_tasks.py`: سه یال
- `app/host/adapters/learning/service.py`: سه یال
- `app/host/adapters/learning/`: چندین adapter دیگر که مستقیماً `application`، `domain` یا `infrastructure` را import می‌کنند.
- سایر موارد در adapterهای Autonomous Engineering، Knowledge، Research، Experience، Sandbox و Task Runtime و تعدادی facade قدیمی ریشهٔ `app/` ثبت شده‌اند.

تمام ۷۱ یال در artifact exact-head با source، line و target ثبت شده‌اند. این‌ها باید به entrypoint عمومی یا ارتباط بیرونی نسخه‌دار تبدیل شوند؛ انتقال صرف import به فایل دیگری کافی نیست.

### ۲. کاندیدهای coupling بین Host و ماژول — ۱۶ مورد

| مسیر | مالک/موضوع |
|---|---|
| `app/ai_learning/db.py` | ai_learning — facade میزبان به DB داخلی |
| `app/ai_learning/service.py` | ai_learning — تنظیم DB و callable درون‌پردازه‌ای Host |
| `app/host/adapters/autonomous_engineering/model_pull.py` | autonomous_engineering — تزریق Ollama از Host |
| `app/host/adapters/autonomous_engineering/router.py` | autonomous_engineering — منطق route و orchestration |
| `app/host/adapters/knowledge/lifecycle.py` | learning — تزریق Host و sibling object |
| `app/host/adapters/learning/candidate_routes.py` | learning — import oracleهای Knowledge |
| `app/host/adapters/learning/capabilities.py` | learning — DB و providerهای درون‌پردازه‌ای |
| `app/host/adapters/learning/chat_candidates.py` | learning — دسترسی به internals و DB قدیمی |
| `app/host/adapters/learning/learning_tasks.py` | learning — DB و task/model objectهای Host |
| `app/host/adapters/learning/review_routes.py` | learning — Sandbox، consent و ledger درون‌پردازه‌ای |
| `app/host/adapters/learning/review_tasks.py` | learning — Sandbox و Experience درون‌پردازه‌ای |
| `app/host/adapters/learning/service.py` | learning — تزریق چند سرویس Host/ماژول |
| `app/host/adapters/research/chat.py` | research — import داخلی به‌جای public entrypoint |
| `app/host/adapters/research/chat_audit_http.py` | research — import داخلی infrastructure |
| `app/host/adapters/research/plan_tasks.py` | research — فراخوانی in-process چت و LLM Runtime |
| `app/host/schema_registry.py` | چند ماژول — مالکیت schema و انتقال داده در Host |

این فهرست کاندید بازبینی/اصلاح است؛ تا انتقال کامل منطق، داده و تست‌ها و اثبات قرارداد جایگزین، نباید صرفاً با allowlist کردن حذف شود.

### ۳. استفاده از Host port در کد runtime ماژول — ۱۳ محل

تمام موارد در Learning هستند:

- `app/modules/learning/application/browser_learning.py`
- `app/modules/learning/application/candidate_channels.py`
- `app/modules/learning/application/capabilities.py`
- `app/modules/learning/application/curriculum_evolution.py`
- `app/modules/learning/application/curriculum_tasks.py`
- `app/modules/learning/application/durable_budget.py`
- `app/modules/learning/application/knowledge_graph.py`
- `app/modules/learning/application/learning_service.py`
- `app/modules/learning/application/practical.py`
- `app/modules/learning/application/recommendations.py`
- `app/modules/learning/application/review_channels.py`
- `app/modules/learning/application/source_sync.py`
- `app/modules/learning/application/spaced_repetition.py`

در manifest ماژول Learning نیز یک وابستگی ممنوع با `transport = "host-port"` ثبت است: `capability_database`. جایگزینی این portها باید با adapterهای مستقل و قرارداد بیرونی نسخه‌دار انجام شود؛ حذف port پیش از مهاجرت داده و تست rollback مجاز نیست.

## گیت‌های باز

- [ ] تعیین معنایی و بازبینی runtime تمام ۱۱۵ dynamic call، به‌ویژه ۲۹ target حل‌نشده.
- [ ] بازبینی هشت file-loader در تست‌ها و تمام ۵۴۴ محل path-sensitive.
- [ ] حذف ۷۱ import Host به internals و ارائه entrypointهای عمومی واقعی.
- [ ] رفع ۱۶ مورد coupling با انتقال منطق و زیرساخت به مالک واقعی.
- [ ] حذف ۱۳ استفاده از Host port در Learning و وابستگی manifest با `host-port`.
- [ ] انتقال DB، schema، migration، backup/restore و rollback با حفظ داده و ID/sequence.
- [ ] اثبات عدم اشتراک state، lock، cache، checkpoint، تنظیمات و فایل‌های DB در اجرای مستقل.
- [ ] نصب، import، اجرا و تست هر ماژول از کپی پوشهٔ خودش در پروژهٔ خالی.
- [ ] تست وابستگی اختیاری در حالت فعال، غیرفعال، timeout و unavailable.
- [ ] فقط پس از سبز شدن تمام گیت‌های همان ماژول، تغییر `standalone` به `true`.

## تصمیم

ممیزی مالکیت در این SHA هیچ فایل بی‌مالک یا فایل ماژول‌مالک خارج از پوشهٔ مالک پیدا نکرد؛ بااین‌حال استقلال runtime و مرز Host هنوز نقض می‌شود. تمام ۱۷ ماژول `standalone = false` باقی می‌مانند. گیت Module Isolation Audit ناموفق است. هیچ تغییری به `main` منتقل نمی‌شود.


## به‌روزرسانی ممیزی روی آخرین SHA — ۲۰۲۶-۱۲-۰۷

> این بخش نتیجهٔ جدیدتر را ثبت می‌کند و اعداد ممیزی قدیمی‌تر در ادامهٔ این سند را برای SHAهای قبلی نگه می‌دارد؛ برای وضعیت فعلی، فقط اعداد این بخش معتبرند.

- شاخه: `refactor/independent-module-layout`
- SHA ممیزی‌شده: `60cd47e8ea2a86ec30a84bf9a143efe655f4981e`
- Workflow ممیزی: [Module Isolation Audit — run 47825228956](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47825228956)
- Artifact گزارش کامل: [module-isolation-audit — artifact 16061747938](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47825228956/artifacts/16061747938)
- نتیجهٔ گیت معماری: **ناموفق**؛ چهار blocker غیرصفر باقی مانده است.
- تست‌های کامل Windows و تست‌های اصلی روی این SHA در زمان ثبت این baseline هنوز در حال اجرا بودند؛ نتیجهٔ نهایی سبز اعلام نمی‌شود.

### موجودی و مالکیت به‌روز

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۵۹۰ |
| فایل‌های Python تحلیل‌شده | ۱٬۲۸۶ |
| یال‌های import ایستا/پویا | ۶٬۵۳۱ |
| فایل‌های دارای dynamic import | ۹۶ |
| فراخوانی‌های dynamic | ۱۱۷ |
| targetهای dynamic حل‌نشده در کل گزارش | ۳۱ |
| targetهای dynamic حل‌نشدهٔ تأییدنشده داخل ماژول‌ها | ۰ |
| file-loaderهای پویا | ۸ |
| محل‌های path-sensitive | ۵۴۴ |
| رخدادهای markerهای مسیر/runtime | ۶٬۱۰۳ |
| فایل‌های UI داخل بسته‌های ماژول | ۲۵ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژول‌مالک خارج از بستهٔ مالک | ۰ |
| خطای manifest مالکیت | ۰ |
| خطای parse | ۰ |
| قراردادهای دیتابیس معتبر | ۱۷ از ۱۷ |

دسته‌بندی فایل‌های tracked: ۷۴۰ کد/سایر، ۶۸ تنظیمات، ۱۴۳ مستندات، ۴۷۰ تست، ۲۵ asset، ۱۳۸ script و ۶ داده/fixture. همهٔ ۱۷ ماژول در گزارش دارای `standalone=false` هستند؛ فهرست ماژول‌های مستقل تأییدشده خالی است.

### نقض‌ها و blockerهای فعلی

| شاخص | تعداد |
|---|---:|
| import از Host به internals ماژول‌ها | ۴۲ |
| کاندیدهای coupling بین Host و ماژول‌ها | ۱۲ |
| فراخوانی Host port از runtime ماژول | ۱۳ |
| وابستگی manifest با `transport = "host-port"` | ۱ |
| نقض import از یک ماژول به Host/ماژول دیگر | ۰ |
| یال import کاندید بین دو ماژول | ۰ |
| یال Legacy ماژول به Host | ۰ |
| نقض مرز UI | ۰ |
| خطای قرارداد دیتابیس | ۰ |
| dynamic import حل‌نشدهٔ تأییدنشده در ماژول‌ها | ۰ |

۴۲ import Host به internals شامل ۴۱ مورد از Learning و یک مورد از Knowledge است. هر ۱۳ استفادهٔ Host port و وابستگی manifest ممنوع نیز در Learning متمرکز است. این صفرهای ایستا به معنی استقلال کامل نیستند؛ ۱۲ مورد coupling میزبان و مسیرهای runtime/state همچنان باید رفع و با تست مستقل اثبات شوند.

### کارهای باز بر اساس گزارش جدید

- [ ] حذف ۴۲ import Host به internals با API عمومی واقعی؛ importهای مربوط به `application`، `domain` و `infrastructure` نباید صرفاً با تغییر مسیر یا allowlist پنهان شوند.
- [ ] حذف ۱۲ مورد coupling در Host adapters و انتقال منطق دامنه، persistence و orchestration به مالک واقعی.
- [ ] جایگزینی ۱۳ Host port در Learning با client/adapter مستقل و پروتکل بیرونی نسخه‌دار.
- [ ] حذف وابستگی `capability_database` با `transport = "host-port"` از manifest Learning، پس از مهاجرت داده و آزمون rollback.
- [ ] بازبینی runtime تمام ۱۱۷ dynamic call و ۸ file-loader؛ صفر target حل‌نشدهٔ تأییدنشده فقط نتیجهٔ classifier فعلی است.
- [ ] تکمیل بررسی ۵۴۴ محل path-sensitive، شامل state، lock، checkpoint، cache، DB و config.
- [ ] تکمیل تست فعال/غیرفعال/timeout/unavailable برای هر وابستگی اختیاری و اجرای بستهٔ کپی‌شده در پروژهٔ خالی.

تا سبز شدن تمام گیت‌های هر ماژول، مقدار `standalone=false` حفظ می‌شود. هیچ تغییر این شاخه وارد `main` نشده است.


## ممیزی جدیدتر پس از انتقال Host adapters به API عمومی — ۲۰۲۶-۱۲-۰۷

> این بخش برای وضعیت فعلی بر تمام شمارنده‌های قدیمی‌تر همین سند اولویت دارد.

- شاخه: `refactor/independent-module-layout`
- SHA دقیق ممیزی: `e647431c2e1caaa94bdd4bb204542284fe4b051d`
- Workflow: [Module Isolation Audit — run 47828820956](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828820956)
- Artifact: [module-isolation-audit — artifact 16063771546](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828820956/artifacts/16063771546)
- نتیجهٔ ممیزی: **ناموفق**؛ سه blocker معماری باقی مانده‌اند.
- آزمون مستقل ۱۷ بسته: [run 47828821067 — success](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828821067)
- تست‌های اصلی Linux: در workflow [run 47828812428](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828812428)، job اصلی موفق؛ Full test suite Windows هنگام ثبت این گزارش هنوز در حال اجرا بود.
- Node Runtime، Sandbox Integration، Dependency Audit و CodeQL روی همین SHA موفق شدند.

### شمارنده‌های دقیق

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۵۹۷ |
| فایل‌های Python تحلیل‌شده | ۱٬۳۱۱ |
| یال‌های import ایستا/پویا | ۶٬۵۵۸ |
| فایل‌های دارای dynamic import | ۹۶ |
| فراخوانی‌های dynamic | ۱۱۷ |
| targetهای dynamic حل‌نشده در کل گزارش | ۳۱ |
| targetهای dynamic حل‌نشدهٔ تأییدنشده داخل ماژول‌ها | ۰ |
| file-loaderهای پویا | ۸ |
| محل‌های path-sensitive | ۵۴۴ |
| رخدادهای markerهای مسیر/runtime | ۶٬۱۰۳ |
| فایل‌های UI داخل ماژول‌ها | ۲۵ |
| فایل‌های بی‌مالک / فایل‌های ماژولی خارج از مالک | ۰ / ۰ |
| خطاهای parse / ownership manifest | ۰ / ۰ |
| قراردادهای ساختاری دیتابیس معتبر | ۱۷ از ۱۷ |

### وضعیت مرزهای import و runtime

| شاخص | نتیجه |
|---|---:|
| import مستقیم Host به internals ماژول‌ها | **۰** |
| import ممنوع بین ماژول‌ها | ۰ |
| یال Legacy ماژول به Host | ۰ |
| نقض مرز UI | ۰ |
| dynamic import حل‌نشدهٔ تأییدنشده داخل ماژول‌ها | ۰ |
| کاندیدهای coupling میزبان | **۱۱** |
| Host portهای باقی‌مانده در Learning | **۱۳** |
| وابستگی manifest با `transport = "host-port"` | **۱** |

صفر شدن importهای Host به internals پس از انتقال adapterها به API عمومی به دست آمده است؛ این نتیجه به‌تنهایی حذف injection، ownership persistence یا استقلال runtime را ثابت نمی‌کند.

### blockerهای باقی‌مانده

۱۱ کاندید coupling فعلی:

- `app/host/adapters/autonomous_engineering/router.py`
- `app/host/adapters/knowledge/lifecycle.py`
- `app/host/adapters/learning/candidate_routes.py`
- `app/host/adapters/learning/capabilities.py`
- `app/host/adapters/learning/chat_candidates.py`
- `app/host/adapters/learning/learning_tasks.py`
- `app/host/adapters/learning/review_routes.py`
- `app/host/adapters/learning/review_tasks.py`
- `app/host/adapters/learning/service.py`
- `app/host/adapters/research/plan_tasks.py`
- `app/host/schema_registry.py`

۱۳ محل Host port در Learning:

`browser_learning.py`، `candidate_channels.py`، `capabilities.py`، `curriculum_evolution.py`، `curriculum_tasks.py`، `durable_budget.py`، `knowledge_graph.py`، `learning_service.py`، `practical.py`، `recommendations.py`، `review_channels.py`، `source_sync.py` و `spaced_repetition.py`.

وابستگی manifest باقی‌مانده: `learning.optional_dependencies.capability_database` با `transport = "host-port"` و مسیر `db.learning_connection`.

### وضعیت دیتابیس legacy

بررسی migration registry تا نسخهٔ ۵۸، پس از اعمال drop/renameهای ثبت‌شده، ۴۸ جدول باقی‌مانده در schema قدیمی Learning را نشان می‌دهد: ۲۹ جدول Learning، ۱۶ جدول Knowledge legacy/rollback، دو جدول Task Runtime legacy و یک جدول Chat legacy. این شمارش به معنی انتقال داده یا cutover نیست. تا انتقال copy-only/idempotent، تطبیق شناسه و hash، بررسی FK، backup و rollback، اتصال `capability_database` نباید حذف یا به DB خصوصی دو جدول فعلی Learning هدایت شود.

### اصلاحات جدید مالکیت ارتباط

- Learning اکنون client مستقل خودش را برای قرارداد HTTP نسخه‌دار `learning-reviewers/v1` دارد؛ Host دیگر client متعلق به Knowledge را به `candidate_lifecycle` تزریق نمی‌کند.
- timeout کلاینت با manifest روی ۱۵ ثانیه هم‌راستا شده و نبود endpoint به حالت کاهش‌یافته (بدون reviewer/بدون تأیید) می‌رود.
- API entrypointهای عمومی Learning اضافه شدند و Host adapters به آن‌ها منتقل شدند؛ با این حال ۱۱ coupling و ۱۳ Host port هنوز باید با ارتباط بیرونی واقعی جایگزین شوند، نه صرفاً alias/import.

همهٔ ۱۷ manifest همچنان `standalone=false` هستند. هیچ تغییری به `main` ادغام نشده است.

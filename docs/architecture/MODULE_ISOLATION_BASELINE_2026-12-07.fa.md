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

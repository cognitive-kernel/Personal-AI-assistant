# فهرست مالکیت و نقشهٔ مهاجرت ماژول‌ها

> مبنا: درخت مخزن در شاخهٔ `refactor/independent-module-layout` در زمان تهیهٔ این سند. این سند فهرست اولیهٔ فایل‌های دامنه‌ای است؛ پیش از هر جابه‌جایی باید گراف import و مصرف مسیرهای فایل در همان SHA دوباره تولید شود.

## تصمیم معماری

- بسته‌های قابل‌انتقال در `app/modules/<module>/` قرار می‌گیرند.
- زیرساخت عمومی و قراردادهای host در `app/platform/` قرار می‌گیرند؛ این کدها فایل مشترکِ داخل ماژول‌ها نیستند و از طریق API/Port نسخه‌دار مصرف می‌شوند.
- هر ماژول می‌تواند dependencyهای بیرونی و Platform خود را در manifest اعلام کند. ماژول مجاز نیست به فایل داخلی ماژول دیگری import بزند.
- `app/main.py` فقط Composition Root است: ساخت برنامه، اتصال routerها و lifecycle. منطق دامنه نباید در آن بماند.
- تست‌های واحد، assets، templates، migrations و راهنمای اختصاصی کنار ماژول قرار می‌گیرند. تست‌های واقعی بین‌ماژولی در `tests/integration/` باقی می‌مانند.
- اسکریپت‌های عملیاتی فقط در صورتی به ماژول منتقل می‌شوند که مالکیت آن‌ها روشن و استفادهٔ بیرونی آن‌ها مشخص شده باشد؛ ابزارهای عمومی در `tools/` می‌مانند.

## نگاشت اولیهٔ فایل‌های فعلی app/

| بستهٔ مقصد | فایل‌های فعلی با پیشوند/دامنهٔ مربوط |
|---|---|
| `modules/autonomous_engineering` | تمام `app/autonomous_engineering*.py`؛ رابط کاربری `app/static/autonomous-engineering.*` و فایل‌های JS هم‌نام؛ ابزارها و آزمون‌های مختص Autonomous Engineering |
| `modules/ai_learning` | کل `app/ai_learning/` شامل browser_extension، static، templates و تست‌های اختصاصی |
| `modules/learning` | `learning*.py`، `curricula*.py`، `curriculum_evolution*.py`، `spaced_repetition.py`، `browser_learning.py` |
| `modules/knowledge` | `knowledge_base*.py`، `knowledge_lifecycle*.py`، `factual_*.py`، `claim_*.py`، `retrieval_evaluation.py` |
| `modules/experience` | `experience*.py` |
| `modules/research` | `research_*.py`، `chat_research.py`، `web_sources.py` |
| `modules/chat` | `chat_audit.py`، `chat_feedback.py`، `chat_history.py` |
| `modules/programming` | `programming_routes.py`، `programming_tasks.py` |
| `modules/sandbox` | `sandbox*.py` |
| `modules/cloud_resources` | `cloud_resource*.py`، `cloud_provider_adapters.py`، `oci_quota*.py`، `kaggle_quota*.py` |
| `modules/task_runtime` | `task_*.py` |
| `modules/storage` | `db.py`، `db_backup.py`، `backup_scheduler.py`، `schema_*.py`، `storage_*.py` |
| `modules/llm_runtime` | `ollama.py`، `ollama_context.py`، `pinned_http.py` |
| `modules/self_improvement` | `self_improvement*.py` |
| `modules/quality` | `answer_quality*.py`، `assessment_review.py` |
| `modules/platform_adapters` | `config.py`، `hardware.py`، `windows_powershell.py`، `usage_metrics.py` |

این نگاشت اولیه است، نه مجوز انتقال کورکورانه. برای نمونه، `task_runtime` و `storage` ممکن است در نسخهٔ نهایی زیرساخت Platform باشند، نه قابلیت قابل‌نصب مستقل؛ این تصمیم با بررسی مصرف‌کنندگان و قراردادهای آن‌ها قطعی می‌شود.

## پوشه‌های رابط کاربری

در حال حاضر چندین صفحه و asset دامنه‌ای زیر `app/static/` قرار دارند. این‌ها باید به مالک خود منتقل شوند:

- Autonomous Engineering: فایل‌های `autonomous-engineering-*` و صفحهٔ `autonomous-engineering.html`.
- AI Learning: فایل‌های `ai-learning.*`؛ باید با `app/ai_learning/static/` فعلی ادغام شوند، بدون دو نسخهٔ موازی.
- Learning: `learning.js` و `learning-candidates.js`.
- Shell عمومی برنامه: `index.html`، `dashboard-*`، `page-navigation.js`، `favicon.ico` و CSS عمومی در مالکیت Host/UI Shell می‌مانند، مگر آنکه بررسی templateها مالک دیگری را ثابت کند.

URLهای عمومی فعلی مانند `/static/...` نباید در مهاجرت تغییر کنند؛ Host باید assetهای بسته‌ها را mount یا package-resource کند و مسیرهای قدیمی را تا پایان مهاجرت با آزمون سازگاری حفظ کند.

## زیرساخت و مرزهای اشتراک

نامزدهای اولیهٔ Platform:
- تنظیمات و bootstrap عمومی، تشخیص محیط و سخت‌افزار؛
- پایگاه داده و migration runner عمومی؛
- task queue/lease/runtime عمومی؛
- logging، metrics و HTTP client امن؛
- قراردادهای مشترک، event bus و lifecycle.

انتقال هر نامزد به Platform تنها وقتی مجاز است که API مستقل، بدون import معکوس از featureها داشته باشد. Platform نباید policy یا مدل دامنه‌ای Learning، Autonomous Engineering یا هر ماژول دیگر را بشناسد.

## ترتیب مهاجرت کم‌ریسک

1. تولید manifest ماشین‌خوان مالکیت فایل‌ها و گراف import AST برای تمام `app/`، `tests/`، `scripts/` و assetها؛ ثبت import پویا و path accessهایی که AST نمی‌بیند.
2. افزودن تست معماری برای منع import بین داخلی ماژول‌ها، cycle، مالکیت یکتای state/lock/cache/executor، مسیر asset و استقلال package.
3. انتخاب یک ماژول عمودی به‌عنوان pilot؛ انتقال کد، تست‌ها، assets، docs و ابزارهای اختصاصی آن در یک تغییر اتمیک؛ اصلاح تمام entrypointها و مسیرها.
4. اجرای تست‌های واحد ماژول، contract، تست‌های مصرف‌کنندگان، import-order در subprocess، startup و CI روی سیستم‌عامل‌های پشتیبانی‌شده.
5. فقط پس از موفقیت گیت‌ها، انتقال ماژول بعدی. هر مرحله commit مستقل دارد و هیچ انتقال نیمه‌کاره‌ای وارد `main` نمی‌شود.
6. پس از اتمام انتقال همهٔ ماژول‌ها، حذف compatibility shimها با جست‌وجوی مصرف‌کننده و اثبات عدم استفاده؛ به‌روزرسانی مستندات توسعه، بسته‌بندی و bootstrap.

## مواردی که پیش از اولین جابه‌جایی باید اثبات شوند

- [ ] همهٔ importهای مستقیم، نسبی، پویا و importهای داخل TYPE_CHECKING ثبت شوند.
- [ ] مسیرهای `__file__`، `Path.cwd()`، فایل‌های SQLite، state/checkpoint، log و config مشخص شوند.
- [ ] همهٔ `StaticFiles`، `FileResponse`، template و URLهای hard-coded شناسایی شوند.
- [ ] entrypointهای `run.py`، CLIها، workerها، subprocessها و اسکریپت‌های PowerShell/POSIX بررسی شوند.
- [ ] تمام workflowها، Dockerfileها، bootstrapها، package discovery و package-data به مسیرهای جدید نگاشت شوند.
- [ ] تست‌های monkeypatch و import compatibility برای هر ماژول مشخص شوند.
- [ ] هیچ فایل دادهٔ runtime یا secret در جابه‌جایی تغییر، حذف یا بازنویسی نشود.

## وضعیت

- [x] قرارداد معماری استقلال ماژول‌ها ثبت شد.
- [x] فهرست اولیهٔ دامنه‌های فعلی و مالکیت احتمالی تهیه شد.
- [ ] manifest و گراف وابستگی کامل تولید نشده است.
- [ ] هیچ فایل اجرایی در این مرحله جابه‌جا نشده است.
- [ ] هیچ ادعایی دربارهٔ استقلال عملیاتی ماژول‌ها تا عبور تست‌های نصب/انتقال پذیرفته نیست.

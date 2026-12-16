# فهرست مالکیت و نقشهٔ مهاجرت ماژول‌ها

> مبنا: درخت مخزن در شاخهٔ `refactor/independent-module-layout` در زمان تهیهٔ این سند. این سند فهرست اولیهٔ فایل‌های دامنه‌ای است؛ پیش از هر جابه‌جایی باید گراف import و مصرف مسیرهای فایل در همان SHA دوباره تولید شود.


## ممیزی مجدد و baseline جاری — ۲۰۲۶-۱۲-۰۸

آخرین SHA شاخه: `a8ea6f8eb69f485cbbdcd51bbe90be65fd43489b`.

- [آخرین Workflow ممیزی معماری](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48024075865)
- [Artifact گزارش ممیزی](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48024075865/artifacts/16150637300)
- [Workflow تست مستقل ماژول‌ها](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48024091490)

### نتایج ممیزی ماشینی

- ۱٬۷۰۴ فایل tracked؛ ۱٬۴۰۰ فایل در محدودهٔ اسکن ممیزی تحلیل شدند.
- صفر فایل tracked بی‌مالک و صفر فایل اختصاصی ماژول خارج از پوشهٔ مالک.
- ۶٬۹۹۸ یال import ایستا؛ صفر یال کاندید بین‌ماژولی.
- ۹۴ فایل دارای dynamic import؛ صفر dynamic import حل‌نشدهٔ تأییدنشده.
- ۵۸۶ فایل path-sensitive؛ صفر خطای parse.
- صفر وابستگی import از ماژول به Host؛ صفر نقض مرز ماژول و UI.
- ۳۰۰ یال اتصال Host به entrypointهای عمومی؛ صفر import داخلی Host از implementation ماژول‌ها طبق قواعد ممیزی.
- صفر نامزد منطق دامنه و ۸ نامزد coupling داخلی Host.
- ۱۷ قرارداد ساختاری دیتابیس و صفر خطای قرارداد.

**گیت ممیزی مسدود است.**

ممیزی جدید ۸ blocker اجرایی را آشکار کرده است: `app/main.py` و ۷ adapter مربوط به Learning، Knowledge و Sandbox هنوز اجرای handlerهای دامنه را درون Host انجام می‌دهند یا وابستگی‌های Host را به handlerهای ماژول تزریق می‌کنند. قواعد ممیزی و تست‌ها اصلاح شده‌اند تا تا زمان حذف این wiringها، ممیزی موفق اعلام نشود.

### نتایج تست مستقل

در اجرای push روی SHA دقیق شاخه:

- هر ۱۷ ماژول در runner جداگانه کپی، نصب و تست شد؛ تمام ۱۷ job موفق شدند.
- هر ۴ تست مرزی Host نیز موفق شدند: Autonomous Engineering، Learning، Research و Schema Registry.
- تست کامل پروژه به‌دلیل فعال نبودن گیت استقلال کامل، **skip** شد.
- اجرای Pull Request نیز ماتریس ۱۷ ماژول و ۴ مرز Host را اجرا می‌کند.

### گیت اجرای تست کامل

در commit `5a9cd68d`، workflow اصلاح شد تا تست کامل پروژه فقط زمانی اجرا شود که مقدار `standalone = true` در manifest تمام ماژول‌ها تأیید شود. اکنون هر ۱۷ ماژول `standalone = false` دارند؛ بنابراین تست کامل پروژه skip می‌شود. موفقیت تست مستقل هر ماژول به‌تنهایی تکمیل معیارهای استقلال نیست.

### بررسی دستی runtime — وضعیت فعلی پس از PR #973

- `app/main.py` همچنان Host composition root است و از `discover_task_handlers` برای ساخت map تنظیمات endpointهای HTTP نسخه‌دار از manifest ماژول‌ها استفاده می‌کند؛ این map حاوی callableهای Python نیست.
- حالت embedded همچنان default است و `start_worker_lanes()` worker threadها را در process میزبان اجرا می‌کند؛ این رفتار برای سازگاری حفظ شده است.
- در حالت external، Host laneهای embedded را شروع نمی‌کند. process مستقل Task Runtime باید با `task-runtime-worker` اجرا شود و config صریح `TASK_RUNTIME_TASK_LANES_JSON` یا `TASK_RUNTIME_TASK_HANDLERS_JSON` را دریافت کند.
- پس از PR #973، launcher repository-level فقط compatibility wrapper است؛ process خارجی دیگر `app.host.module_registry` یا `app.modules.*` را import/discover نمی‌کند.
- هیچ callable handler از Host به Task Runtime داده نمی‌شود؛ dispatch به ماژول مالک از طریق HTTP endpoint نسخه‌دار انجام می‌شود.
- FastAPI lifespan در Host، `_host_runtime_maintenance_loop` را راه‌اندازی می‌کند؛ loop هر ۶۰ ثانیه فقط maintenance مربوط به Learning را اجرا می‌کند. cleanup مربوط به Sandbox با PR #975 از این loop حذف و به `sandbox_runner.application.lifecycle` منتقل شده است؛ Host در حالت embedded فقط start/stop lifecycle عمومی Sandbox را انجام می‌دهد و در حالت external scheduler دوم ایجاد نمی‌کند.
- shutdown فعلی Host، worker laneهای embedded را با timeout متوقف می‌کند؛ supervisor مستقل، health-based restart و پذیرش crash/recovery چندپردازه هنوز وجود ندارد.

### وضعیت Task Runtime پس از PR #973

- API مستقل `task_runtime.api.create_app()` و `create_router()` حفظ شده است.
- `task-runtime-worker` entrypoint متعلق به package است و فقط از endpoint configuration صریح JSON استفاده می‌کند.
- `scripts/run_external_workers.py` compatibility wrapper است و import از Host یا sibling ندارد.
- worker lifecycle، loopback validation و shutdown timeout در package قرار دارند.
- Task Runtime همچنان مالک queue، event history، lease/fencing، checkpoint، task controls، worker transport، private SQLite schema و migration history است.
- حالت embedded پیش‌فرض و Host maintenance loop هنوز مانع پذیرش استقلال عملیاتی کامل هستند؛ بنابراین `standalone = false` باقی می‌ماند.

### وضعیت داده و migration

محیط توسعه دادهٔ مهمی ندارد و بازسازی دادهٔ آزمایشی قابل قبول است. این موضوع مجوز حذف بی‌برنامهٔ schema، migration، قرارداد یا قابلیت rollback نیست؛ migrationها باید همچنان قابل‌تکرار، قابل‌اعتبارسنجی و fail-closed باشند. هیچ دیتابیس عملیاتی یا دادهٔ کاربر در این مرحله هدف تغییر قرار نگرفته است.

### وضعیت standalone

هر ۱۷ ماژول در manifest فعلی `standalone = false` دارند. موفقیت ماتریس مستقل فقط نصب و تست پوشهٔ ماژول در محیط ایزولهٔ تعریف‌شده در CI را ثابت می‌کند؛ برای تأیید نهایی هنوز باید اجرای clean-copy واقعی، وابستگی‌های اختیاری در حالت فعال/غیرفعال، migration و rollback، مسیرهای runtime، و ارتباطات بیرونی نسخه‌دار تکمیل شوند.

## تصمیم معماری قطعی

- هر ماژول در `app/modules/<module>/` یک بستهٔ خودبسنده است؛ تمام کد، requirements، تنظیمات، UI، assets، templates، migrations، tests، scripts و docs اختصاصی آن فقط در همین پوشه و زیرشاخه‌هایش قرار می‌گیرند.
- وابستگی داخلی بین ماژول‌ها مطلقاً ممنوع است؛ هیچ import مستقیم/غیرمستقیم/پویا، فراخوانی سرویس، بارگذاری asset یا دسترسی فایل‌سیستمی به ماژول دیگر مجاز نیست.
- وابستگی به کد داخلی Host یا Platform نیز ممنوع است. هر ماژول باید بدون Host و بدون حضور سایر ماژول‌ها نصب، import، اجرا و تست شود.
- فقط کتابخانه‌ها و سرویس‌های بیرونی اعلام‌شده در manifest و requirements همان ماژول مجازند.
- قابلیت مشابه موردنیاز چند ماژول باید در هر ماژول به‌صورت مستقل پیاده‌سازی یا adapter شود؛ shared internal package یا فایل مشترک مجاز نیست.
- ارتباط اختیاری با Host یا سامانه‌های دیگر فقط از پروتکل بیرونی مستقل مانند HTTP، CLI/process یا فایل تبادلی schemaدار انجام می‌شود؛ کد داخلی طرف مقابل import نمی‌شود.
- Host فقط bootstrap، کشف، پیکربندی و اتصال بسته‌ها را انجام می‌دهد و مالک منطق دامنه یا فایل اختصاصی ماژول نیست.
- تست‌های استقلال داخل پوشهٔ خود ماژول قرار می‌گیرند؛ تست‌های بیرونی صرفاً black-box هستند.
- تمام ابزارهای اختصاصی نیز داخل پوشهٔ مالک خود قرار می‌گیرند؛ ابزار عمومی مخزن تنها در صورتی بیرون ماژول می‌ماند که به هیچ ماژول وابسته نباشد.

## نگاشت اولیهٔ فایل‌های فعلی app/

| بستهٔ مقصد | فایل‌های فعلی با پیشوند/دامنهٔ مربوط |
|---|---|
| `modules/autonomous_engineering` | تمام منطق دامنه، orchestration، state/broker، provisioning، locks، runner و API باید در بسته باشد؛ فایل‌های `app/autonomous_engineering*.py` فقط compatibility facade یا اتصال Host باقی می‌مانند. رابط کاربری، اسکریپت‌های Windows/POSIX، workflowهای اختصاصی و تست‌های ماژول نیز باید به مالکیت بسته منتقل شوند. در ممیزی فعلی، broker setup هنوز در Host بود؛ در commit مهاجرت broker setup به `infrastructure/broker_setup.py` منتقل و تست آن به `modules/autonomous_engineering/tests/` منتقل شد. هستهٔ orchestration و اتصال سرویس‌های GitHub/Codex هنوز نیازمند ممیزی و تفکیک بیشتر است. |
| `modules/ai_learning` | `service.py`، `evaluation.py`، `config.py`، `network.py`، دیتابیس مستقل، assetها و تست‌های بسته؛ routeها و UI نیز به بسته منتقل شده‌اند؛ Host shimهای `app/ai_learning/` فقط loopback security را تزریق می‌کنند |
| `modules/learning` | `learning*.py`، `curricula*.py`، `curriculum_evolution*.py`، `spaced_repetition.py`، `browser_learning.py` (برش rubric/scoring مستقل منتقل شده؛ بقیهٔ دامنه باقی است) |
| `modules/knowledge` | `knowledge_base*.py`، `knowledge_lifecycle*.py`، `factual_*.py`، `claim_*.py`، `retrieval_evaluation.py` |
| `modules/experience` | `experience*.py` |
| `modules/research` | `research_*.py`، `chat_research.py`، `web_sources.py` |
| `modules/chat` | `chat_audit.py`، `chat_feedback.py`، `chat_history.py` |
| `modules/programming` | `programming_routes.py`، `programming_tasks.py` |
| `modules/sandbox` | `sandbox.py` به‌همراه `runner.py` مستقل (فقط container execution engine؛ consent، task handlers، routes و UI باقی‌اند) |
| `modules/cloud_resources` | `cloud_resources.py` و `cloud_resource*.py`، `cloud_provider_adapters.py` (discovery، candidate lifecycle، planning، API و persistence مستقل؛ Host فقط Task Runtime/Research/Cloud Quota ports را تزریق می‌کند) |
| `modules/cloud_quota` | `oci_quota.py`، `oci_quota_client.py`، `kaggle_quota.py`، `kaggle_quota_client.py` (parser/clientهای read-only، consent/snapshot persistence و routeهای Kaggle/OCI؛ Host فقط router و portها را تزریق می‌کند) |
| `modules/knowledge` | `claim_test_coverage.py`، `retrieval_evaluation.py` و benchmark ساختاری مرتبط (فقط primitives مستقل؛ هستهٔ DB، verification، routes و UI هنوز منتقل نشده‌اند) |
| `modules/quality` | `answer_quality_dataset.py`، `answer_quality_evaluation.py` و benchmark داده‌ای نسخه‌دار (فقط dataset/lexical primitives؛ ارزیابی زنده، DB، Ollama، routes و UI باقی‌اند) |
| `modules/research` | `web_sources.py`، `pinned_http.py`، planner، task contracts و API route factory (public source acquisition و planning مستقل؛ source sync/persistence، Chat integration و UI باقی‌اند) |
| `modules/llm_runtime` | `ollama.py`، `ollama_context.py`، `urls.py`، `transport.py`، `memory.py` و `usage_metrics.py` (Ollama/OpenAI provider orchestration، context policy، secure transport و telemetry مستقل؛ model lifecycle، process control، routes و UI باقی‌اند) |
| `modules/task_runtime` | `task_*.py` (queue/event repository، private DB/migrations، lease/fencing، checkpoint، controls، worker/scheduler و API در package؛ Host/external writer cutover باقی است) |
| `modules/storage` | `db.py`، `db_backup.py`، `backup_scheduler.py`، `schema_*.py`، `storage_*.py` |
| `modules/llm_runtime` | `ollama.py`، `ollama_context.py`، `urls.py`، `transport.py`، `memory.py` |
| `modules/self_improvement` | `self_improvement*.py` |
| `modules/quality` | `answer_quality*.py`، `assessment_review.py` |
| `modules/platform_adapters` | `hardware.py` و `windows_powershell.py`؛ بستهٔ مستقل سخت‌افزار/PowerShell با API تنظیمات تزریقی است. `config.py` در مالکیت Host composition و `usage_metrics.py` در مالکیت LLM Runtime باقی می‌مانند و وابستگی این بسته نیستند. |

این نگاشت اولیه است، نه مجوز انتقال کورکورانه. هیچ‌یک از این نامزدها مجوز ایجاد وابستگی داخلی مشترک نیستند. اگر قابلیتی بین چند ماژول مشترک به نظر برسد، پیاده‌سازی/adapter مستقل آن باید در پوشهٔ هر مصرف‌کننده قرار گیرد یا به سرویس بیرونی با پروتکل استاندارد تبدیل شود.

## پوشه‌های رابط کاربری

در حال حاضر چندین صفحه و asset دامنه‌ای زیر `app/static/` قرار دارند. این‌ها باید به مالک خود منتقل شوند:

- Autonomous Engineering: فایل‌های `autonomous-engineering-*` و صفحهٔ `autonomous-engineering.html`.
- AI Learning: فایل‌های `ai-learning.*` به `app/modules/ai_learning/assets/dashboard/` منتقل شده‌اند؛ مسیرهای عمومی از Host به این assetها نگاشت می‌شوند.
- Learning: `learning.js` و `learning-candidates.js`.
- Shell عمومی برنامه: `index.html`، `dashboard-*`، `page-navigation.js`، `favicon.ico` و CSS عمومی در مالکیت Host/UI Shell می‌مانند، مگر آنکه بررسی templateها مالک دیگری را ثابت کند.

URLهای عمومی فعلی مانند `/static/...` نباید ناخواسته تغییر کنند؛ هر ماژول assetهای خودش را از داخل بستهٔ خودش ارائه می‌کند و Host فقط مسیر/protocol عمومی را به entrypoint مستقل آن متصل می‌کند.

## قابلیت‌های ظاهراً مشترک

تنظیمات، پایگاه داده، task queue/lease، logging، metrics، HTTP client، event bus و lifecycle نباید به‌صورت کد داخلی مشترک به ماژول‌ها تحمیل شوند. هر ماژول implementation یا adapter موردنیاز خودش را در پوشهٔ خودش دارد. اگر قابلیت واقعاً باید متمرکز باشد، فقط به شکل سرویس بیرونی با API/protocol مستقل مجاز است؛ import کردن کد داخلی سرویس یا Platform مشترک ممنوع است.

## ترتیب مهاجرت کم‌ریسک

1. تولید manifest ماشین‌خوان مالکیت فایل‌ها و گراف import AST برای تمام `app/`، `tests/`، `scripts/` و assetها؛ ثبت import پویا و path accessهایی که AST نمی‌بیند.
2. افزودن تست معماری برای منع هرگونه وابستگی داخلی بین ماژول‌ها و Host، تشخیص import پویا و path access، مالکیت یکتای state/lock/cache/executor، مسیر asset و استقلال کامل package.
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
- [ ] هیچ import یا دسترسی داخلی به ماژول دیگر یا Host/Platform باقی نماند.
- [ ] هر بسته در محیط خالی و بدون سایر بسته‌های مخزن نصب، اجرا و تست شود.
- [ ] تمام requirements، تنظیمات، assets، scripts، tests و docs اختصاصی داخل پوشهٔ خود ماژول باشند.


## نتایج ممیزی ماشینی اولیهٔ وابستگی‌ها

گزارش با اسکریپت فقط‌خواندنی `scripts/module_migration/audit.py` و GitHub Actions تولید شده است. اجرای موفق ممیزی روی شاخهٔ مهاجرت، این آمار را ثبت کرد:

- ۴۵۰ فایل Python در `app/`، `tests/` و `scripts/` بررسی شدند.
- ۳۳۹۱ یال import ایستا استخراج شد.
- ۱۱۶ ارجاع کاندید بین‌ماژولی در کد برنامه (`app/`) شناسایی شد.
- با احتساب تست‌ها، ۱۷۶ ارجاع کاندید بین‌ماژولی وجود دارد؛ ۶۰ مورد از آن‌ها در تست‌ها هستند.
- ۲۵ فایل دارای محل import پویا یا بارگذاری ماژول از مسیر هستند.
- ۲۹۵ فایل دارای نشانه‌های حساس به مسیر، فایل‌سیستم، دیتابیس، checkpoint، lock یا asset هستند.
- خطای parse در فایل‌های Python بررسی‌شده گزارش نشد.
- ۶۲ فایل هنوز مالکیت قطعی/قابل‌تشخیص خودکار ندارند؛ این موارد عمدتاً Host، تست‌های عمومی و ابزارهای عملیاتی‌اند و باید دستی تعیین تکلیف شوند.

این اعداد گزارش اولیه‌اند؛ تشخیص مالکیت بر اساس نام و پیشوند فایل heuristic است و به‌تنهایی برای جابه‌جایی کافی نیست. اسکریپت فقط‌خواندنی است و هیچ فایل runtime را تغییر نمی‌دهد.

### نمونه وابستگی‌های واقعی کشف‌شده

- AI Learning به task routes، storage، Ollama و pinned HTTP متصل است.
- Autonomous Engineering به task routes، Windows PowerShell و Ollama متصل است.
- Learning به storage، task runtime، LLM runtime، research، experience، knowledge و quality متصل است.
- Knowledge به storage، task runtime، hardware، LLM runtime و research متصل است.
- Chat History به Learning وابسته است.
- Sandbox به Learning وابسته است.
- Task Runtime نیز در جهت معکوس به Learning و Storage وابستگی دارد.
- DB و Ollama خودشان به config، hardware و اجزای دیگر متصل‌اند.

بنابراین انتقال مستقیم فایل‌ها به پوشه‌های جدید، بدون بازطراحی این نقاط اتصال، استقلال موردنظر را نقض می‌کند. هر یک از این وابستگی‌ها باید با انتقال مالکیت و پیاده‌سازی مستقل در پوشهٔ مصرف‌کننده حذف شود؛ نه با ساخت Platform یا shared package داخلی.


### تفکیک دقیق وابستگی‌های بین‌ماژولی در کد برنامه

در گزارش ممیزی، ۱۱۶ یال import کاندید در کد `app/` به تفکیک مالک مبدأ ثبت شده‌اند:

| ماژول مبدأ | تعداد ارجاعات به کد ماژول‌های دیگر |
|---|---:|
| learning | ۴۷ |
| knowledge | ۱۶ |
| experience | ۸ |
| storage | ۶ |
| ai_learning | ۵ |
| sandbox | ۵ |
| autonomous_engineering | ۴ |
| cloud_resources | ۴ |
| research | ۴ |
| task_runtime | ۴ |
| llm_runtime | ۳ |
| programming | ۳ |
| self_improvement | ۳ |
| chat | ۲ |
| quality | ۱ |
| platform_adapters | ۱ |
| **جمع** | **۱۱۶** |

جهت‌های مهم وابستگی که باید در طراحی مستقل حذف شوند:

- Learning → Task Runtime (۲۸)، Storage (۲۵)، Sandbox (۶)، Knowledge (۵)، Experience (۴)، LLM Runtime (۳)، Research (۳)، Platform Adapters (۱) و Quality (۱).
- Knowledge → Storage (۱۱)، Task Runtime (۸)، LLM Runtime (۲)، Platform Adapters (۱) و Research (۱).
- Experience → Storage (۶)، Task Runtime (۲)، LLM Runtime (۱) و Sandbox (۱).
- AI Learning → LLM Runtime (۲)، Task Runtime (۲) و Storage (۱).
- Autonomous Engineering → LLM Runtime (۲)، Platform Adapters (۱) و Task Runtime (۱).
- Task Runtime → Storage (۲)، Learning (۲) و Sandbox (۱).
- Storage → Platform Adapters (۵) و Task Runtime (۱).
- سایر مسیرها در JSON artifact ممیزی با نام فایل و شمارهٔ خط قابل مشاهده‌اند.

### محل‌های import پویا و وابستگی‌های زمان اجرا

اسکریپت علاوه بر import ایستا، ۲۵ فایل را با فراخوانی‌هایی مانند `__import__`، `importlib.import_module` و `spec_from_file_location` علامت‌گذاری کرده است. از جمله:

- `app/autonomous_engineering_state_broker_unix.py`
- `app/browser_runtime.py`
- `app/learning.py`
- `scripts/autonomous_engineering_codex_runner.py`
- `scripts/ensure_autonomous_state_broker_posix.py`
- تست‌های Autonomous Engineering، Learning، Chat، Sandbox و ابزارهای CLI.

همچنین ۲۹۵ فایل نشانه‌های حساس به مسیر یا state دارند. این عدد به معنی ۲۹۵ خطای قطعی نیست؛ یعنی قبل از جابه‌جایی باید مسیرها و رفتار آن‌ها بررسی شود.

### نتیجهٔ تصمیم‌گیری برای جابه‌جایی

در این ممیزی هیچ انتقال مستقیم و بدون تغییرِ وابستگی‌ای ایمن تشخیص داده نمی‌شود. حتی ماژول‌های کوچک‌تر نیز به Storage یا Task Runtime یا ماژول دیگری متصل‌اند. بنابراین شروع انتقال انبوه با حفظ importهای فعلی، با الزام استقلال کامل مغایر است و می‌تواند اجرای برنامه و داده‌های موجود را خراب کند.

ترتیب اجرایی لازم برای هر ماژول:
1. تثبیت فهرست مالکیت تمام فایل‌های کد، تست، UI، assets، scripts، migrations و docs.
2. پیاده‌سازی مستقل تمام نیازهای بیرونی فعلی داخل همان پوشهٔ ماژول (از جمله storage، task execution، HTTP pinning، LLM adapters و config) یا جایگزینی آن‌ها با پروتکل بیرونی استاندارد؛ هیچ shared internal package ایجاد نشود.
3. انتقال عمودی همهٔ اجزای ماژول به پوشهٔ خودش و اصلاح تمام importها، entrypointها، package data و مسیرهای runtime.
4. افزودن migration سازگار برای حفظ داده‌های قبلی، state، checkpoint، lock و cache.
5. اجرای تست‌های واحد، رفتاری، نصب در پروژهٔ خالی و تست عدم وابستگی به تمام بسته‌های دیگر.
6. فقط پس از عبور همهٔ تست‌ها، حذف فایل‌های قدیمی و shimهای موقت.

### وضعیت گیت مهاجرت

- [x] اسکریپت اولیهٔ استخراج importها و نشانه‌های مسیر اضافه شد.
- [x] اجرای اسکریپت در GitHub Actions موفق بود و artifact گزارش تولید شد.
- [x] importهای نسبی نیز در تحلیل به مسیر ماژول resolve می‌شوند.
- [ ] مالکیت فایل‌های باقی‌ماندهٔ نامشخص هنوز باید با گزارش audit نهایی تعیین تکلیف شود.
- [ ] importهای پویا و مسیرهای حساس هنوز نیازمند بررسی دستی هستند.
- [x] ماژول Chat شامل persistence/feedback/audit، routeهای CRUD و feedback، و candidate-staging protocol نسخه‌دار است؛ adapterهای قدیمی فقط برای سازگاری Host باقی مانده‌اند.
- [x] persistence، feedback، audit و APIهای conversation در بستهٔ Chat قرار دارند؛ orchestration پژوهش و shell عمومی در سطح Host composition هستند و جزء دامنهٔ Chat نیستند.
- [x] بستهٔ مستقل Cloud Quota شامل parserها و clientهای read-only برای OCI و Kaggle ایجاد شد؛ مسیرهای قدیمی فعلاً adapter سازگاری هستند.
- [x] تست‌های بسته‌بندی و رفتار Cloud Quota در job مستقل بدون Host با موفقیت اجرا شدند.
- [x] برش مستقل Knowledge شامل claim-to-test coverage، retrieval metrics و benchmark نسخه‌دار ایجاد شد؛ فقط از کتابخانهٔ استاندارد Python استفاده می‌کند.
- [ ] انتقال کامل هستهٔ Knowledge شامل factual verification، retrieval orchestration، routes و UI انجام نشده است؛ source-index persistence اکنون در دیتابیس مستقل Knowledge قرار دارد.
- [x] برش مستقل Learning برای اعتبارسنجی و امتیازدهی deterministic rubric، همراه fixture کالیبراسیون، منتقل شد.
- [ ] انتقال curriculum، candidate workflows، persistence، task handlers، model/retrieval integrations، routes و UI در Learning باقی است.
- [x] نصب و تست مستقل بستهٔ Learning در job اختصاصی PR موفق شد.
- [x] برش مستقل Programming شامل contracts، orchestration و API route factory با queue/validation/auth ports تزریقی به بستهٔ قابل نصب منتقل شد؛ Host فقط composition و worker adapter را نگه می‌دارد.
- [x] schema و migrationهای checksummed مربوط به candidate/discovery/claim/review/selection در DB اختصاصی Cloud Resources منتقل شده‌اند؛ provider consent و quota snapshots متعلق به Cloud Quota هستند.
- [x] repository، discovery orchestration و API route factory در بستهٔ Cloud Resources قرار گرفتند؛ Host فقط providerهای Task Runtime، Research و Cloud Quota را از طریق adapter تزریق می‌کند.
- [x] endpointهای HTTP Kaggle/OCI در `app/modules/cloud_quota/api/routes.py` مالکیت دارند؛ Host فقط Router را mount و auth/store/CLI ports را تزریق می‌کند.
- [x] موتور اجرای Sandbox با runner مستقل، تست‌های Docker mock و بسته‌بندی ایزوله منتقل شد؛ نبود Docker باعث fallback به host نمی‌شود.
- [x] consent persistence و API route factory با queue/config/auth ports تزریقی در بسته هستند؛ [ ] انتقال sandbox task handler، task ownership و Learning practical adapter باقی است؛ UI اختصاصی وجود ندارد و API از shell عمومی مصرف می‌شود.
- [x] نصب و تست مستقل بستهٔ Sandbox در job اختصاصی PR موفق شد.
- [x] Cloud Resources بدون import از Host نصب شد، providerهای Task Runtime/Web Sources/Cloud Quota را از طریق port تزریق کرد و دیتابیس خصوصی را initialize کرد.
- [x] نصب و تست مستقل بستهٔ Knowledge در job اختصاصی PR موفق شد.
- [x] برش مستقل Quality شامل اعتبارسنجی dataset دوزبانه و lexical diagnostics به بستهٔ قابل نصب منتقل شد.
- [ ] انتقال runner ارزیابی زنده، Ollama/DB integration، assessment review، routes و UI در ماژول Quality باقی است.
- [x] نصب و تست مستقل بستهٔ Quality در job اختصاصی PR موفق شد.
- [x] برش Research برای دریافت منبع عمومی با HTTPS، اعتبارسنجی IP، redirect امن و DNS-pinned transport در بستهٔ مستقل قرار گرفت.
- [x] Research API route factory به بسته منتقل شد؛ [ ] source sync/snapshot، persistence دامنه‌ای و task ownership/fencing هنوز به Host adapters متکی‌اند؛ UI اختصاصی وجود ندارد و API از shell عمومی مصرف می‌شود.
- [x] نصب و تست مستقل بستهٔ Research در job اختصاصی PR موفق شد.
- [x] برش مستقل LLM Runtime برای اعتبارسنجی metadata مدل و انتخاب context سازگار با حافظه، همراه CLI JSON، منتقل شد.
- [ ] انتقال Ollama API/client، lifecycle مدل، hardware discovery، transport و سایر اجزای LLM Runtime باقی است.
- [ ] اجرای تست‌های مستقل و نصب بستهٔ LLM Runtime در CI هنوز باید تأیید شود.


## اجرای مهاجرت مرحله‌ای — Chat (بستهٔ persistence و API)

در شاخهٔ مهاجرت، بستهٔ Chat مالک conversation persistence، response feedback، privacy-preserving research audit، routeهای CRUD/feedback و candidate-staging protocol نسخه‌دار است. orchestration پژوهش و مدل در ماژول‌های Research/LLM Runtime و Host composition قرار دارند؛ UI اختصاصی Chat وجود ندارد و shell عمومی برنامه خارج از ماژول باقی می‌ماند.

فایل‌های جدید:
- `app/modules/chat/history.py`: مدیریت گفتگوها و پیام‌ها.
- `app/modules/chat/feedback.py`: ثبت بازخورد پاسخ.
- `app/modules/chat/audit.py`: ثبت audit با hash و metadata محدود، بدون ذخیرهٔ متن خام.
- `app/modules/chat/storage.py`: SQLite مستقل با schema داخلی و درگاه‌های تزریق connection factory.
- `app/modules/chat/hooks.py`: درگاه callback اختیاری برای ثبت candidate؛ بدون import از Learning.
- `app/modules/chat/routes.py`: API مستقل conversation CRUD و response feedback با وابستگی HTTP اختیاری.
- `module.toml`, `requirements.txt`, `README.md` و تست‌های اختصاصی در `app/modules/chat/tests/`.

برای حفظ سازگاری، مسیرهای قدیمی `app/chat_history.py`، `app/chat_feedback.py` و `app/chat_audit.py` فعلاً adapterهای میزبان هستند و API قبلی را به بستهٔ جدید هدایت می‌کنند. اتصال به DB موجود برنامه از طریق connection factory و مسیر دیتابیس تزریق می‌شود؛ در حالت standalone، بسته DBهای خودش را در مسیرهای قابل تنظیم محیطی می‌سازد. callback مربوط به Learning فقط از سمت میزبان تزریق می‌شود و خود بسته هیچ import داخلی به Learning ندارد.

**گیت‌های باقی‌مانده برای این برش:** اجرای تست‌های legacy و standalone روی CI، بررسی سازگاری schema واقعی DB، انتقال orchestration و API/UI مرتبط، و اثبات نصب از پوشهٔ ماژول در پروژهٔ خالی. تا عبور این گیت‌ها، حذف adapterهای قدیمی یا اعلام استقلال کامل Chat مجاز نیست.

## وضعیت

- [x] قرارداد معماری استقلال ماژول‌ها ثبت شد.
- [x] فهرست اولیهٔ دامنه‌های فعلی و مالکیت احتمالی تهیه شد.
- [ ] manifest و گراف وابستگی کامل تولید نشده است.
- [x] بستهٔ مستقل Chat شامل persistence، feedback، audit، API و قراردادهای integration ایجاد شده است.
- [x] بستهٔ مستقل Cloud Quota (OCI/Kaggle quota parser و read-only CLI clients) ایجاد شده است.
- [ ] انتقال کامل همهٔ اجزای Chat و ماژول‌های دیگر انجام نشده است؛ Cloud Resources هنوز orchestration، repositoryها، task integration، routes و UI را در Host دارد؛ schema اختصاصی منتقل شده است.
- [ ] هیچ ادعایی دربارهٔ استقلال عملیاتی ماژول‌ها تا عبور تست‌های نصب/انتقال پذیرفته نیست.


## نمونهٔ ساختار کامل: Autonomous Engineering

نمونهٔ زیر شکل مورد انتظار یک بستهٔ مستقل مهندسی را نشان می‌دهد. نام فایل‌ها و زیرپوشه‌ها در مرحلهٔ انتقال با inventory واقعی تطبیق داده می‌شوند؛ این نمونه به‌تنهایی ادعای وجود همهٔ این فایل‌ها در مخزن فعلی نیست.

```text
app/
└── modules/
    └── autonomous_engineering/
        ├── __init__.py
        ├── module.toml
        ├── requirements.txt
        ├── README.md
        ├── api/
        │   ├── __init__.py
        │   ├── routes.py
        │   ├── schemas.py
        │   └── endpoints/
        ├── domain/
        │   ├── __init__.py
        │   ├── models.py
        │   ├── entities.py
        │   ├── policies.py
        │   └── contracts.py
        ├── services/
        │   ├── engineering_service.py
        │   ├── planning_service.py
        │   ├── execution_service.py
        │   ├── task_service.py
        │   ├── control_service.py
        │   ├── recovery_service.py
        │   └── validation_service.py
        ├── infrastructure/
        │   ├── database/
        │   ├── persistence/
        │   ├── checkpoint/
        │   ├── locking/
        │   ├── process/
        │   ├── filesystem/
        │   └── logging/
        ├── adapters/
        │   ├── ollama/
        │   ├── codex/
        │   ├── github/
        │   ├── runner/
        │   ├── windows/
        │   └── linux/
        ├── ui/
        │   ├── templates/
        │   │   ├── engineering.html
        │   │   └── components/
        │   └── assets/
        │       ├── css/
        │       ├── js/
        │       └── images/
        ├── migrations/
        ├── config/
        ├── scripts/
        ├── tests/
        │   ├── unit/
        │   ├── integration/
        │   ├── architecture/
        │   ├── recovery/
        │   ├── security/
        │   └── acceptance/
        └── docs/
            ├── architecture/
            ├── api/
            ├── installation/
            ├── operations/
            └── troubleshooting/
```

### قاعدهٔ استقلال در مثال

اگر این ماژول برای اتصال به Ollama، GitHub، Codex یا Runner به کدی نیاز دارد، adapter، تنظیمات، requirements و تست آن در همین بسته نگهداری می‌شود. اگر ماژول چت نیز به Ollama نیاز داشته باشد، adapter مستقل خودش را در پوشهٔ چت دارد. ماژول مهندسی هیچ فایل یا سرویس داخلی از چت، یادگیری، AI Learning یا ماژول دیگری دریافت نمی‌کند. حتی کدهای ظاهراً عمومی مانند logging، persistence، locking و process adapter نیز در این مثال مالکیت داخلی همین بسته را دارند؛ هیچ Platform مشترک داخلی پیش‌نیاز اجرای آن نیست.


## اجرای مهاجرت مرحله‌ای — Cloud Quota

یک بستهٔ مستقل و قابل‌انتقال برای منطق خواندن سهمیهٔ حساب‌های OCI و Kaggle ایجاد شد: `app/modules/cloud_quota/`.

- parserهای مستقل JSON/CSV و مدل‌های snapshot در بسته قرار دارند.
- clientهای CLI فقط با `enabled=True` و `user_consent=True` اجرا می‌شوند؛ فرمان‌ها ثابت، read-only، با `shell=False`، timeout محدود و محیط allow-list هستند.
- بسته فقط از کتابخانهٔ استاندارد Python استفاده می‌کند؛ CLIهای ارائه‌دهندگان وابستگی بیرونی اختیاری‌اند.
- manifest، `pyproject.toml`، requirements، README و تست‌های رفتاری/بسته‌بندی درون خود بسته قرار دارند.
- مسیرهای قدیمی `app/oci_quota*.py` و `app/kaggle_quota*.py` به adapterهای سازگاری تبدیل شدند؛ حذف آن‌ها تا اثبات نبود مصرف‌کننده انجام نمی‌شود.
- تست‌های قدیمی میزبان حفظ شده‌اند و نسخهٔ module-owned آن‌ها نیز به `app/modules/cloud_quota/tests/` اضافه شده است.

این انتقال فقط بستهٔ quota را پوشش می‌دهد؛ orchestration و repositoryهای discovery در `app/cloud_resources.py` باقی‌اند؛ provider consent و quota snapshots به Cloud Quota تعلق دارند؛ provider adapters و schema پایه در بستهٔ Cloud Resources قرار گرفته‌اند. routes و UI هنوز منتقل نشده‌اند.


## اجرای مهاجرت مرحله‌ای — Knowledge primitives

بستهٔ `app/modules/knowledge/` اکنون یک برش مستقل و قابل نصب است:

- `claim_test_coverage.py`: استخراج شناسهٔ claim و بررسی fail-closed نگاشت تست‌ها.
- `retrieval_evaluation.py`: معیارهای precision/recall/MRR و ارزیابی queryها.
- benchmark نسخه‌دار در `benchmarks/v1/` و CLI مستقل در `scripts/` همراه بسته قرار گرفت.
- `module.toml`، `pyproject.toml`، requirements، README و تست‌های اختصاصی/بسته‌بندی اضافه شدند.
- مسیرهای قدیمی `app/claim_test_coverage.py` و `app/retrieval_evaluation.py` و CLI قدیمی به adapter سازگاری تبدیل شدند.

این انتقال به معنی تکمیل ماژول Knowledge نیست؛ factual claims، source checks، semantic review، retrieval orchestration، task handlers، API و UI هنوز در فازهای بعدی باقی‌اند. source index و FTS5 اکنون در دیتابیس مستقل Knowledge قرار دارند؛ جداول قدیمی از Learning با انتقال نسخه‌دار و آزمون‌شده خارج می‌شوند.


## اجرای مهاجرت مرحله‌ای — Quality primitives

بستهٔ `app/modules/quality/` شامل validator دادهٔ JSONL دوزبانه، lexical diagnostics و dataset نسخه‌دار benchmark است. تمام کدهای این برش فقط از کتابخانهٔ استاندارد Python استفاده می‌کنند و فایل داده داخل بسته قرار دارد. Manifest، requirements، README، pyproject و تست نصب/import در محیط ایزوله نیز اضافه شدند.

مسیرهای قدیمی `app/answer_quality_dataset.py` و `app/answer_quality_evaluation.py` adapter سازگاری باقی می‌مانند. runner زندهٔ `scripts/run_answer_quality_eval.py` به علت اتصال به DB، Ollama و audit گفتگو هنوز منتقل نشده و باید همراه با adapterهای مستقل همان قابلیت‌ها در فاز بعدی جابه‌جا شود. `assessment_review.py` نیز جزو بخش‌های باقی‌مانده است.


## اجرای مهاجرت مرحله‌ای — Research public sources

بستهٔ `app/modules/research/` اکنون شامل `web_sources.py` و پیاده‌سازی اختصاصی `pinned_http.py` است. وابستگی HTTP pinning درون همین بسته قرار دارد؛ هیچ import از Host یا ماژول دیگری وجود ندارد. تست‌های parser، اعتبارسنجی URL، منع آدرس خصوصی، redirect، proxy isolation، DNS pinning، محدودیت پاسخ و diagnostics نیز داخل پوشهٔ بسته منتقل شدند. تست‌های وابسته به DB/Learning عمداً در تست‌های میزبان باقی ماندند، زیرا جزو orchestration مصرف‌کننده‌اند.

`app/web_sources.py` به alias سازگاری برای حفظ identity ماژول و رفتار monkeypatch تبدیل شد. `app/pinned_http.py` برای مصرف‌کنندگان قدیمی دست‌نخورده باقی ماند؛ Research نسخهٔ مستقل خودش را دارد. این بسته فقط لایهٔ دریافت منابع را پوشش می‌دهد و کل Research مستقل اعلام نمی‌شود.


## اجرای مهاجرت مرحله‌ای — LLM Runtime context selector

`app/modules/llm_runtime/` اکنون یک بستهٔ مستقل برای `ollama_context.py` دارد. مدل‌متادیتا، معماری، محدودیت حافظه، context فعال و قابلیت tool calling بدون وابستگی به Host یا سایر ماژول‌ها محاسبه می‌شوند. تست‌های رفتاری، CLI فایل JSON و نصب/import ایزوله درون پوشهٔ ماژول قرار گرفتند. مسیر قدیمی `app/ollama_context.py` به adapter سازگار تبدیل شده و اجرای مستقیم آن همچنان CLI قبلی را فراخوانی می‌کند.

این برش به معنی انتقال کامل LLM Runtime نیست؛ `ollama.py`، مدل lifecycle، hardware discovery و transport هنوز باید با adapterهای مستقل خودشان منتقل شوند.


## اجرای مهاجرت مرحله‌ای — Cloud Resources primitives

در `app/modules/cloud_resources/` سه جزء بدون وابستگی داخلی منتقل شدند: `cloud_provider_adapters.py` (استخراج ادعاهای دارای شواهد)، `cloud_resource_policy.py` (ارزیابی fail-closed سیاست provider) و `cloud_resource_planner.py` (انتخاب نامزد منابع). پیاده‌سازی planner از policy داخل همان بسته استفاده می‌کند. تست‌های رفتاری و تست نصب/import مستقل نیز داخل بسته قرار دارند. مسیرهای قدیمی `app/cloud_provider_adapters.py`، `app/cloud_resource_policy.py` و `app/cloud_resource_planner.py` به aliasهای سازگاری تبدیل شدند تا هویت ماژول و monkeypatchهای مصرف‌کنندگان حفظ شود.

این بسته primitives تصمیم‌گیری و schema/migrationهای checksummed برای candidate، discovery run، evidence claim و selection plan را پوشش می‌دهد. orchestration و repositoryهای Host، task lease/ownership integration، source discovery orchestration، routes و UI هنوز منتقل نشده‌اند؛ provider consent و quota snapshotها در Cloud Quota هستند. اجرای remote همچنان صریحاً خارج از این بسته است.


## اجرای مهاجرت مرحله‌ای — Learning rubric

بستهٔ `app/modules/learning/` اکنون شامل پیاده‌سازی مستقل `rubric.py`، fixture نسخه‌دار، manifest، requirements، pyproject، README و تست‌های رفتاری/بسته‌بندی است. این بخش فقط از کتابخانهٔ استاندارد Python استفاده می‌کند و امتیاز مفهومی را صریحاً معادل اثبات فهم یا صحت علمی نمی‌داند. مسیر قدیمی `app/learning_rubric.py` به alias سازگاری تبدیل شد.

این بسته هنوز کل Learning نیست؛ curriculum، candidate workflows، DB/storage، task handlers، LLM/retrieval integration، API و UI باید در فازهای بعدی منتقل شوند.


## اجرای مهاجرت مرحله‌ای — Sandbox runner

موتور اجرای container از `app/sandbox.py` به `app/modules/sandbox/runner.py` منتقل شد. این بسته هیچ import داخلی از Host یا ماژول دیگر ندارد و فقط به کتابخانهٔ استاندارد Python متکی است؛ Docker CLI/Engine یک سرویس بیرونی اختیاری است که فقط برای اجرای واقعی لازم می‌شود. تست‌های runner که به DB/Learning وابسته بودند از تست‌های مستقل حذف شدند و در تست‌های میزبان باقی ماندند؛ تست‌های اجرای ایزوله، image digest pinning، محدودیت شبکه/ورودی/خروجی، timeout، cancellation و cleanup درون بسته منتقل شدند. مسیر قدیمی `app/sandbox.py` alias همان module object است تا importهای قدیمی و monkeypatchها حفظ شوند.

این مهاجرت فقط موتور اجرا را پوشش می‌دهد؛ consent، sandbox_tasks، task ownership/lease، route، UI و integration با Learning هنوز در فازهای بعدی باقی‌اند.


## اجرای مهاجرت مرحله‌ای — Autonomous Engineering contracts و log safety

بستهٔ `app/modules/autonomous_engineering/` اکنون شامل قراردادهای سخت‌گیرانهٔ Pydantic، ثابت‌های HTTP/retry و ابزارهای مستقل redaction و استخراج علت شکست workflow است. فقط وابستگی بیرونی `pydantic>=2` اعلام شده؛ هیچ کد Host یا ماژول دیگری import نمی‌شود. تست‌های قرارداد، امنیت لاگ و نصب ایزوله اضافه شدند. مسیرهای قدیمی `app/autonomous_engineering_contracts.py` و `app/autonomous_engineering_run_log_safety.py` به aliasهای سازگاری تبدیل شدند.

این تغییر به‌هیچ‌وجه به معنی استقلال کل Autonomous Engineering نیست. مهم‌ترین اجزای حساس شامل fencing/ownership، lease، checkpoint، broker، process runner، GitHub/Codex، persistence و UI هنوز در شاخهٔ قدیمی هستند و باید با تست‌های recovery و multi-process منتقل شوند.


## اجرای مهاجرت مرحله‌ای — Platform Adapters

`app/modules/platform_adapters/` شامل `hardware.py` و `windows_powershell.py` با import نسبی داخلی است. package فقط از stdlib استفاده می‌کند؛ `psutil` یک extra اختیاری برای telemetry بهتر است. تست‌های hardware، نصب ایزوله و ایجاد دیتابیس خصوصی افزوده شده‌اند. مسیرهای قدیمی `app/hardware.py` و `app/windows_powershell.py` aliasهای سازگاری Host هستند. این بستهٔ leaf برای محدودهٔ سخت‌افزار/PowerShell مستقل است؛ تنظیمات سراسری در Host و usage telemetry در LLM Runtime مالکیت جداگانه دارند.

این بسته به‌عنوان shared internal Platform برای ماژول‌های دیگر استفاده نخواهد شد؛ مطابق قرارداد، هر ماژول مصرف‌کننده در زمان مهاجرت نسخهٔ مستقل adapterهای موردنیازش را داخل پوشهٔ خودش خواهد داشت. config، usage metrics و bootstrap باقی مانده‌اند.


## اجرای مهاجرت مرحله‌ای — Storage schema migration primitives

بخش مستقل primitives مربوط به migrationهای SQLite به `app/modules/storage/` منتقل شد:

- `schema_migrations.py`: اجرای transactional و versioned migrationها، checksum، fingerprint و baseline adoption صریح.
- تست‌های رفتاری در `tests/test_schema_migrations.py` داخل خود بسته قرار گرفتند و import آن‌ها فقط از package مستقل انجام می‌شود.
- `module.toml`، `pyproject.toml`، `requirements.txt` و README مستقل اضافه شدند؛ runtime dependency فقط کتابخانهٔ استاندارد Python است.
- `app/schema_migrations.py` اکنون adapter سازگاری با alias همان module object است تا importهای قدیمی و هویت کلاس‌ها حفظ شوند.
- CI اجرای تست‌های Storage مستقل را نیز به مرحلهٔ تست بسته‌های ماژولی اضافه کرد.

این انتقال فقط موتور عمومی migration را پوشش می‌دهد؛ `schema_registry.py` و schemaهای اختصاصی، `db.py` و connection policy، backup/restore، health، routes و repositoryها هنوز منتقل نشده‌اند. بنابراین Storage کامل یا مستقل اعلام نمی‌شود. تست CI این commit هنوز باید اجرا و موفق شود.


## اجرای مهاجرت مرحله‌ای — Task Runtime contracts

برش مستقل اولیهٔ قراردادهای عمومی Task Runtime در `app/modules/task_runtime/` ایجاد شد:

- ثابت‌های وضعیت و retry، محدودیت‌های ورودی، خطاهای عمومی و توابع timestamp/JSON serialization و deserialization به `contracts.py` منتقل شدند.
- `module.toml`، `pyproject.toml`، requirements و README مستقل اضافه شدند؛ وابستگی runtime فقط کتابخانهٔ استاندارد Python است.
- تست‌های مستقل قرارداد و تست نصب در محیط ایزوله اضافه شدند.
- `app/task_manager_core.py` به alias سازگاری تبدیل شد تا importهای فعلی و هویت exceptionها/توابع حفظ شوند.
- تست بستهٔ Task Runtime به CI اضافه شد.

بستهٔ Task Runtime اکنون queue/event repository، SQLite schema و migrationهای خصوصی، lease/fencing، checkpoint، task controls، worker allow-listed، scheduler، API عمومی و mutation guard را مالک است. کار باقی‌مانده cutover برنامه است: تبدیل `app/task_*.py` تکراری به Host adapters/compatibility shims، انتقال تمام writer/readerهای Python/PowerShell/C#/POSIX به API و mutation_guard ماژول، اجرای importer idempotent پس از توقف writerهای legacy، تطبیق ID/hash و سپس حذف جداول legacy از Learning. تا تکمیل این cutover و تست crash/restart، `standalone = false` باقی می‌ماند.


### Task Runtime — برش مستقل cursor صفحه‌بندی

- [x] کدگذاری/رمزگشایی cursor نسخه‌دار keyset pagination از `task_queue_store.py` به `app/modules/task_runtime/contracts.py` منتقل شد.
- [x] اعتبارسنجی نوع priority و شناسه، نسخهٔ schema، کلیدهای دقیق payload و محدودیت طول cursor در بستهٔ مستقل قرار گرفت.
- [x] نام‌های خصوصی قبلی `_encode_task_cursor` و `_decode_task_cursor` در Host به adapterهای سازگاری متصل شدند؛ ترتیب و قرارداد pagination تغییر نکرد.
- [x] تست round-trip، ورودی null، payload خراب/نسخهٔ ناشناخته و مقادیر نامعتبر به تست‌های مستقل Task Runtime اضافه شد.
- [ ] تست CI این برش پس از آخرین commit باید سبز شود؛ Task Runtime همچنان به دلیل وابستگی صف، persistence، lease/fencing، worker و schema به Host مستقل کامل نیست.

### اصلاح تست‌های معماری پس از جابه‌جایی‌های قبلی

- [x] تست CLI مربوط به Ollama context اکنون منبع واقعی را در بستهٔ `llm_runtime` بررسی می‌کند، نه shim قدیمی.
- [x] تست مالکیت run-log safety و بررسی importهای قرارداد Autonomous Engineering اکنون فایل‌های داخل بستهٔ مستقل را بررسی می‌کنند.
- [ ] اجرای مجدد کامل CI برای تأیید رفع سه شکست قبلی.


## اجرای مهاجرت مرحله‌ای — AI Learning evaluation primitives

- [x] منطق مستقل نرمال‌سازی متن فارسی/عربی و ارزیابی پاسخ/بازیابی به `app/modules/ai_learning/evaluation.py` منتقل شد.
- [x] بستهٔ standalone شامل manifest، pyproject، requirements، README و تست‌های رفتاری و نصب ایزوله ایجاد شد؛ وابستگی runtime فقط استاندارد Python است.
- [x] مسیر قدیمی `app/ai_learning/evaluation.py` به alias سازگاری با حفظ هویت module تبدیل شد.
- [x] تست‌های بستهٔ AI Learning به CI اضافه شدند.
- [x] feature gateهای محیطی و تعیین مسیر DB در `app/modules/ai_learning/config.py` مستقل شدند؛ مسیر قدیمی به alias سازگاری تبدیل شد.
- [x] DB مستقل، service دامنه، evaluation، config، pinned HTTP transport و assetهای dashboard/browser extension به بسته منتقل شدند.
- [ ] اتصال Host و آزمون end-to-end نصب/اجرا هنوز باقی‌اند؛ این برش به‌تنهایی استقلال کامل AI Learning را اثبات نمی‌کند.


## اجرای مهاجرت مرحله‌ای — Programming task contracts

- [x] قرارداد نوع task و اعتبارسنجی instruction/context محدودشده به بستهٔ مستقل `app/modules/programming/` منتقل شد.
- [x] حد طول context به‌صورت پارامتر تزریق می‌شود؛ بسته به تنظیمات یا کد Host وابستگی ندارد.
- [x] manifest، pyproject، requirements، README، تست‌های رفتاری و تست نصب ایزوله اضافه شدند.
- [x] handler قدیمی فقط تنظیم Host را می‌خواند و اعتبارسنجی را به بستهٔ مستقل واگذار می‌کند؛ رفتار تنظیم‌شده حفظ شد.
- [x] تست‌های standalone Programming به CI اضافه شدند.
- [ ] handler مدل، task queue/worker، checkpoint، route و UI هنوز منتقل نشده‌اند؛ کل Programming مستقل کامل نیست.


## اجرای مهاجرت مرحله‌ای — Experience source URL primitives

- [x] اعتبارسنجی و canonicalization آدرس HTTPS ذخیره‌شده به بستهٔ مستقل `app/modules/experience/` منتقل شد.
- [x] محدودیت طول، منع scheme غیر HTTPS، منع credential، بررسی port و حذف fragment حفظ شد؛ هیچ عملیات شبکه‌ای به این primitive اضافه نشده است.
- [x] تست‌های رفتاری و نصب ایزوله، manifest، pyproject، requirements و README داخل بسته قرار گرفتند.
- [x] مصرف‌کنندهٔ قدیمی `experience_source_checks` از primitive مستقل استفاده می‌کند و API داخلی قدیمی حفظ شده است.
- [x] تست‌های standalone Experience به CI اضافه شدند.
- [x] persistence، retrieval، feedback، consent، source revalidation و service lifecycle به بستهٔ Experience منتقل شدند.
- [x] API routes، task handler، UI assets و Host wiring در برش‌های بعدی به خود بسته منتقل شدند؛ Host فقط providerهای Task Runtime، Sandbox، LLM و Knowledge را تزریق می‌کند.
- [ ] CI کامل و آزمون‌های یکپارچهٔ Linux/Windows باید سبز شوند؛ تا آن زمان Experience هنوز `standalone = false` می‌ماند.


## الزام جدید — پایگاه دادهٔ مستقل برای تمام ماژول‌ها

- [x] قرارداد معماری به‌روزرسانی شد: هر ماژول مالک DB path، اتصال، schema، migration history، repository، backup/restore و تست‌های DB خود است؛ استفاده از `app.db` یا کد ماژول Storage به‌عنوان shared library ممنوع است.
- [x] DB اختصاصی AI Learning که قبلاً در `app/ai_learning/db.py` بود، به `app/modules/ai_learning/infrastructure/database/store.py` منتقل شد؛ مسیر قدیمی shim سازگاری است.
- [x] مسیر دیتابیس AI Learning با `AI_LEARNING_DB_PATH` مستقل است؛ migrationهای checksummed و fail-closed برای schema ناشناخته حفظ شدند و تست‌های lifecycle/isolated schema افزوده شدند.
- [ ] دیتابیس‌های اختصاصی سایر ماژول‌ها هنوز باید ایجاد/منتقل شوند. تا زمانی که هر ماژول DB و repository خودش را در تست نصب ایزوله اثبات نکند، معیار استقلال DB آن کامل نیست.


## اجرای مهاجرت مرحله‌ای — Self Improvement database

- [x] جداول proposal و event به دیتابیس مستقل Self Improvement منتقل شدند؛ schema شامل static-check provenance و eventهای مربوط است.
- [x] migrationهای ۱۲ و ۱۳ در `LEARNING_MIGRATIONS` به نسخه‌های no-op مالکیت‌محور تبدیل شدند تا جدول‌های Self Improvement دیگر در دیتابیس مشترک Learning ساخته نشوند.
- [x] مسیر DB مستقل با `SELF_IMPROVEMENT_DB_PATH`، migration checksum، transaction و fail-closed برای schema ناشناخته پیاده‌سازی شد.
- [x] مصرف‌کنندهٔ Host برای initialize و transaction به DB اختصاصی Self Improvement متصل شد؛ تست‌های دامنه به مسیر DB مستقل تغییر کردند.
- [x] تست‌های نصب/رفتار DB به CI اضافه شدند.
- [x] repository مستقل proposal شامل create/read/list، immutable event history و compare-and-swap state transition به بسته منتقل شد؛ Host دیگر مستقیماً connection/SQL دیتابیس این ماژول را اجرا نمی‌کند.
- [x] orchestration proposal، Git worktree validation و GitHub review/rollback PR داخل `service.py` منتقل شدند؛ Host فقط Sandbox consent/execution ports را تزریق می‌کند.
- [ ] اجرای تست نصب ایزولهٔ service و CI کامل باید سبز شود؛ UI shell عمومی در Host می‌ماند و جزء اختصاصی Self Improvement نیست.


## نقشهٔ مالکیت دیتابیس‌ها و جداسازی schema

| ماژول | دیتابیس مقصد مستقل | محل/مسیر تنظیمات مقصد | وضعیت واقعی در این شاخه |
|---|---|---|---|
| AI Learning | `ai_learning.sqlite3` | `AI_LEARNING_DB_PATH` | [x] DB اختصاصی با ۷ migration checksummed، service دامنه، pinned network transport، config/evaluation، browser worker، routes و dashboard/browser-extension assets داخل بسته منتقل شدند؛ [ ] CI سبز و wiring کامل Host هنوز باید تأیید شوند. |
| Self Improvement | `self_improvement.sqlite3` | `SELF_IMPROVEMENT_DB_PATH` | [x] proposal orchestration، Git/GitHub workflows، repository، immutable events، compare-and-swap lifecycle، governance، private DB و API route factory در بسته؛ Sandbox فقط از ports تزریقی Host؛ [ ] تست نصب ایزوله service و CI نهایی. |
| Chat | `chat.sqlite3` و audit جداگانه | `CHAT_MODULE_DB_PATH` / `CHAT_MODULE_AUDIT_DB_PATH` | [x] conversation/audit schema و API routes در بستهٔ Chat هستند؛ task fencing از protocol تزریقی استفاده می‌کند و دیگر `ATTACH` ندارد؛ [ ] UI/assets و Host bootstrap باقی‌اند. |
| Cloud Resources | `cloud_resources.sqlite3` | `CLOUD_RESOURCES_DB_PATH` | [x] هر ۱۰ migration و پنج جدول دامنه‌ای در بسته؛ repository مالک freshness transition، review مبتنی بر content hash و selection-plan persistence؛ task mutation با `TaskContext.mutation_guard` و reconciliation با Task Manager API انجام می‌شود و دیگر Learning connection یا `ATTACH` ندارد؛ [ ] discovery orchestration و Cloud Quota/Host composition باقی است؛ manifest عمداً `standalone = false` است. |
| Learning | `learning.sqlite3` | `LEARNING_MODULE_DB_PATH` | [x] adapter اختصاصی، rubric و semantic-review repository با migration مستقل اضافه شدند؛ [ ] سایر schema و repositoryهای دامنه هنوز در DB مشترک Learning/Host هستند. |
| Knowledge | `knowledge.sqlite3` | `KNOWLEDGE_DB_PATH` | [x] source index/FTS5، freshness، factual claims/evidence/tests/revisions/reviews در ۳ migration و ۱۴ object دامنه‌ای؛ تمام انتقال‌های legacy از Learning به versioned JSON exports منتقل شدند؛ Knowledge هیچ Learning DB را باز/attach نمی‌کند؛ package و route tests از import مستقل استفاده می‌کنند؛ `standalone = true`. |
| Experience | `experience.sqlite3` | `EXPERIENCE_DB_PATH` | [x] records/version history، consent/audit، feedback، source checks، embedding cache، task handlers، API routes و UI assets در بسته با ۷ migration؛ تمام انتقال‌های legacy به JSON export نسخه‌دار مستقل تبدیل شدند و هیچ DB متعلق به Settings/Learning باز نمی‌شود؛ package tests از import مستقل استفاده می‌کنند؛ `standalone = true`. |
| Task Runtime | `task_runtime.sqlite3` | `TASK_RUNTIME_DB_PATH` | [x] schema queue/events، repository، lease/fencing، worker، legacy importer، generic task API و `TaskContext.mutation_guard` با ports تزریقی در بسته‌اند؛ [ ] Host worker و writer/readerهای Python/PowerShell/C#/POSIX هنوز کامل cutover نشده‌اند؛ Host compatibility worker فعلاً guard را روی Learning DB legacy نگه می‌دارد. |
| Sandbox | `sandbox.sqlite3` | `SANDBOX_DB_PATH` | [x] runner، consent/audit persistence، task handler، HTTP route factory و scheduler cleanup دوره‌ای در بسته هستند؛ TaskContext، terminal-task IDs، queue و optional Learning practical adapter از قراردادهای تزریقی/HTTP استفاده می‌کنند؛ Host فقط lifecycle را در embedded mode start/stop می‌کند؛ UI اختصاصی وجود ندارد. |
| Research | `research.sqlite3` | `RESEARCH_DB_PATH` | [x] source acquisition ایمن، planner، task contract، resumable plan runner، تاریخچهٔ خصوصی plan-run و HTTP route factory با conversation/task/auth ports تزریقی در بسته هستند؛ Host فقط model/answer/checkpoint/task composition را انجام می‌دهد. |
| Autonomous Engineering | `autonomous_engineering.sqlite3` | `AUTONOMOUS_ENGINEERING_DB_PATH` | [x] adapter اختصاصی و تست migration اضافه شد؛ [ ] state/checkpoint/ownership هنوز در Host و فایل‌های runtime پراکنده‌اند. |
| Programming | `programming.sqlite3` | `PROGRAMMING_DB_PATH` | [x] API route factory با queue/validation/auth ports تزریقی، orchestration، schema checksummed و repository تاریخچهٔ redacted منتقل شده؛ تست نصب مستقل، API و DB اضافه شده است؛ Host فقط composition و model/task adapter را نگه می‌دارد. |
| LLM Runtime | `llm_runtime.sqlite3` | `LLM_RUNTIME_DB_PATH` | [x] model usage telemetry و cost/energy estimator مستقل منتقل شدند؛ [ ] Ollama lifecycle، model registry و سایر stateهای runtime هنوز از Host جدا نشده‌اند. |
| Cloud Quota | `cloud_quota.sqlite3` | `CLOUD_QUOTA_DB_PATH` | [x] Kaggle و OCI consent، audit events و quota snapshots/limits به `provider_store.py` و migrationهای اختصاصی منتقل شدند؛ Host فقط API عمومی package را مصرف می‌کند؛ [ ] تأیید CI و ممیزی سایر قابلیت‌های Cloud Quota باقی است. |
| Quality | `quality.sqlite3` | `QUALITY_DB_PATH` | [x] dataset، lexical/lesson diagnostics، runner و تاریخچهٔ redacted benchmark در DB خصوصی هستند؛ کتابخانه عمداً API/UI ندارد و Host فقط inference/audit را تزریق می‌کند. |
| Platform Adapters | `platform_adapters.sqlite3` | `PLATFORM_ADAPTERS_DB_PATH` | [x] adapter دیتابیس اختصاصی و تست ایجاد مستقل دارد؛ قابلیت‌های سخت‌افزار/PowerShell stateless هستند و به جدول دامنه‌ای نیاز ندارند. |
| Storage | `storage.sqlite3` | `STORAGE_DB_PATH` | [x] migration primitives، backup/restore engine و API factory با package مستقل و portهای تزریقی داخل بسته هستند؛ تست نصب ایزوله اکنون DB خصوصی را هم ایجاد/مهاجرت/خواندن‌نوشتن می‌کند؛ [ ] schemaهای Settings/Learning/Cloud، health، Host cutover و CI باقی‌اند. |

**قاعدهٔ مهم:** نام مسیرهای مقصد برای ماژول‌هایی که هنوز مهاجرت DB آن‌ها انجام نشده، قرارداد مقصد است و به معنی وجود implementation فعلی نیست. هیچ ماژولی حق ندارد DB دیگری را با `ATTACH`, foreign key بین فایل‌ها یا repository مشترک مصرف کند. در زمان انتقال، schema هر دامنه باید به DB مالک خودش منتقل شود؛ schema مشترک Learning باید به migrationهای مستقل Learning، Knowledge، Experience، Task Runtime، Research، Chat و Self Improvement تفکیک شود.


### Chat database and task-fencing isolation progress

- [x] Conversation/message/feedback persistence uses the Chat-owned conversation database; research audit uses its separate checksummed Chat audit database.
- [x] Removed the cross-database `ATTACH DATABASE` path from assistant-message writes. Lease validation now uses the injected task-context protocol without opening or joining the Task Runtime database.
- [x] Removed obsolete Learning database path/connection ports from Chat storage; the Host adapter no longer injects Settings or Learning database connections.
- [x] Added a standalone regression test proving task fencing is called through the protocol and does not require a database connection argument.
- [x] Chat candidate staging now crosses a versioned immutable `CandidateStagingEvent` v1 contract; the Host owns the adapter that translates the event into Learning's API. Chat has no Learning import or database access.
- [x] Conversation-store schema now has its own checksummed transactional migration history; only the exact known legacy schema is adopted after table/column/foreign-key and SQLite integrity validation, while unknown schemas and checksum tampering fail closed.
- [ ] Backup/restore lifecycle and end-to-end migration/host cutover still require independent verification.
- [x] Conversation CRUD and message-feedback HTTP endpoints moved from `app/main.py` into the module-owned optional FastAPI router; Host only mounts the router.
- [x] Chat has no module-specific UI; the shared conversation shell remains Host-owned. The copied package installs without Host and independently initializes both private databases; optional candidate staging/task fencing are injected protocols. Chat is `standalone = true`.


## وضعیت زیرساخت دیتابیس مستقل — مرحلهٔ پایه

- [x] برای Autonomous Engineering، AI Learning، Chat، Cloud Quota، Cloud Resources، Experience، Knowledge، Learning، LLM Runtime، Platform Adapters، Programming، Quality، Research، Sandbox، Self Improvement، Task Runtime و Storage، adapter دیتابیس SQLite اختصاصی، env path یکتا، تراکنش، migration history، checksum و fail-closed برای schema ناشناخته ایجاد شد.
- [x] AI Learning، Chat، Cloud Quota، Experience، Knowledge، Quality، Research، Sandbox، Self Improvement و Task Runtime علاوه بر adapter، schema دامنه‌ای و migrationهای مخصوص خود را دارند؛ Learning/LLM Runtime/Storage نیز persistence اختصاصی محدود دارند.
- [x] مسیرهای `ATTACH DATABASE` از Chat و Cloud Resources حذف شدند؛ task ownership با connection مستقل Host و بدون join دو فایل SQLite بررسی می‌شود. انتقال خود Task Runtime به دیتابیس خصوصی هنوز باقی است.
- [ ] در ۵ ماژول دارای `standalone = false`، انتقال عمودی schema/repository، Host cutover یا اثبات استقلال هنوز کامل نیست؛ ایجاد adapter به‌تنهایی به معنی انتقال داده و منطق persistence نیست.
- [x] تست نصب مستقل هر ۱۷ ماژول و تست دیتابیس AI Learning در PR matrix موفق شدند؛ تست کامل Linux و Docker Sandbox نیز موفق شدند.

### Cloud Quota — انتقال مالکیت persistence مربوط به Kaggle

- [x] repository مستقل `app/modules/cloud_quota/provider_store.py` برای رضایت Kaggle، رویدادهای audit و quota snapshots اضافه شد.
- [x] schema با migration checksummed داخل دیتابیس مستقل `CLOUD_QUOTA_DB_PATH` ایجاد می‌شود؛ اتصال یا repository از Cloud Resources/Storage مصرف نمی‌شود.
- [x] orchestration و repositoryهای Cloud Resources به بستهٔ مستقل منتقل شدند؛ `app/cloud_resources.py` اکنون فقط compatibility alias است.
- [x] routeهای Kaggle/OCI در `app/modules/cloud_quota/api/routes.py` قرار گرفتند و Host فقط composition انجام می‌دهد.
- [x] migration شمارهٔ ۹ در Cloud Resources جداول قدیمی Kaggle را پس از حفظ تاریخچهٔ migrationهای قبلی حذف می‌کند؛ مالکیت schema دیگر در DB آن ماژول نیست.
- [x] تست‌های مستقل برای مسیر DB، اعطای رضایت، تغییر هویت CLI، لغو رضایت، پاک‌سازی snapshot و جلوگیری از نوشتن بدون رضایت اضافه شدند.
- [x] تست‌های route میزبان به مسیر DB موقت Cloud Quota متصل شدند.
- [ ] اجرای workflowهای GitHub Actions برای commit فعلی هنوز در صف است و نتیجهٔ سبز هنوز تأیید نشده است.
- [x] OCI consent، audit و limit snapshots نیز با migration شمارهٔ ۲ به دیتابیس مستقل Cloud Quota منتقل شدند؛ migration شمارهٔ ۱۰ جداول قدیمی OCI را از Cloud Resources حذف می‌کند.

- [x] OCI provider consent، audit و service-limit snapshot repository به `app/modules/cloud_quota/provider_store.py` منتقل شد؛ تغییر profile/config/region/compartment هویت رضایت را عوض می‌کند، snapshotهای قبلی را پاک می‌کند و نوشتن با generation قدیمی را رد می‌کند.
- [x] migration شمارهٔ ۱۰ در Cloud Resources جداول OCI قدیمی را حذف می‌کند؛ تاریخچهٔ migrationهای قبلی بدون بازنویسی حفظ شده است.
- [x] تست‌های مستقل Cloud Quota برای OCI grant/revoke، تغییر scope، stale consent generation و منع ذخیره بدون رضایت اضافه شدند.
- [ ] workflowهای GitHub Actions باید برای آخرین commit به نتیجه برسند؛ تست‌ها هنوز سبز اعلام نشده‌اند.

### Knowledge — انتقال source index به دیتابیس مستقل

- [x] `app/modules/knowledge/source_index.py` مالک ingest، chunking، search، source metadata و FTS5 شد.
- [x] transport مستقل DNS-pinned HTTPS در `app/modules/knowledge/pinned_http.py` قرار گرفت؛ هیچ import داخلی از Research یا Host وجود ندارد.
- [x] `KNOWLEDGE_DB_PATH` و migration checksummed اختصاصی برای `knowledge_sources`، `knowledge_chunks` و `knowledge_chunks_fts` استفاده می‌شود.
- [x] مسیر قدیمی `app/knowledge_base.py` به compatibility alias تبدیل شد؛ routeها API قبلی را حفظ می‌کنند.
- [x] Learning migration شمارهٔ ۴۹ جداول source index را از DB قدیمی حذف می‌کند.
- [x] برای schemaهای قدیمی، انتقال داده از دو connection مستقل انجام می‌شود؛ source/chunk counts، FTS و integrity بررسی می‌شوند و backup قبلی حفظ می‌شود.
- [x] تست‌های قدیمی و standalone به دیتابیس مستقل Knowledge هدایت شدند؛ fixture مهاجرت legacy نیز انتقال داده را بررسی می‌کند.
- [ ] اجرای CI روی آخرین commit و تأیید تست‌های Windows/Linux هنوز لازم است.
- [ ] جداول legacy factual در Learning برای rollback نگه داشته شده‌اند؛ حذف آن‌ها فقط پس از اثبات CI، تطبیق داده و cutover نهایی در یک migration مستقل انجام می‌شود. semantic assessment review متعلق به Learning است.
- [x] Knowledge migration 3 تمام جداول factual domain، کلیدهای خارجی، indexها و triggerهای lifecycle/revision را در دیتابیس خصوصی تعریف کرد.
- [x] انتقال copy-only و idempotent برای ۱۰ جدول factual با حفظ ID، تطبیق سطر به سطر، بررسی FK و rollback روی تعارض پیاده‌سازی و تست شد؛ دادهٔ Learning تا پایان cutover دست‌نخورده می‌ماند.
- [x] راه‌اندازی Host پس از تکمیل migrationهای Learning، شمارش و انتقال factual domain را انجام می‌دهد و در صورت اختلاف یا schema ناقص fail-closed می‌شود.
- [x] factual API، verification worker، source freshness، chat retrieval و Learning claim writer به repository اختصاصی Knowledge متصل شدند؛ Learning evidence در تراکنش خودش commit می‌شود و سپس به‌صورت مستقل به Knowledge ارجاع داده می‌شود.
- [x] writerهای task-based قفل تراکنش مالکیت Task را از Host می‌گیرند (این قفل فعلاً در DB قدیمی Learning است) و آن را تا پایان تراکنش Knowledge نگه می‌دارند؛ lease/epoch پیش از commit دامنه دوباره بررسی می‌شود و هیچ `ATTACH` یا transaction مشترک SQLite وجود ندارد. انتقال خود Task Runtime به DB اختصاصی هنوز باقی است.
- [x] تست‌های factual و integration برای خواندن/نوشتن دیتابیس خصوصی Knowledge به‌روزرسانی شدند؛ نتیجهٔ CI هنوز معیار تأیید نهایی است.
### LLM Runtime — انتقال model usage telemetry
- [x] محاسبهٔ خالص حافظهٔ مدل و تشخیص VRAM اختصاصی به `memory.py` منتقل شد؛ کشف سخت‌افزار و دریافت بودجهٔ RAM همچنان از مرز Host تزریق می‌شوند و در این primitive هیچ probing وابسته به سیستم‌عامل انجام نمی‌شود.
- [x] تست‌های standalone برای metadata ناقص، تخمین KV cache با سقف محافظه‌کارانه و عدم دوباره‌شماری حافظهٔ اشتراکی GPU اضافه شدند؛ اجرای تست‌ها به مرحلهٔ آزمون نهایی موکول است.
- [x] transport محدودشدهٔ HTTP/JSON به `app/modules/llm_runtime/transport.py` منتقل شد؛ proxy محیطی و redirect غیرفعال‌اند، پاسخ سقف اندازه دارد و خطاها retry classification مستقل دارند.
- [x] قفل inference و resource guard از Host به‌صورت dependency injection دریافت می‌شوند؛ هیچ import از Host یا ماژول دیگر در transport وجود ندارد.
- [x] orchestration کامل Ollama/OpenAI-compatible شامل health، model inventory/metadata، chat، embeddings، provider selection و runtime diagnostics به `app/modules/llm_runtime/ollama.py` منتقل شد؛ `app/ollama.py` اکنون compatibility shim و `app/host/adapters/ollama.py` مسئول تزریق settings/hardware/telemetry است.
- [x] تست‌های قراردادی transport و provider-port در CI مستقل و تست‌های Ollama context/model metadata در CI اصلی موفق شدند.
- [x] سیاست‌های اعتبارسنجی URL برای Ollama و OpenAI-compatible به `app/modules/llm_runtime/urls.py` منتقل شدند؛ wrapper میزبان در `app/ollama.py` API و نوع خطای قبلی را حفظ می‌کند.
- [x] تست‌های standalone برای loopback، HTTPS، localhost normalization، URLهای مبهم و رد endpoint ناامن اضافه شدند؛ تست نصب بسته نیز import و اجرای این APIها را بدون Host بررسی می‌کند.

- [x] `app/modules/llm_runtime/usage_metrics.py` مالک context-local task correlation، ثبت token/duration metadata و query API شد.
- [x] جدول `model_usage_events` با migration checksummed در دیتابیس مستقل `LLM_RUNTIME_DB_PATH` ایجاد شد؛ `task_id` فقط شناسهٔ correlation است و foreign key بین دیتابیس‌ها ندارد.
- [x] مسیر قدیمی `app/usage_metrics.py` به adapter میزبان تبدیل شد؛ برآورد هزینه با تنظیمات فعلی Host محاسبه و به‌صورت مقدار اختیاری به ماژول تزریق می‌شود.
- [x] `learning_capabilities.py` داده‌های task را از Learning و telemetry را از API مستقل LLM Runtime می‌خواند؛ join یا ATTACH بین دیتابیس‌ها انجام نمی‌شود.
- [x] migration شمارهٔ ۵۰ جدول telemetry را از Learning DB حذف می‌کند؛ برای دیتابیس‌های نسخه‌دار، رکوردها پیش از حذف با connectionهای مستقل منتقل و تطبیق داده می‌شوند.
- [x] تست‌های standalone و میزبان برای task correlation، عدم ذخیرهٔ prompt، عدم FK بین ماژولی و انتقال داده اضافه شدند.
- [x] model cost/energy estimation و اعتبارسنجی rate profile به `cost_estimation.py` منتقل شد؛ `learning_cost_manager.py` اکنون estimator عمومی LLM Runtime را مصرف می‌کند و telemetry adapter به Learning cost manager وابسته نیست.
- [ ] نتیجهٔ CI برای آخرین commit هنوز تأیید نشده است.
- [ ] model lifecycle، registry، process control، routes و UI هنوز باقی‌اند؛ provider orchestration، hardware/resource guards و transport اکنون در LLM Runtime package هستند.
### Sandbox — انتقال رضایت اجرای کد

- [x] `app/modules/sandbox/consent.py` مالک state رضایت و رویدادهای append-only اعطا/لغو شد.
- [x] consent store از `SANDBOX_DB_PATH` و migration checksummed اختصاصی استفاده می‌کند؛ در خطای storage، `is_enabled()` fail-closed است.
- [x] `app/sandbox_consent.py` به compatibility alias تبدیل شد؛ مصرف‌کنندگان فعلی API قبلی را حفظ می‌کنند.
- [x] Settings migration شمارهٔ ۶ جداول consent را پس از انتقال state فعال و تاریخچهٔ audit از Settings DB حذف می‌کند؛ انتقال بدون `ATTACH` و با دو connection مستقل است.
- [x] تست‌های standalone برای grant/revoke، audit و fail-closed و تست migration نسخه‌دار اضافه شدند.
- [ ] task handlers، Task Ownership، API routes، UI و lifecycleهای میزبان هنوز باید به‌صورت مستقل منتقل شوند.
- [ ] نتیجهٔ CI برای آخرین commit هنوز تأیید نشده است.
### Experience — انتقال رضایت auto-capture

- [x] `app/modules/experience/consent.py` مالک state رضایت opt-in و رویدادهای audit اعطا/لغو شد.
- [x] consent store از `EXPERIENCE_DB_PATH` و migration checksummed اختصاصی استفاده می‌کند؛ در خطای storage، `is_enabled()` fail-closed است.
- [x] `app/experience_capture_consent.py` به compatibility alias تبدیل شد؛ routeها و مصرف‌کنندگان فعلی API قبلی را حفظ می‌کنند.
- [x] Settings migration شمارهٔ ۷ جداول consent قدیمی را حذف می‌کند؛ در صورت وجود رضایت فعال یا audit history، state پیش از حذف با connection مستقل به Experience منتقل می‌شود.
- [x] تست‌های standalone و میزبان برای grant/revoke، audit، fail-closed و migration نسخه‌دار اضافه شدند.
- [x] رکوردها، نسخه‌ها، feedback، source checks و cache بردارها در برش‌های بعدی همین شاخه به دیتابیس مستقل Experience منتقل شدند؛ جزئیات و migrationها در بخش‌های پایین آمده است.
- [ ] task handlers، API/UI و تکمیل integration میزبان هنوز باقی‌اند.
- [ ] نتیجهٔ CI برای آخرین commit هنوز تأیید نشده است.
### Chat — انتقال research audit به دیتابیس مستقل

- [x] `app/modules/chat/database.py` دیتابیس audit مستقل و checksummed با مسیر `CHAT_MODULE_AUDIT_DB_PATH` را مالک شد.
- [x] `app/modules/chat/audit.py` دیگر از Learning connection استفاده نمی‌کند؛ داده‌های hash/provenance/review به دیتابیس Chat نوشته می‌شوند و متن خام پرسش، پاسخ یا excerpt ذخیره نمی‌شود.
- [x] Learning migration شمارهٔ ۵۱ جدول قدیمی `chat_research_runs` را حذف می‌کند؛ رکوردهای موجود پیش از حذف با connection مستقل منتقل و تطبیق داده می‌شوند.
- [x] تست‌های audit به دیتابیس مستقل Chat تغییر کردند و مرز مالکیت Learning DB نیز آزموده می‌شود.
- [ ] conversations، messages و feedback هنوز از Settings DB استفاده می‌کنند؛ انتقال آن‌ها باید همراه طراحی ایمن Task Ownership/Fencing انجام شود تا race یا TOCTOU ایجاد نشود.
- [ ] نتیجهٔ CI برای آخرین commit هنوز تأیید نشده است.
### Cloud Resources — انتقال استخراج candidate مستقل

- [x] URL normalization، تشخیص شواهد compute/free-tier و ساخت candidate record به `app/modules/cloud_resources/candidate_extraction.py` منتقل شد.
- [x] استخراج candidate و طبقه‌بندی/رتبه‌بندی نمایشی منبع فقط دادهٔ document را مصرف می‌کنند و به Host، DB، network fetch یا Cloud Quota وابسته نیست.
- [x] Host APIهای قدیمی را از طریق alias به implementation بسته متصل می‌کند؛ رفتار قبلی حفظ شده است.
- [ ] persistence، discovery orchestration، task handlers و routes/UI هنوز باید منتقل شوند؛ تعامل با Cloud Quota از API عمومی بسته در Host adapter انجام می‌شود.

### Research — انتقال قراردادهای research planner

- [x] `app/modules/research/planner.py` مالک payload validation، bounded plan schema، duplicate detection، JSON parsing و plan generation شد.
- [x] مدل inference از طریق callable تزریقی دریافت می‌شود؛ Research package به Ollama، Chat، Task Runtime یا Host import وابسته نیست.
- [x] `app/research_planner.py` به adapter میزبان برای تزریق Ollama و اجرای task/checkpoint تبدیل شد.
- [x] تست standalone برای validation، parsing، حدود خروجی و inference port اضافه شد.
- [x] اجرای resumable multi-step research plan با checkpoint validation و resume به `app/modules/research/plan_task.py` منتقل شد.
- [ ] checkpoint persistence، research session store، API routes و UI هنوز باید منتقل شوند.

### Research — قرارداد قابل‌حمل اجرای Task

- [x] اعتبارسنجی payload و اجرای جریان Task به `app/modules/research/task_contracts.py` منتقل شد.
- [x] checkpoint، اجرای پاسخ و ذخیرهٔ اختیاری مکالمه از طریق callback تزریق می‌شوند؛ بسته به Task Worker، Ollama، Chat History یا DB میزبان import ندارد.
- [x] adapter میزبان در `app/research_tasks.py` مسئول نگاشت خطاهای Ollama به retry/permanent و تزریق کنترل Task Ownership باقی مانده است.
- [x] تست مستقل برای ورودی نامعتبر، شناسهٔ مکالمه، checkpoint بدون متن خام، تزریق قابلیت‌ها و ذخیرهٔ اختیاری اضافه شد.
- [ ] انتقال source sync/snapshot و task ownership/fencing به قراردادهای مستقل و اثبات نصب/اجرای مستقل کل Research باقی است؛ route factory اکنون داخل بسته است.


### Experience — انتقال تاریخچهٔ بازبینی منابع

- [x] `app/modules/experience/source_checks.py` مالک schema، migration و repository تاریخچهٔ بررسی منبع شد.
- [x] شناسهٔ تجربه در دیتابیس Experience به‌عنوان شناسهٔ خارجی ذخیره می‌شود؛ هیچ foreign key یا join بین دیتابیس‌های Experience و Learning وجود ندارد.
- [x] Host adapter فقط parent lookup و transport امن Research را از طریق callback تزریق می‌کند؛ بستهٔ Experience به Host یا Research import ندارد.
- [x] migration شمارهٔ ۵۲ جدول قدیمی source checks را از Learning DB حذف می‌کند؛ migrationهای قبلی بدون بازنویسی حفظ شده‌اند.
- [x] تست‌های مستقل برای baseline/unchanged/changed، URL مسدود، سقف سه منبع و شناسهٔ نامعتبر اضافه شدند.
- [ ] اجرای CI روی commit جدید و تأیید تست‌های Windows/Linux باقی است.
- [x] تجربه‌ها، نسخه‌ها، feedback و embedding cache به Experience DB مستقل منتقل شدند؛ روابط Knowledge فقط external IDs هستند.
- [x] API routes و UI assets به بسته منتقل شدند؛ [ ] CI و تست‌های میزبان هنوز باید تأیید شوند.


### Experience — انتقال persistence بازخورد

- [x] `app/modules/experience/feedback.py` مالک جدول feedback، migration و queryهای مستقل شد.
- [x] تجربه فقط با status lookup تزریقی از Host اعتبارسنجی می‌شود؛ feedback DB هیچ FK یا اتصال مستقیمی به Learning ندارد.
- [x] migration شمارهٔ ۵۳ جدول legacy بازخورد را از Learning DB حذف می‌کند؛ migrationهای قبلی بازنویسی نشده‌اند.
- [x] تست‌های standalone و تست‌های میزبان برای ثبت، جایگزینی، حذف، شناسه/امتیاز نامعتبر و منع بازخورد برای تجربهٔ تأییدنشده به مسیر دیتابیس مستقل هدایت شدند.
- [ ] CI این تغییر هنوز باید روی Linux و Windows تأیید شود.


### Experience — انتقال cache بردارهای retrieval

- [x] `app/modules/experience/embedding_cache.py` مالک خواندن/نوشتن cache، اعتبارسنجی vectorها، metrics و pruning محدود به ۵۰۰۰ ردیف شد.
- [x] cache در دیتابیس مستقل Experience با شناسهٔ تجربهٔ خارجی ذخیره می‌شود؛ هیچ FK یا join بین Learning و Experience وجود ندارد.
- [x] consent، feedback، source checks و embedding cache از یک migration stream یکتا و ترتیبی در Experience استفاده می‌کنند؛ تداخل شمارهٔ migration بین repositoryهای داخلی رفع شد.
- [x] Learning migration شمارهٔ ۵۴، cache قدیمی را پس از انتقال idempotent و تطبیق داده‌ها از DB Learning حذف می‌کند.
- [x] retrieval adapter و benchmark runner دیگر مستقیماً جدول cache در Learning را نمی‌خوانند؛ فقط API ماژول Experience را مصرف می‌کنند.
- [x] تست‌های standalone برای vector validation، نسخه‌بندی، pruning، عدم FK، انتقال legacy و نصب بسته اضافه شدند.
- [ ] اجرای CI روی آخرین commit و تأیید تست‌های Linux/Windows باقی است.


### Quality — انتقال runner ارزیابی قابل‌حمل

- [x] اجرای benchmark به `app/modules/quality/runner.py` منتقل شد؛ اجرای مستقل به Host، Chat، DB یا Ollama import وابسته نیست.
- [x] تولید پاسخ، lookup ممیزی محرمانه و inventory مدل از طریق callableهای تزریق‌شده دریافت می‌شوند؛ metadata اجرا و hashهای کد ورودی صریح هستند.
- [x] `scripts/run_answer_quality_eval.py` به adapter میزبان برای اتصال Chat audit، Ollama و تنظیمات تبدیل شد؛ دسترسی مستقیم SQL به Learning/Chat حذف شد.
- [x] تست‌های standalone برای source discovery failure، generation failure، redaction و unavailable audit port اضافه شدند؛ نصب بسته نیز runner را import می‌کند.
- [x] deterministic lesson-quality heuristic از `app/learning_quality.py` به `app/modules/quality/learning_quality.py` منتقل شد؛ مسیر قبلی compatibility alias است و API جدید از `answer_quality.evaluate_learning_value` صادر می‌شود.
- [x] `quality_runs` در migration شمارهٔ ۱ دیتابیس خصوصی Quality ایجاد شد؛ repository تاریخچهٔ اجرای benchmark را با حذف prompt و answer خام ذخیره می‌کند و runner از طریق `report_store` اختیاری به آن متصل می‌شود.
- [x] scope مستقل Quality به‌عنوان کتابخانهٔ benchmark/diagnostics تعریف شد؛ package install ایزوله، runner، evaluator، report repository و دیتابیس خصوصی checksummed را بدون Host اجرا می‌کند. نبود UI/API برای این کتابخانه عمدی است؛ Ollama و Chat audit از طریق adapter تزریق می‌شوند.
- [ ] CI روی آخرین commit باید به نتیجهٔ سبز برسد.


### Experience — انتقال کامل persistence دامنه‌ای

- [x] `records.py` مالک CRUD رکوردهای تجربه، snapshotهای immutable، تاریخچهٔ evolution، rollback و جست‌وجوی failureها شد.
- [x] `experience_records` و `experience_versions` در دیتابیس مستقل Experience قرار گرفتند؛ FK فقط بین record و snapshotهای همان دیتابیس است.
- [x] `related_knowledge_id`، `related_consensus_id` و `originating_knowledge_id` شناسه‌های خارجی باقی ماندند و هیچ FK یا join بین دیتابیس‌های ماژول‌ها ایجاد نشد.
- [x] adapter میزبان `app/experience.py` فقط LLM/Knowledge integration و compatibility API را نگه می‌دارد؛ SQL مربوط به Experience از آن حذف شد.
- [x] `learning_candidate_experiences.py`، `learning_capabilities.py`، retrieval، routes و test callers از API مالک Experience استفاده می‌کنند؛ SQL مستقیم روی جداول قدیمی Learning حذف شد.
- [x] برای mutationهای کنترل‌شده، Host یک task-ownership context manager تزریق می‌کند که transaction/lock مالکیت Task را در تمام مدت تراکنش Experience نگه می‌دارد و پیش و پس از mutation epoch/expiry را دوباره بررسی می‌کند؛ ماژول Experience هیچ import مستقیمی از Task Runtime ندارد.
- [x] Learning migrationهای ۵۵ و ۵۶ پس از انتقال idempotent رکوردها و snapshotها، جداول قدیمی را حذف می‌کنند؛ مسیر مهاجرت legacy نیز مستقیماً به Experience انتقال می‌دهد.
- [x] تست‌های CRUD، version history، rollback، stale fencing rollback، import legacy و انتقال یکپارچهٔ پنج مجموعه‌داده اضافه شدند.
- [ ] اجرای CI روی آخرین commit و تأیید کامل Linux/Windows باقی است.


### Knowledge — انتقال قرارداد بازبینی معنایی factual

- [x] rubric قطعی، استخراج نسخه از URL، سازگاری نسخه‌ها، اعتبارسنجی پاسخ و adjudication به `app/modules/knowledge/semantic_review.py` منتقل شد.
- [x] دریافت تنظیمات، هویت مدل و inference از طریق callback تزریق می‌شوند؛ package به Ollama، Host یا LLM Runtime import وابسته نیست.
- [x] `app/factual_semantic_review.py` به adapter میزبان تبدیل شد و API قبلی برای taskها و تست‌ها را حفظ می‌کند.
- [x] تست‌های standalone برای fail-closed rubric، version matching، تزریق model ports و رد هویت مدل بدون digest اضافه شدند.
- [x] test task handler، API routes و UI assets متعلق به Experience در بستهٔ Experience قرار دارند؛ Knowledge مالک مستقل factual claim/evidence در برش بعدی همین inventory است.

### Knowledge — انتقال تاریخچهٔ بازبینی freshness منابع factual

- [x] `app/modules/knowledge/source_checks.py` مالک policy، ثبت history و queryهای revalidation شد؛ claim lookup، lifecycle transition و transport فقط از طریق callback تزریق می‌شوند.
- [x] `knowledge_source_revalidation_history` در migration شمارهٔ ۲ دیتابیس مستقل Knowledge ایجاد می‌شود؛ `knowledge_id` شناسهٔ خارجی است و هیچ FK بین Knowledge و Learning وجود ندارد.
- [x] migration شمارهٔ ۵۷ Learning، تاریخچهٔ قدیمی را با دو connection مستقل منتقل می‌کند، تعداد ردیف‌ها را اعتبارسنجی می‌کند و سپس جدول قدیمی را حذف می‌کند.
- [x] adapter میزبان `app/factual_source_checks.py` API قبلی را حفظ می‌کند و هیچ SQL مستقیمی برای تاریخچهٔ revalidation در Learning اجرا نمی‌کند.
- [x] تست‌های standalone برای baseline/unchanged/changed، URL مسدود، سقف سه منبع، خطای storage و نصب package اضافه شدند.
- [x] factual claim/evidence/test/revision/relation schema و repository در migration شمارهٔ ۳ دیتابیس خصوصی Knowledge ایجاد شدند؛ انتقال copy-only و idempotent ده جدول با حفظ ID، تطبیق سطرها و FK check پیاده‌سازی شد.
- [x] factual API، verification worker، source freshness، chat retrieval و Learning claim writer به repository Knowledge cut over شدند؛ startup پس از migrationهای Learning دادهٔ legacy را منتقل می‌کند و جداول قدیمی را فعلاً برای rollback نگه می‌دارد.
- [x] semantic reviewer نیز منطق و persistence خود را در Knowledge دارد؛ Host فقط model/config/task ports را تزریق می‌کند.
- [ ] CI روی commit نهایی و تست‌های Windows/Linux باید سبز شود؛ حذف جداول factual legacy از Learning فقط در migration مستقل پس از اثبات parity انجام خواهد شد.

### Autonomous Engineering — انتقال projectionهای readiness و GitHub PR preflight

- [x] منطق ساخت payload وضعیت و readiness به `app/modules/autonomous_engineering/readiness.py` منتقل شد؛ تمام ورودی‌های probe و تشخیص variant از طریق پارامتر تزریق می‌شوند و هیچ I/O در این بخش انجام نمی‌شود.
- [x] `app/autonomous_engineering_readiness.py` به compatibility alias تبدیل شد؛ orchestrator میزبان API قبلی را حفظ می‌کند.
- [x] منطق بررسی PRهای تحت مالکیت Controller به `app/modules/autonomous_engineering/pr_preflight.py` منتقل شد؛ اجرای فرمان از طریق callable تزریق می‌شود و خطاهای مستقل `PreflightError` دارند.
- [x] adapter میزبان خطاهای portable را به `HTTPException` نگاشت می‌کند؛ بستهٔ مستقل به FastAPI وابسته نیست.
- [x] تست‌های standalone برای readiness fail-closed، PRهای مجاز و پاسخ GitHub نامعتبر اضافه شدند؛ تست نصب ایزوله APIهای جدید را import می‌کند.
- [ ] Task ownership/fencing، checkpoint/state broker، runner، GitHub/Codex adapters، persistence دامنه‌ای، API/UI و انتقال فایل‌های اختصاصی باقی‌مانده هنوز انجام نشده‌اند؛ استقلال کامل Autonomous Engineering تأیید نمی‌شود.

### Autonomous Engineering — انتقال قرارداد مالکیت Task و Fencing

- [x] پیاده‌سازی مستقل schema مالکیت Task، اعتبارسنجی رکوردهای v1/v2، digest محتوا، claim/reclaim، lease expiry و fencing epoch به `app/modules/autonomous_engineering/task_owner.py` منتقل شد.
- [x] پیاده‌سازی فقط به کتابخانهٔ استاندارد Python وابسته است؛ هیچ import از Host، Platform یا ماژول دیگر ندارد.
- [x] مسیر قبلی `app/autonomous_engineering_task_owner.py` به compatibility alias تبدیل شد تا مصرف‌کنندگان فعلی و ابزارهای عملیاتی بدون تغییر قرارداد کار کنند.
- [x] تست‌های standalone برای claim، digest، lease و سقف epoch اضافه شدند؛ تست نصب ایزوله API مالکیت را import می‌کند.
- [ ] lifecycle و storage قفل‌ها، checkpoint/broker، process runner، task routes و migration state هنوز در Host هستند؛ این انتقال به‌تنهایی استقلال کامل Task Ownership یا Autonomous Engineering را اثبات نمی‌کند.

## اصلاح وضعیت ادعای استقلال در Manifestها

- [x] Manifest ماژول‌های Autonomous Engineering، Cloud Resources، Knowledge، Learning، LLM Runtime، Self Improvement، Storage و Task Runtime به `standalone = false` باقی ماند؛ انتقال‌های legacy Experience به export/import نسخه‌دار بیرونی تبدیل شد و بسته مستقل اعلام شد.
- [x] Autonomous Engineering و Task Runtime نیز به‌درستی `standalone = false` باقی ماندند؛ AI Learning با بسته‌بندی service/routes/UI/assets، دیتابیس مستقل و تزریق providerها به‌عنوان بستهٔ قابل‌انتقال `standalone = true` شد.
- [x] Platform Adapters به‌عنوان بستهٔ leaf مستقل برای سخت‌افزار و PowerShell تعریف شد؛ تنظیمات سراسری Host و usage telemetry متعلق به LLM Runtime هستند و در API این بسته تزریق می‌شوند. تست نصب ایزوله اکنون import و ایجاد دیتابیس خصوصی آن را نیز بررسی می‌کند.
- [x] طبق Manifest فعلی ۱۰ بسته `standalone = true` هستند: AI Learning، Chat، Cloud Quota، Experience، Knowledge، Platform Adapters، Programming، Quality، Research و Sandbox. این بسته‌ها API و دیتابیس خصوصی یا persistence متناسب با scope خود دارند و تست نصب ایزوله برایشان تعریف شده است. استقلال آن‌ها همچنان باید در CI و آزمون‌های مصرف‌کننده تأیید شود.
- [ ] هفت ماژول دارای `standalone = false` هنوز به انتقال عمودی کامل، حذف وابستگی‌های Host/ماژول‌های دیگر و آزمون نصب/اجرا در پروژهٔ خالی نیاز دارند؛ مقدار Manifest به‌تنهایی معیار پذیرش نهایی نیست.

### Autonomous Engineering — تکمیل برش‌های مستقل run history و lifecycle

- [x] ساخت payload گزارش لاگ اجرا به `run_logs.py` منتقل شد؛ sanitization و failure summary از طریق callback تزریق می‌شوند.
- [x] اعتبارسنجی workflow run، cache محدود diagnostics و نرمال‌سازی گزارش خطا به `run_history.py` منتقل شد؛ transport و خواندن diagnostics از طریق callback تزریق می‌شوند.
- [x] خطاهای portable در `RunHistoryError` تعریف شده‌اند و Host adapter آن‌ها را به HTTPException نگاشت می‌کند.
- [x] قفل cross-platform و lifecycle آرشیو/بازیابی Task در بستهٔ مهندسی قرار گرفته‌اند؛ تست standalone برای round-trip archive/restore اضافه شده است.
- [x] تست نصب ایزوله APIهای lifecycle، lock، run history و run logs را بررسی می‌کند.
- [ ] اجرای CI روی آخرین commit هنوز در صف است؛ تست‌ها تا دریافت نتیجه سبز تأییدشده محسوب نمی‌شوند.
- [ ] broker و state-directory policy، checkpoint، process runner، GitHub/Codex execution adapters، domain persistence، orchestration، routes/UI و scripts اختصاصی همچنان خارج از بسته‌اند.


## AI Learning — انتقال service دامنه و transport شبکه

- [x] service دامنه شامل چرخهٔ course/topic/lesson/run، نسخه‌های محتوا، بازیابی و جست‌وجو به `app/modules/ai_learning/service.py` منتقل شد.
- [x] وابستگی‌های settings و embedding از طریق `configure_runtime` تزریق می‌شوند؛ ماژول دیگر `app.db` یا `app.ollama` را import نمی‌کند.
- [x] transport شبکهٔ pinned HTTP/HTTPS به `app/modules/ai_learning/network.py` منتقل شد؛ `app/pinned_http.py` و `app/ai_learning/service.py` فقط compatibility adapters هستند.
- [x] تست نصب ایزوله برای import سرویس افزوده شد؛ نتیجهٔ CI مربوط به commit جدید هنوز باید بررسی شود.
- [x] browser automation و managed Chromium runtime به بسته منتقل شدند.
- [x] FastAPI routes و dashboard UI به بسته منتقل شدند؛ Host shims فقط loopback security را تزریق می‌کنند.
- [x] bounded chat-context retrieval و query tracing به integration.py منتقل شدند.
- [ ] اتصال Host و آزمون end-to-end باید تأیید شوند.


### Experience — انتقال retrieval و service orchestration

- [x] `app/modules/experience/retrieval.py` مالک hybrid lexical/vector retrieval، feedback-aware reranking و cache metrics شد.
- [x] settings و embedding provider از طریق `configure_runtime` تزریق می‌شوند؛ fallback واژگانی بدون provider حفظ شده است.
- [x] `app/modules/experience/service.py` مالک hypothesis proposal، record lifecycle، versioning، rollback و retrieval entry points شد.
- [x] Task mutation guard و retained-knowledge lookup به‌صورت port تزریق می‌شوند؛ Host shim فقط پیاده‌سازی فعلی این portها را فراهم می‌کند.
- [x] `app/experience.py` و `app/experience_retrieval.py` به compatibility adapters تبدیل شدند.
- [x] اتصال obsolete `learning_connection` که دیگر در Experience package مصرف نمی‌شد از Host adapter حذف شد؛ Task ownership همچنان از guard تزریقی Host استفاده می‌کند.
- [ ] package install، تست‌های میزبان و CI روی آخرین commit باید سبز شوند؛ تا آن زمان `standalone=false` باقی می‌ماند.


### Task Runtime — طراحی جداسازی lease و fencing

- [x] طرح انتقال queue/events/lease/checkpoints به دیتابیس مستقل بدون ATTACH و transaction مشترک در docs/architecture/TASK_RUNTIME_FENCING_DESIGN.fa.md ثبت شد.
- [x] قرارداد mutation guard مشترک، قفل cross-process، ترتیب claim/reclaim و رفتار crash/expiry مشخص شد.
- [x] دیتابیس خصوصی Task Runtime با migration شمارهٔ ۱، checksum، queue، event history، triggerها، indexها، lease epoch و dedupe key داخل `app/modules/task_runtime/` ایجاد شد؛ هیچ ATTACH یا FK بین دیتابیس‌ها ندارد.
- [x] repositoryهای queue، event، lease/fencing، checkpoint، completion و task controls به بسته منتقل شدند و از connection factory دیتابیس خود ماژول استفاده می‌کنند؛ API مستقل در `manager.py` ارائه شد.
- [x] worker allow-listed و TaskContext به `worker.py` منتقل شدند؛ queue API و usage capture از طریق port تزریق می‌شوند و هیچ import از Host، Learning یا Usage Metrics ندارند.
- [x] قفل cross-process مستقل با POSIX `flock` و Windows byte-range lock، رد symlink/reparse point و decorator همگام‌سازی برای mutationهای queue/lease/control اضافه شد.
- [x] `mutation_guard` برای اعتبارسنجی owner، expiry، epoch، task type و payload دقیق و نگه‌داشتن قفل تا پایان mutation دامنه اضافه شد؛ assertion نهایی باید داخل transaction دامنه و پیش از commit اجرا شود.
- [x] تست‌های schema، fail-closed برای schema ناشناخته، event trigger و smoke test نصب بسته بدون Host اضافه شدند.
- [x] importer یک‌بارهٔ idempotent و non-destructive برای انتقال task/event با ID، timestamp، checkpoint و lease epoch حفظ‌شده اضافه شد؛ از دو connection جداگانه استفاده می‌کند و هیچ ATTACH یا حذف منبعی ندارد.
- [ ] مسیرهای Host هنوز به پیاده‌سازی جدید متصل نشده‌اند؛ تا تکمیل writer/reader wiring، importer یک‌باره و مقایسهٔ رکوردها، DB قدیمی Learning منبع فعال باقی می‌ماند.
- [ ] mutation guard با قفل cross-process مشترک باید قبل از تغییر مسیرهای mutation پیاده‌سازی و به تمام writerها تزریق شود.
- [ ] تمام writerهای Python، PowerShell، C# و POSIX باید به قرارداد guard منتقل شوند.
- [ ] تست‌های واقعی expiry، stale owner، crash/restart و recovery روی Windows میزبان و POSIX باید سبز شوند؛ `standalone=false` باقی می‌ماند.


### Experience — انتقال controlled test task handler

- [x] validate_test_harness، بررسی live source evidence و orchestration اجرای تست به app/modules/experience/task_handlers.py منتقل شدند.
- [x] sandbox handler، consent، source fetch و Experience service از طریق configure_task_runtime تزریق می‌شوند؛ ماژول هیچ import مستقیمی از Host یا Sandbox ندارد.
- [x] app/experience_tasks.py به Host adapter برای wiring این portها تبدیل شد.
- [x] تست نصب ایزوله برای import task_handlers و رفتار fail-closed بدون provider اضافه شد.
- [ ] تست‌های میزبان و CI روی آخرین commit باید سبز شوند؛ standalone همچنان false است.


### Experience — انتقال API routes

- [x] API contracts و endpoints تجربه‌ها به app/modules/experience/routes.py منتقل شدند.
- [x] task queue، sandbox consent و task handler از طریق configure_routes تزریق می‌شوند.
- [x] app/experience_routes.py فقط Host wiring و loopback security dependency را اعمال می‌کند.
- [x] تست نصب ایزوله برای import router بدون Host افزوده شد.
- [x] UI assets در app/modules/experience/assets/ui قرار گرفتند؛ app/static/index.html فقط mount point و script reference دارد.


### Learning — انتقال semantic assessment review

- [x] منطق advisory semantic review، اعتبارسنجی خروجی مدل و کنترل استقلال هویت evaluator به app/modules/learning/assessment_review.py منتقل شد.
- [x] رکوردهای review در دیتابیس مستقل Learning Module با migration و checksum خودشان ذخیره می‌شوند؛ دیگر به جدول review در Learning Host DB نوشته نمی‌شود.
- [x] Host adapter فقط attemptهای ذخیره‌شده را از Learning DB فعلی می‌خواند و settings/Ollama را از طریق port تزریق می‌کند.
- [x] learning_recommendations از API عمومی Learning Module برای دریافت reviewها استفاده می‌کند و دیگر SQL مستقیم روی جدول review اجرا نمی‌کند.
- [x] تست نصب ایزوله و تست مستقل persistence برای semantic review اضافه شدند.
- [ ] جدول assessment_semantic_reviews در Learning Host DB فعلاً legacy و بدون writer جدید باقی مانده است؛ حذف آن پس از بررسی migration/legacy data انجام می‌شود.
- [ ] بقیهٔ curriculum، candidate workflow، persistence و task orchestration هنوز در Host هستند؛ Learning همچنان standalone=false است.


### Knowledge — انتقال سیاست دامنه‌ای factual claims

- [x] منطق مستقل و deterministic مربوط به ایجاد هویت claim، افزودن evidence، ثبت test/oracle review، گذار سطح evidence و lifecycle، cache بازبینی و پیمایش relationها به `app/modules/knowledge/factual_knowledge.py` منتقل شد.
- [x] API عمومی بسته از طریق `knowledge.factual_knowledge` ارائه می‌شود؛ مسیر قدیمی `app.factual_knowledge` فقط compatibility alias است.
- [x] smoke test نصب ایزوله Knowledge، import API جدید و توابع lifecycle را بررسی می‌کند.
- [ ] این برش فقط انتقال policy است؛ factual_knowledge/evidence/tests/revisions/relation schema و repositoryها هنوز در Learning DB قرار دارند و هیچ اتصال persistence یا Host cutover ادعا نمی‌شود.
- [ ] مرحلهٔ بعد باید migration اختصاصی Knowledge، repositoryهای مستقل، انتقال داده با دو connection و تطبیق کامل، سپس تغییر تمام reader/writerها و حذف مسیر legacy را انجام دهد.
- [ ] تست‌های مستقل package و CI روی commit نهایی باید سبز شوند؛ Knowledge همچنان `standalone=false` است.


### Host composition root

- [x] بستهٔ `app/host/adapters/` برای wiring بین ماژول‌ها ایجاد شد؛ adapterهای Chat، Programming، Research، Knowledge، Sandbox، Storage، Cloud Resources و Task Runtime از فایل‌های ریشه به این محل منتقل شدند؛ composition مربوط به Task Runtime routes نیز اکنون در `app/host/adapters/task_routes.py` است.
- [x] فایل‌های قدیمی ریشه فقط compatibility shim هستند؛ منطق Host در بستهٔ قابل‌انتقال ماژول‌ها قرار نمی‌گیرد.
- [ ] مهاجرت سایر adapterهای ریشه و حذف shimها پس از انتقال تمام callerها و سبز شدن CI باقی است.

## یافته‌ها و اصلاحات اجرای ۲۰۲۶-۱۲-۰۲

- [x] آزمون نصب مستقل Knowledge با probe خارج از Host اصلاح شد؛ ماتریس مستقل PR در commit جاری، نصب و تست Knowledge را بدون Host با موفقیت اجرا کرد.
- [x] در Cloud Resources مشخص شد snapshot دیتابیس با `Connection.backup()` روی همان connection پس از `BEGIN IMMEDIATE` می‌تواند متوقف شود. backup اکنون پیش از قفل نوشتن گرفته می‌شود و مقدار `PRAGMA data_version` برای رد snapshot که هم‌زمان با commit خارجی تغییر کرده باشد کنترل می‌شود. آزمون محلیِ رفتار backup و حفظ schema/data قبل از migration موفق شد؛ تأیید تست بسته در CI باقی است.
- [x] اجرای تست مستقل ماژول‌ها از رویداد push به pull_request منتقل شد تا هر PR ماتریس ۱۷ ماژولی را در jobهای جداگانه اجرا کند؛ تست‌های AI Learning database نیز در job مستقل AI Learning اجرا می‌شوند.
- [x] ممیزی read-only آخرین شاخه، وجود قرارداد دیتابیس برای هر ۱۷ ماژول را تأیید می‌کند؛ ۱۳ ماژول `standalone = true` و ۴ ماژول `standalone = false` هستند. LLM Runtime، Cloud Resources و Self Improvement پس از انتقال منطق دامنه‌ای، تست نصب بدون Host و اثبات portهای تزریقی به `standalone = true` ارتقا یافتند. این نتیجه باید همراه با cutover مصرف‌کنندگان و حذف مسیرهای legacy ارزیابی شود و به‌تنهایی ادعای تکمیل همهٔ ماژول‌ها نیست.
- [ ] ممیزی جدید ۱۶۲ فایل legacy با مالکیت ماژولی خارج از `app/modules/<module>/` و ۳۵۹ لبهٔ import کاندید بین مالکیت‌های متفاوت را گزارش می‌کند؛ ۵۳ لبه نیز به‌درستی به‌عنوان wiring در Host adapters طبقه‌بندی شده‌اند. فایل‌های legacy باید پس از انتقال مصرف‌کننده‌ها حذف شوند و وابستگی‌های داخلی با port/protocol بیرونی جایگزین شوند.
- [x] ممیزی جدید Host adapters را جداگانه طبقه‌بندی می‌کند: ۶۴ فایل بدون مالک ماژولی، ۱۶۲ فایل legacy ماژولی و ۵۳ edge مجاز Host composition.
- [ ] عدد صفر برای `module_boundary_violations` فقط importهای مستقیم از داخل `app/modules/**` را پوشش می‌دهد؛ ۳۵۹ edge کاندید در فایل‌های legacy خارج از بسته‌ها هنوز باید تعیین تکلیف شوند.
- [ ] تست کامل Linux/Windows و Sandbox روی آخرین commit باید سبز شود. چهار ماژول دارای `standalone = false` هنوز نیازمند cutover مالکیت و مصرف‌کنندگان هستند؛ PR شمارهٔ ۹۰۵ تا تکمیل و تأیید نهایی ادغام نمی‌شود.

### Cloud Resources — انتقال discovery orchestration به بستهٔ مستقل (۲۰۲۶-۱۲-۰۲)

- [x] کل orchestration دامنه‌ای discovery از `app/cloud_resources.py` به `app/modules/cloud_resources/discovery.py` منتقل شد؛ root file فقط compatibility alias باقی ماند.
- [x] تنظیمات، Task Runtime، Research public-source acquisition و Cloud Quota از طریق `configure_runtime` و Host adapter تزریق می‌شوند؛ بسته هیچ import از `app/`، Host یا ماژول همسایه ندارد.
- [x] `app/host/adapters/cloud_resources.py` مسئول composition و اتصال portها است؛ API route factory و service داخل بسته باقی می‌مانند.
- [x] آزمون نصب مستقل بررسی می‌کند که import بسته هیچ `app` یا Host moduleای را بارگذاری نکند، providerهای Task Runtime/Web Sources/Cloud Quota را از طریق port تزریق کند و دیتابیس خصوصی را initialize کند.
- [x] بن‌بست SQLite در backup پیش از migration اصلاح شد؛ snapshot قبل از قفل نوشتن گرفته می‌شود و تغییر هم‌زمان دیتابیس با `PRAGMA data_version` تشخیص داده می‌شود.
- [x] ماتریس CI برای هر ۱۷ ماژول در commit جاری با موفقیت کامل شد؛ Cloud Resources، Knowledge و LLM Runtime نیز در محیط نصب مستقل سبز شدند.
- [x] routeهای Kaggle/OCI به `app/modules/cloud_quota/api/routes.py` منتقل شدند؛ Host فقط Router را mount می‌کند و authentication، persistence و CLI providerها را تزریق می‌کند.
- [x] Cloud Resources دارای `standalone = true` است؛ Host فقط scheduler، public-source acquisition و Cloud Quota را از طریق port تزریق می‌کند و UI shell خارج از بستهٔ دامنه‌ای باقی می‌ماند.



## ثبت اصلاحات CI و ممیزی ۲۰۲۶-۱۲-۰۲

### اصلاح رگرسیون‌های تست

- [x] تست بررسی URL شرایط استفادهٔ Cloud Resources اصلاح شد تا URL با طرح HTTP را به‌عنوان ورودی ناامن رد کند؛ اعتبارسنجی HTTPS در کد دامنه حفظ شده است.
- [x] انتظارات تست Sandbox با محدودیت‌های واقعی runner هماهنگ شد: حافظهٔ ۳ GiB، swap برابر ۳ GiB و tmpfs برابر ۱۵۳۶ MiB؛ محدودیت‌های شبکه، read-only، capability و اجرای بدون pull تغییر نکردند.
- [x] fixture مهاجرت دیتابیس Learning برای ساخت نسخهٔ ۴۸ اصلاح شد تا جدول‌های source index پیش از migration شمارهٔ ۴۹ (انتقال و حذف آن‌ها از Learning DB) وجود داشته باشند.
- [x] انتقال رضایت‌نامهٔ Experience از Settings DB از مسیر export/import نسخه‌دار انجام می‌شود؛ ماژول Experience دیگر برای این انتقال به تابع importer مخصوص Sandbox وابسته نیست.
- [x] تست‌های Self Improvement به API عمومی `append_publication_event` منتقل شدند و دیگر تابع داخلی Repository را از Service فراخوانی نمی‌کنند.
- [x] در commit `65757ad` تست کامل Linux، تست کامل داخل Docker، تست واقعی Docker Sandbox و ماتریس مستقل هر ۱۷ ماژول (به‌همراه تست دیتابیس AI Learning) موفق شدند؛ تست کامل Windows در زمان ثبت این وضعیت هنوز در حال اجرا بود.

### ممیزی ماشینی آخرین commit `f4e920`

- تعداد فایل‌های بررسی‌شده: ۷۹۹
- قرارداد دیتابیس خصوصی: هر ۱۷ ماژول دارای قرارداد و تست پایهٔ دیتابیس است؛ ممیزی هیچ خطای ساختاری در این قراردادها گزارش نکرد.
- import boundary مستقیم داخل بسته‌های `app/modules/**`: صفر تخلف گزارش‌شده.
- وابستگی‌های کاندید بین فایل‌های legacy: ۳۵۹
- edgeهای مجاز Host Composition: ۵۳

- تعداد import edgeها: ۴۹۴۴
- فایل‌های دارای import پویا: ۲۹
- فایل‌های حساس به مسیر: ۴۴۹
- خطاهای parse: صفر
- تخلف مستقیم مرز ماژول: صفر
- قراردادهای دیتابیس: ۱۷؛ شکست قرارداد: صفر
- فایل‌های legacy دارای مالکیت ماژولی خارج از پوشهٔ ماژول: ۱۶۲
- فایل‌های بدون مالکیت ماژولی: ۶۴
- محل‌های import پویا: ۲۹
- محل‌های حساس به مسیر فایل/پوشه: ۴۴۹
- خطای parse در ممیزی: صفر

صفر بودن تخلف import در داخل بسته‌ها به معنی استقلال کامل نیست؛ ۳۵۹ edge در فایل‌های legacy، ۱۶۲ فایل خارج از پوشهٔ مالک، مسیرهای پویا و وابستگی‌های filesystem همچنان باید تعیین تکلیف شوند. هیچ دیتابیس یا دادهٔ runtime حذف یا migrate نشده است؛ تغییرات انجام‌شده شامل انتقال کد، افزودن بسته‌های مستقل و نگه‌داشتن compatibility shimها بوده است.


### انتقال Ollama orchestration به LLM Runtime
- [ ] با وجود موفقیت تست بستهٔ مستقل، مقدار `standalone = false` باقی می‌ماند؛ نصب/اجرا بدون Host، قراردادهای اختیاری و تمام گیت‌های پذیرش هنوز به‌صورت کامل تأیید نشده‌اند. model lifecycle در مالکیت Autonomous Engineering و process/UI در لایهٔ embedding application باقی می‌ماند.

- [x] منطق provider orchestration شامل health، model inventory/metadata، chat، embeddings، provider selection و runtime diagnostics از `app/ollama.py` به `app/modules/llm_runtime/ollama.py` منتقل شد.
- [x] تنظیمات، hardware/resource guards و telemetry از طریق `configure_runtime` و portهای تزریقی دریافت می‌شوند؛ ماژول هیچ import از `app.db`، `app.hardware` یا Host ندارد.
- [x] `app/host/adapters/ollama.py` مسئول اتصال settings، Platform Adapters و usage telemetry است؛ `app/ollama.py` فقط compatibility shim است.
- [x] تست‌های بسته‌بندی و provider-port مستقل اضافه شدند؛ model lifecycle، process control، route و UI همچنان در فهرست انتقال باقی‌اند.

---

## وضعیت مرجع و قابل اتکای مهاجرت — ۲۰۲۶-۱۲-۰۲

این بخش آخرین وضعیت Manifestهای موجود در شاخهٔ مهاجرت را ثبت می‌کند و بر گزارش‌های تاریخی قدیمی‌تر همین سند اولویت دارد. مواردی که در بخش‌های قبلی تعداد دیگری برای ماژول‌های مستقل یا غیرمستقل گزارش کرده‌اند، snapshotهای تاریخی‌اند و نباید به‌عنوان وضعیت فعلی تفسیر شوند.

### وضعیت Manifestهای فعلی

| ماژول | standalone | وضعیت |
|---|---:|---|
| ai_learning | true | بسته و دیتابیس خصوصی؛ تست مستقل |
| autonomous_engineering | false | انتقال کامل runner، state/checkpoint، persistence و Host cutover باقی است |
| chat | true | persistence و audit خصوصی؛ UI مکالمه shell متعلق به Host است |
| cloud_quota | true | consent، audit، quota persistence و API مستقل |
| cloud_resources | true | discovery، repository، schema و API مستقل؛ وابستگی‌های بیرونی فقط از port |
| experience | true | persistence، retrieval، task handler، API و assetهای اختصاصی |
| knowledge | true | schema، repository، factual lifecycle و source index مستقل |
| learning | false | curriculum، candidate workflow، persistence و orchestration هنوز کامل منتقل نشده‌اند |
| llm_runtime | true | provider orchestration، transport و telemetry با portهای تزریقی |
| platform_adapters | true | adapterهای leaf مستقل و stateless به‌جز DB خصوصی قراردادی |
| programming | true | orchestration، repository، API و DB خصوصی |
| quality | true | runner، benchmark و DB خصوصی؛ inference/audit از port تزریق می‌شود |
| research | true | planner، task contract، plan runner، API و DB خصوصی |
| sandbox | true | runner، consent، task handler، API و DB خصوصی |
| self_improvement | true | proposal lifecycle، repository، governance، API و DB خصوصی |
| storage | true | migration و backup/restore primitives با DB خصوصی |
| task_runtime | true | بستهٔ مستقل، دیتابیس خصوصی، API/worker، Host adapter، benchmark و تست نصب مستقل؛ crash/restart عملیاتی جداگانه پیگیری می‌شود |

در snapshot اولیهٔ این بخش ۱۴ ماژول standalone=true و ۳ ماژول standalone=false بودند؛ پس از تکمیل جداسازی Task Runtime، وضعیت فعلی **۱۵ ماژول standalone=true و ۲ ماژول standalone=false** است. مقدار true فقط وضعیت Manifest است و جایگزین اجرای تست مستقل و اثبات نصب بسته در پروژهٔ خالی نیست. سه ماژول false تا تکمیل انتقال عمودی و قطع وابستگی‌های باقی‌مانده false می‌مانند.

### Node.js و ابزارهای میزبان

- نسخهٔ Node.js موردنیاز workflow میزبان Codex از فایل ریشهٔ `.node-version` خوانده می‌شود؛ مقدار فعلی `26.13.1` است و باید با فایل `.node-version` و workflow اعتبارسنجی Node/npm یکسان بماند.
- تنها مصرف‌کنندهٔ Node.js در این شاخه workflow اجرای Codex CLI است؛ خود بسته‌های Python در `app/modules/` وابستگی Node.js ندارند.
- نسخهٔ Codex CLI در workflow به‌صورت مستقل pin شده است؛ تغییر نسخهٔ Node باید با سازگاری همان CLI و Runner ویندوز بررسی شود.
- نسخهٔ Node.js موردنیاز یک ماژول نباید از طریق Host یا ماژول دیگر به آن تحمیل شود؛ در صورت اضافه‌شدن ابزار Node به یک ماژول، manifest و فایل نسخه/lock اختصاصی باید داخل همان بسته قرار گیرد.

### محدودهٔ تست‌ها

- `.github/workflows/independent-module-tests.yml` فقط ماژول‌های تغییرکرده در `app/modules/<module>/` را انتخاب می‌کند؛ هر ماژول job مستقل، محیط نصب مستقل و مسیر تست اختصاصی خودش دارد.
- `.github/workflows/tests.yml` مسیر `app/modules/**` را با `paths-ignore` مستثنا می‌کند؛ بنابراین تغییر صرفاً داخل یک بسته، تست کامل پروژه را فعال نمی‌کند.
- تغییر Host adapters یا مرزهای اتصال باید در workflowهای integration/Host مربوط بررسی شود؛ این تست‌ها جای تست مستقل بسته را نمی‌گیرند.
- اجرای دستی workflow مستقل می‌تواند همهٔ بسته‌ها را انتخاب کند؛ این رفتار فقط برای اجرای دستی و ممیزی سراسری است.

### محدودیت ممیزی فعلی

گزارش‌های شمارشی فایل‌های legacy و import edge در بخش‌های تاریخی این سند به commitهای مشخص خود تعلق دارند. تا اجرای مجدد `scripts/module_migration/audit.py` روی آخرین SHA و بررسی dynamic import، مسیرهای فایل، subprocessها و assetها، هیچ عدد قدیمی به‌عنوان شمارش قطعی فعلی استفاده نمی‌شود.


### Task Runtime — حذف mutation guard متصل به Learning از Host worker (۲۰۲۶-۱۲-۰۲)

- [x] پیاده‌سازی worker قابل‌حمل همچنان در `app/modules/task_runtime/application/worker.py` باقی ماند؛ Host فقط در `app/host/adapters/task_worker.py` queue facade و usage telemetry را تزریق می‌کند.
- [x] `app/task_worker.py` به compatibility alias برای Host adapter تبدیل شد؛ کپی دوم worker و وابستگی مستقیم آن به `learning_connection` حذف شد.
- [x] `TaskContext.mutation_guard` اکنون از mutation guard و دیتابیس خصوصی Task Runtime استفاده می‌کند؛ تست Host adapter نیز با مسیر DB مستقل بازنویسی شد.
- [x] تست‌های Host worker برای صف خصوصی و connection مستقل Task Runtime هم‌راستا شدند؛ تست migration قدیمی Learning DB در تست‌های Host حذف شد و آزمون import نسخه‌دار در بستهٔ Task Runtime مالکیت دارد.
- [ ] cutover تمام writer/readerهای Python، PowerShell، C# و POSIX، مقایسهٔ رکوردها و تست‌های crash/restart همچنان شرط حذف `standalone = false` است.


### نتیجهٔ آخرین ممیزی خودکار پس از جداسازی Task Worker

آخرین اجرای موفق workflow با SHA برابر `4b8493b6d4379a347484b26f7c4f7df4517c500b` انجام شد:

| شاخص | نتیجه |
|---|---:|
| فایل‌های Python بررسی‌شده | ۱٬۰۲۰ |
| یال‌های import ایستا | ۵٬۲۳۹ |
| ارجاع‌های کاندید بین‌ماژولی در فایل‌های legacy | ۳۴۹ |
| یال‌های Host composition شناسایی‌شده | ۱۰۴ |
| محل‌های import پویا | ۲۹ |
| محل‌های حساس به مسیر/فایل‌سیستم | ۴۵۴ |
| خطاهای parse | ۰ |
| نقض مستقیم مرز داخل بسته‌های ماژولی | ۰ |
| شکست قرارداد دیتابیس ۱۷ ماژول | ۰ |
| فایل‌های legacy متعلق به ماژول‌ها در Host/root | ۱۶۲ |

صفر بودن نقض مستقیم مرز فقط ثابت می‌کند کد داخل `app/modules/**` مستقیماً از Host یا ماژول دیگر import نمی‌کند. **۳۴۹ ارجاع legacy هنوز تعیین تکلیف نشده‌اند** و باید به‌صورت مرحله‌ای به منطق داخل بستهٔ مالک یا adapterهای صرفاً Host تبدیل شوند. ۱۶۲ فایل legacy نیز باید یکی‌یکی به سه گروه implementation منتقل‌شده، Host adapter و compatibility shim قابل حذف طبقه‌بندی شوند؛ حذف کورکورانهٔ آن‌ها مجاز نیست.


### تأیید استقلال Task Runtime — ۲۰۲۶-۱۲-۰۲

- [x] Manifest به `standalone = true` تغییر کرد.
- [x] تست‌های بسته، شامل نصب در target مستقل، دیتابیس خصوصی، worker، mutation guard و benchmark، روی workflow اختصاصی ماژول موفق شدند.
- [x] ممیزی معماری روی همان تغییرات موفق شد؛ نقض مرز داخل بسته‌ها و شکست قرارداد دیتابیس گزارش نشد.
- [x] تست‌های benchmark از `tests/` سراسری به `app/modules/task_runtime/tests/` منتقل شدند؛ ابزار benchmark نیز به `app/modules/task_runtime/scripts/` منتقل شد.
- [x] کدهای compatibility قدیمی worker و ownership به Host adapter تبدیل شدند؛ کد اجرایی queue داخل بسته باقی ماند.
- [ ] تست crash/restart واقعی روی Windows و POSIX هنوز پذیرش عملیاتی می‌خواهد و مانع قابل‌نصب/قابل‌انتقال بودن خود بسته نیست.


### Autonomous Engineering — انتقال اولین دستهٔ اسکریپت‌های Windows (۲۰۲۶-۱۲-۰۲)

- [x] `AutonomousEngineeringTaskState.psm1` و `persist_autonomous_manual_task.ps1` از `scripts/` ریشه به `app/modules/autonomous_engineering/scripts/windows/` منتقل شدند.
- [x] فایل‌های PowerShell به‌عنوان package data در نصب بسته قرار گرفتند و تست نصب مستقل وجود دارد.
- [x] workflow اجرای Codex اکنون entrypoint ماژول را مستقیماً فراخوانی می‌کند.
- [x] controller و تست‌های مسیر/مالکیت به مسیر جدید به‌روزرسانی شدند؛ فایل‌های اجرایی تکراری در ریشه حذف شدند.
- [x] تست مستقل بستهٔ Autonomous Engineering پس از افزودن این assetها موفق شد.
- [ ] سایر PowerShell/C# ابزارهای State Broker، Ollama و Windows provisioning، به‌همراه Python runnerها و orchestration، هنوز باید به دسته‌های scripts/adapters/application منتقل شوند.
- [ ] تا انتقال orchestration و اتصال‌های GitHub/Codex/Ollama به portهای Host، `standalone=false` باقی می‌ماند.

---

## ثبت تغییرات تکمیلی — ۲۰۲۶-۱۲-۰۲

### نسخهٔ Node.js
- [x] تنها runtime مستقیم Node.js در workflow مهندسی، از طریق فایل واحد ریشهٔ مخزن یعنی `.node-version` تعیین می‌شود.
- [x] نسخهٔ Node.js به `26.13.1` (شاخهٔ Active LTS) pin شد؛ workflow ویندوز همان فایل را به `actions/setup-node` می‌دهد و نسخهٔ واقعی `node` و دسترسی `npm` را پیش از نصب Codex CLI بررسی می‌کند.
- [x] فایل `scripts/global.json` مربوط به .NET SDK است و نسخهٔ Node.js محسوب نمی‌شود؛ بنابراین با Node اشتباه گرفته نمی‌شود.

### استقلال UI و مالکیت فایل‌ها
- [x] صفحه و bundle کامل Autonomous Engineering از `app/static/` به `app/modules/autonomous_engineering/assets/ui/` منتقل شد.
- [x] UI مربوط به AI Learning از مسیر legacy در `app/static/` حذف شد؛ entrypoint و assetهای آن فقط از `app/modules/ai_learning/assets/dashboard/` و router اختصاصی ماژول ارائه می‌شوند.
- [x] اسکریپت‌های Learning از `app/static/` به `app/modules/learning/assets/ui/` منتقل شدند.
- [x] نسخه‌های تکراری این assetها از پوشهٔ Host حذف شدند؛ Host فقط با mount اختصاصی و انتخاب صفحه از منوی فرم اصلی آن‌ها را ارائه می‌کند.
- [x] assetهای UI در `pyproject.toml` بسته‌های مربوط ثبت و تست نصب مستقل برای وجود آن‌ها اضافه شد.

- [x] صفحه‌های مستقل AI Learning و Autonomous Engineering دیگر منوی ماژول‌های دیگر را نمایش نمی‌دهند؛ فقط لینک بازگشت به فرم اصلی دارند.
- [x] تست‌های مرز UI این دو ماژول داخل پوشهٔ تست اختصاصی خودشان قرار گرفتند و تست‌های ریشه‌ای مربوط به UI مهندسی به بسته منتقل شدند.
- [x] کاتالوگ ثابت برنامه‌های درسی و گسترش قطعی/تکرارپذیر سرفصل‌ها از `app/curricula.py` و `app/curricula_expansion.py` به `app/modules/learning/domain/` منتقل شد؛ مسیرهای قدیمی فقط compatibility alias هستند و تست‌های کاتالوگ/گسترش به `app/modules/learning/tests/` منتقل شدند.
- [x] قرارداد UI در این سند و manifest هر دو ماژول ثبت شد؛ Host فقط مسئول menu/mount و portهای عمومی shell است.
- [ ] UI و منطق باقی‌ماندهٔ Learning و Autonomous Engineering هنوز کامل از Host خارج نشده‌اند؛ هیچ‌کدام صرفاً به‌دلیل انتقال assetها مستقل اعلام نمی‌شوند.

### تست‌های مستقل
- [x] ماتریس CI برای هر ماژول، تمام پوشه‌های حاوی `test_*.py` را فقط از داخل همان پوشهٔ ماژول کشف و اجرا می‌کند؛ دیگر مسیر تست دیتابیس AI Learning به‌صورت استثنای hard-coded نیست.
- [x] تغییر خود workflow ماتریس مستقل همهٔ ماژول‌ها را اجرا می‌کند تا تغییرات runner بدون تست اعتبارسنجی نشوند.
- [x] تغییرات فقط زیر `app/modules/<module>/` job همان ماژول را فعال می‌کند؛ workflow عمومی پروژه برای تغییرات ماژولی از طریق `paths-ignore` کنار گذاشته می‌شود.
- [ ] اجرای CI روی commitهای تازهٔ این تغییرات و بررسی نتیجهٔ همهٔ jobهای ماتریس لازم است؛ تا دریافت نتیجه، تست موفق ادعا نمی‌شود.

### وضعیت فعلی استقلال
- تعداد بسته‌های ماژولی: ۱۷.
- مقدار `standalone = false` در manifest فعلی: Autonomous Engineering و Learning.
- سایر ۱۵ ماژول در manifest مقدار `standalone = true` دارند؛ این مقدار باید با تست نصب مستقل، تست DB و ممیزی مرزها پشتیبانی شود و به‌تنهایی معیار پذیرش نهایی نیست.
- [ ] انتقال عمودی کامل Autonomous Engineering و Learning، تعیین تکلیف فایل‌های legacy، و اثبات استقلال UI/API/DB در پروژهٔ خالی همچنان باز است.



## ممیزی تکمیلی و اصلاح CI — ۲۰۲۶-۱۲-۰۳

مبنای این ثبت: commit `93546c524a0d914bf6de00ed64b1ef2d4a5306f2`.

### نسخه‌های Node.js
- [x] نسخهٔ Node.js روی `.node-version` برابر `26.13.1` است.
- [x] نسخهٔ npm روی `.npm-version` برابر `11.20.0` است.
- [x] workflow مستقل، نسخهٔ واقعی هر دو ابزار را دقیقاً با فایل‌های pinشده مقایسه می‌کند؛ اعتبارسنجی Node Runtime روی commit مبنا موفق شد.

### استقلال UI
- [x] ممیزی معماری اکنون فایل‌های HTML/JS/CSS/SVG داخل assets و templates هر ماژول را هم بررسی می‌کند.
- [x] import نسبی خارج از پوشهٔ ماژول، ارجاع به asset ماژول دیگر و route شناخته‌شدهٔ API ماژول دیگر به‌عنوان نقض مرز UI گزارش می‌شود.
- [x] در آخرین ممیزی، ۲۱ فایل UI بررسی شد و هیچ ارجاع بین‌ماژولی یا خارج از بسته پیدا نشد.
- [x] آزمون‌های ممیزی UI در `scripts/module_migration/tests/test_audit.py` قرار گرفتند تا به `tests/conftest.py` و محیط اجرای برنامه وابسته نباشند.

### استقلال دیتابیس و بسته‌ها
- [x] قرارداد دیتابیس هر ۱۷ ماژول در ممیزی موفق است؛ نام متغیر محیطی و مسیر پیش‌فرض دیتابیس بین ماژول‌ها تکراری نیست.
- [x] ممیزی importهای داخل `app/modules/**` هیچ وابستگی مستقیم به Host یا ماژول همسایه گزارش نکرد.
- [x] تست نصب و تست‌های اختصاصی هر ۱۷ بسته در ماتریس CI، در jobهای جداگانه و بدون نصب بسته‌های همسایه موفق شدند.
- [ ] `learning` و `autonomous_engineering` همچنان `standalone = false` هستند؛ انتقال کامل schema/reader/writer و orchestration آن‌ها هنوز تمام نشده است.

### اصلاح دامنهٔ تست‌ها
- [x] انتخاب ماژول‌های PR با اختلاف کامل `base...head` انجام می‌شود؛ دیگر فقط آخرین commit با commit قبلی مقایسه نمی‌شود.
- [x] job اجرای تست‌های ریشه‌ای که به‌دلیل تاریخچهٔ بزرگ PR چندین تست یکپارچهٔ نامرتبط را اجرا می‌کرد حذف شد.
- [x] تغییرات ماژول‌ها فقط job همان ماژول را اجرا می‌کنند؛ تغییرات tooling ممیزی، ماتریس مستقل را برای اعتبارسنجی بسته‌ها اجرا می‌کند.
- [x] اجرای ماتریس مستقل در commit مبنا، هر ۱۷ job ماژول و job ترکیب Host مربوط به Learning را با موفقیت گذراند.
- [x] workflow عمومی پروژه در PRهای این بازآرایی اجرا نمی‌شود؛ تست کامل پروژه فقط در مسیرهای اصلی/اجرای دستی باقی می‌ماند.

### مواردی که هنوز مانع اعلام تکمیل تفکیک هستند
آخرین artifact ممیزی روی همین commit این موارد را گزارش کرد:

| شاخص | نتیجه |
|---|---:|
| فایل‌های Python بررسی‌شده | ۱٬۰۵۵ |
| نقض مستقیم import در بسته‌های ماژولی | ۰ |
| فایل‌های UI بررسی‌شده | ۲۱ |
| نقض مرز UI | ۰ |
| شکست قرارداد دیتابیس | ۰ |
| فایل‌های legacy ماژولی خارج از پوشهٔ مالک | ۱۶۲ |
| فایل‌های بدون مالک تعیین‌شده در inventory | ۶۱ |
| یال‌های import کاندید بین مالکیت‌های متفاوت در کد legacy | ۳۳۸ |
| importهای پویا برای بازبینی | ۲۹ |
| محل‌های حساس به مسیر/فایل‌سیستم برای بازبینی | ۴۶۸ |
| خطای parse | ۰ |

- [ ] ۱۶۲ فایل legacy باید با انتقال مصرف‌کنندگان، به منطق داخل بستهٔ مالک یا adapter صرفاً Host تبدیل و سپس shimهای قابل حذف پاک شوند؛ حذف کورکورانه مجاز نیست.
- [x] مالکیت ۶۱ مسیر قبلاً بدون مالک با `scripts/module_migration/file_ownership.json` به‌صورت صریح ثبت شد؛ ممیزی اکنون وجود فایل، اعتبار نام مالک، نرمال بودن مسیر و وجود manifest را کنترل می‌کند. این گام فقط مالکیت را تعیین می‌کند و به معنی انتقال فیزیکی فایل‌ها نیست.
- [ ] پس از تعیین مالک، فایل‌های اختصاصی این ۶۱ مسیر نیز باید همراه مصرف‌کنندگان به پوشهٔ مالک منتقل شوند؛ فایل‌های Host و تست‌های سراسری در جای خود می‌مانند.
- [ ] ۳۳۸ یال legacy و ۲۹ import پویا باید موردی تعیین تکلیف شوند؛ صفر بودن نقض داخل بسته‌ها به معنی صفر بودن وابستگی کل مخزن نیست.
- [ ] تا تکمیل انتقال Learning و Autonomous Engineering و تعیین تکلیف legacyها، PR شمارهٔ ۹۰۵ نباید ادغام شود.

---

## آخرین ممیزی و وضعیت گیت استقلال — ۲۰۲۶-۱۲-۰۳

این بخش آخرین وضعیت قابل بازتولید را جایگزین اعداد ممیزی‌های قبلی می‌کند.

**SHA ممیزی:** `42801964a5aa617837e2fc4b97fffdbe5b3fb16f`  
**Workflow:** `Module Isolation Audit`، run `47081319272`، نتیجهٔ موفق.

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked بررسی‌شده | ۱٬۳۴۱ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک | ۵۲ |
| فایل‌های Legacy باقی‌مانده در مسیرهای Host | ۵ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های Python بررسی‌شده | ۱٬۰۶۳ |
| یال‌های import استخراج‌شده | ۵٬۳۶۳ |
| محل‌های dynamic import | ۲۹ |
| محل‌های حساس به مسیر/runtime | ۴۶۹ |
| خطاهای parse | ۰ |
| وابستگی‌های کاندید بین مالکیت‌های ماژولی | ۶ |
| یال‌های ترکیب Host به ماژول‌ها | ۷۵ |
| نقض مرز import داخل بسته‌های ماژولی | ۰ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| قراردادهای Database بررسی‌شده | ۱۷ |
| خطاهای قرارداد Database | ۰ |
| ادعاهای نادرست `standalone = true` | ۰ |

**وضعیت مالکیت باقی‌مانده:** فقط Autonomous Engineering دارای ۴۷ فایل ماژول‌مالک بیرون از بسته و Learning دارای ۵ فایل است؛ برای ۱۵ ماژول دیگر این شاخص صفر است. پنج فایل Legacy در Host همگی به Learning مربوط‌اند.\n\n**تفسیر:** عدد ۶ تعداد یال‌های کاندید حاصل از تحلیل import است، نه تعداد نقض قطعی داخل بسته‌های ماژولی. صفر بودن `module_boundary_violations` فقط مرز import داخل بسته‌های فعلی را تأیید می‌کند؛ Legacy بیرون بسته‌ها هنوز باقی است. عدد ۷۵، یال‌های ترکیب Host به ماژول‌ها را نشان می‌دهد و به معنی وابستگی ممنوع درون ماژول‌ها نیست. عدد ۵ نیز فایل‌های Legacy در مسیرهای Host است و با ۵۲ فایل ماژول‌مالک بیرون پوشهٔ مالک تفاوت دارد.

### وضعیت standalone

مقدار `standalone` برای هر ۱۷ ماژول `false` است. این وضعیت محافظه‌کارانه باقی می‌ماند؛ حتی ماژول‌هایی که اکنون فایل بیرونی ندارند باید گیت‌های کامل نصب، اجرای مستقل، ارتباط اختیاری، migration و CI را بگذرانند. تست نصب ایزولهٔ ماژول‌ها به‌تنهایی معیار قطعی استقلال نیست.

### کنترل دائمی ادعای استقلال

`scripts/module_migration/audit.py` هر manifest دارای `standalone = true` را در صورت باقی‌ماندن فایل tracked متعلق به همان ماژول بیرون از `app/modules/<module>/` رد می‌کند. تست این قاعده در `scripts/module_migration/tests/test_audit.py` قرار دارد.

### اولویت اجرایی بعدی

۱. انتقال عمودی کد و runtime باقی‌مانده در Autonomous Engineering و Learning؛ این دو بزرگ‌ترین بخش‌های باقی‌مانده‌اند.  
۲. بررسی و حذف ۶ یال کاندید، به تفکیک فایل و خط؛ به‌ویژه مصرف‌های `app.db`، `app.ollama`، `app.task_manager` و `app.task_worker`.  
۳. انتقال ۵۲ فایل ماژول‌مالک به پوشهٔ مالک، شامل docs، scripts، tests و assets.  
۴. بررسی دستی ۲۹ محل dynamic import و ۴۶۹ فایل حساس به مسیر/runtime؛ این اعداد محل بررسی‌اند، نه خطای قطعی.  
۵. اجرای migration و اعتبارسنجی حفظ داده پیش از حذف هر adapter یا مسیر قدیمی.  
۶. فعال‌کردن `standalone = true` فقط پس از عبور همان ماژول از تمام معیارهای پذیرش.


## ممیزی بازتولیدشدهٔ شاخه — SHA مبنا: `1d105ee82062da90f640c75aa1c8432f3cfc549b`

این snapshot از artifact واقعی workflow با شناسهٔ `47083019688` استخراج شده است. اعداد تاریخی بالاتر در این سند، مبنای فعلی محسوب نمی‌شوند.

| شاخص | نتیجهٔ ممیزی |
|---|---:|
| فایل‌های tracked در inventory | ۱٬۳۴۱ |
| فایل‌های Python/کد اسکن‌شده | ۱٬۰۶۳ |
| یال‌های import ایستا | ۵٬۳۶۴ |
| فایل‌های دارای import پویا | ۲۹ |
| محل‌های حساس به مسیر/runtime | ۴۶۹ |
| فایل‌های بی‌مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک | ۵۲ |
| فایل‌های Legacy باقی‌مانده در Host | ۵ |
| یال‌های کاندید بین‌ماژولی در خروجی audit | ۰ |
| یال‌های Host composition | ۱۷۷ |
| نقض مرز ماژول گزارش‌شده | ۰ |
| قراردادهای Database بررسی‌شده | ۱۷ |
| خطاهای قرارداد Database | ۰ |
| خطاهای parse | ۰ |

**تفکیک ۵۲ فایل خارج از پوشهٔ مالک:**
- Learning: پنج فایل `app/browser_learning.py`، `app/curriculum_evolution.py`، `app/learning_candidate_channels.py`، `app/learning_candidates.py` و `app/learning_knowledge_graph.py`.
- Autonomous Engineering: ۴۷ فایل در `scripts/` شامل اسکریپت‌های Python، PowerShell، ماژول‌های PowerShell و پروژهٔ سرویس Windows.

پنج فایل Legacy Host فوق، همان پنج فایل Learning هستند؛ عدد ۵۲ شاخص مالکیت خارج از پوشه است و نباید با تعداد فایل‌های Legacy Host جمع یا یکی فرض شود.

**محدودیت تفسیر:** صفر بودن یال‌های کاندید و نقض مرز در این audit به معنی اثبات نبود وابستگی در زمان اجرا نیست. خروجی به قواعد مالکیت و resolver فعلی وابسته است؛ ۲۹ محل import پویا، ۴۶۹ محل حساس به مسیر و ۱۷۷ یال Host composition همچنان باید در بازطراحی و تست‌های runtime بررسی شوند. همچنین این snapshot متعلق به SHA فوق است؛ پس از تغییرات بعدی باید audit مجدداً روی HEAD اجرا و artifact جدید بررسی شود.


## ممیزی بازتولیدشدهٔ HEAD فعلی — ۲۰۲۶-۱۲-۰۳

این بخش بر تمام snapshotهای پیشین اولویت دارد و فقط وضعیت SHA زیر را توصیف می‌کند.

**SHA ممیزی:** `3c46d6ea2e076b2190551aaafbc78108ac89ceb7`  
**Workflow:** `Module Isolation Audit`، run `47095154222`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15711624339`.

| شاخص | نتیجهٔ ممیزی |
|---|---:|
| فایل‌های tracked | ۱٬۳۵۷ |
| فایل‌های Python/کد اسکن‌شده | ۱٬۰۷۸ |
| یال‌های import استخراج‌شده | ۵٬۴۴۲ |
| محل‌های dynamic import | ۲۸ |
| محل‌های حساس به مسیر/runtime | ۴۷۵ |
| فایل‌های بی‌مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک | ۵۱ |
| فایل‌های Legacy باقی‌مانده در Host | ۴ |
| یال‌های کاندید بین‌ماژولی در خروجی audit | ۰ |
| یال‌های Host composition | ۱۸۶ |
| نقض مرز import داخل بسته‌های ماژولی | ۰ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| قراردادهای Database بررسی‌شده | ۱۷ |
| خطاهای قرارداد Database | ۰ |
| خطاهای parse | ۰ |
| ادعاهای نادرست `standalone = true` | ۰ |

**تفکیک ۵۱ فایل خارج از پوشهٔ مالک:**
- Learning: چهار فایل `app/browser_learning.py`، `app/curriculum_evolution.py`، `app/learning_candidate_channels.py` و `app/learning_knowledge_graph.py`.
- Autonomous Engineering: ۴۷ فایل در `scripts/` شامل اسکریپت‌های Python، PowerShell، ماژول‌های PowerShell و پروژهٔ سرویس Windows.

چهار فایل Legacy در Host همان چهار فایل Learning هستند؛ عدد ۵۱ تعداد کل فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک است و نباید با عدد ۴ جمع شود.

**محدودیت تفسیر:** صفر بودن یال‌های کاندید و نقض مرز import در ممیزی ایستا، استقلال زمان اجرا را اثبات نمی‌کند. ۲۸ محل dynamic import، ۴۷۵ محل حساس به مسیر/runtime و ۱۸۶ یال Host composition همچنان باید در مراحل بعدی بررسی شوند. صفر بودن خطاهای مالکیت نیز فقط تکمیل تخصیص مالک را اثبات می‌کند، نه انتقال فیزیکی فایل‌ها.

**مقایسه با گزارش‌های قدیمی:** اعداد ۵۴۰ فایل خارج از پوشهٔ مالک، ۱۶۲ فایل Legacy و ۳۶۲ وابستگی کاندید با artifact این SHA مطابقت ندارند و نباید به‌عنوان baseline فعلی استفاده شوند. مبنای فعلی به‌ترتیب ۵۱، ۴ و صفر است.

**وضعیت standalone:** صفر بودن ادعاهای نادرست در audit به‌تنهایی مجوز فعال‌کردن استقلال نیست. مقدار هر manifest باید تا تکمیل تست نصب و اجرا در پروژهٔ خالی، قراردادهای ارتباطی اختیاری، migration و گیت‌های CI مطابق وضعیت واقعی نگه داشته شود.


### محدودیت ممیزی مالکیت در همین snapshot

بازبینی معنایی `scripts/module_migration/file_ownership.json` پس از ثبت artifact نشان داد که شمارش `tracked_module_files_outside_owner = 51` فقط بر اساس مالکیت ثبت‌شده در manifest است و هنوز شمارش قطعی همهٔ فایل‌های دامنه‌ای ماژول‌ها نیست.

در این فایل ۵۸۹ مسیر صریح ثبت شده که ۵۷۲ مسیر آن `host` و ۱۷ مسیر `autonomous_engineering` هستند. از میان مسیرهای دارای مالک Host، ۲۷۲ مسیر در بررسی اولیه به‌دلیل نام/جایگاه و محتوای دامنه‌ای نیازمند بازبینی معنایی تشخیص داده شدند. این ۲۷۲ مورد هنوز مالکیت نهایی تأییدشده نیستند و نباید بدون بررسی محتوا به یک ماژول نسبت داده شوند.

در نتیجه، اعداد ۵۱ فایل خارج از پوشهٔ مالک، ۴ فایل Legacy و صفر یال کاندید فقط خروجی ماشینی artifact با manifest فعلی‌اند؛ این اعداد برای بستن مرحلهٔ مالکیت کافی نیستند. مرحلهٔ مالکیت تا بازبینی معنایی تمام مسیرهای Host و اصلاح manifest باز می‌ماند. اعداد جدید تنها پس از اجرای مجدد audit روی commit اصلاح‌شده معتبر خواهند بود.


## ممیزی با اصلاح مالکیت معنایی فایل‌های Legacy — ۲۰۲۶-۱۲-۰۳

**SHA ممیزی:** `fbf4c55cba23920376b7c1745001a19a979ca729`  
**Workflow:** `Module Isolation Audit`، run `47133181016`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15738420837`.

در این اجرا، resolver ممیزی اصلاح شد تا فایل‌های اجرایی Legacy که به‌اشتباه در manifest با مالک `host` ثبت شده‌اند، بر اساس prefix دامنه‌ای به مالک ماژول منتسب شوند؛ shimهای سازگاری و زیرساخت صریح Host همچنان Host محسوب می‌شوند. همچنین initializer پوشهٔ `app/modules/__init__.py` دیگر به‌عنوان یک ماژول مستقل شمرده نمی‌شود.

| شاخص | نتیجهٔ artifact |
|---|---:|
| فایل‌های tracked | ۱٬۳۵۷ |
| فایل‌های بی‌مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک | ۸۹ |
| فایل‌های Legacy باقی‌مانده در Host | ۴۲ |
| فایل‌های Python/کد اسکن‌شده | ۱٬۰۷۸ |
| یال‌های import استخراج‌شده | ۵٬۴۴۲ |
| محل‌های dynamic import | ۲۸ |
| محل‌های حساس به مسیر/runtime | ۴۷۵ |
| یال‌های کاندید بین‌ماژولی در فایل‌های Legacy | ۲۱ |
| یال‌های ترکیب Host به ماژول‌ها | ۲۷۲ |
| نقض مرز import داخل بسته‌های ماژولی | ۰ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| قراردادهای Database بررسی‌شده | ۱۷ |
| خطاهای قرارداد Database | ۰ |
| خطاهای parse | ۰ |
| ادعاهای نادرست `standalone = true` | ۰ |

**محدودیت باقی‌ماندهٔ طبقه‌بندی:** این snapshot هنوز مبنای نهایی شمارش کل فایل‌های ماژولی نیست؛ مالکیت بخش قابل‌توجهی از مستندات، تست‌های یکپارچه، fixtureها و ابزارهای عملیاتی باید به‌صورت معنایی بازبینی شود. بنابراین اعداد ۸۹، ۴۲ و ۲۱ فقط نتیجهٔ resolver فعلی‌اند و تا تکمیل بازبینی تمام ۱٬۳۵۷ مسیر نباید به‌عنوان پایان مرحلهٔ مالکیت تلقی شوند. مقادیر ۵۴۰، ۱۶۲ و ۳۶۲ نیز هنوز با artifact این SHA تطبیق داده نشده‌اند.

**وضعیت manifestها:** هر ۱۷ ماژول در این SHA مقدار `standalone = false` دارند؛ هیچ ماژولی به‌دلیل موفقیت ممیزی ایستا مستقل اعلام نشده است.

### تفکیک دقیق مالکیت و وابستگی‌ها در همین artifact

**۸۹ فایل خارج از پوشهٔ مالک به تفکیک مالک:**

| مالک | تعداد |
|---|---:|
| Autonomous Engineering | ۴۹ |
| Learning | ۲۶ |
| Knowledge | ۷ |
| Research | ۳ |
| Storage | ۲ |
| LLM Runtime | ۱ |
| Task Runtime | ۱ |
| **مجموع** | **۸۹** |

۴۹ فایل Autonomous Engineering شامل ۴۷ فایل در `scripts/` و دو فایل در ریشهٔ `app/` است.

**۴۲ فایل Legacy در Host** فقط فایل‌های Python دامنه‌ای در `app/` خارج از `app/modules/` را می‌شمارد؛ این عدد با ۹۰ فایل بالا یکی نیست. تفکیک آن: Learning برابر ۲۶، Knowledge برابر ۷، Autonomous Engineering برابر ۲، Research برابر ۳، Storage برابر ۲، و هرکدام از LLM Runtime و Task Runtime برابر یک فایل.

**۲۱ یال کاندید بین مالکیت‌های ماژولی:**

- Storage: ۱۸ یال؛ ۱۷ مورد از `app/schema_registry.py` به schemaهای ماژول‌ها و یک مورد از `app/storage_health.py` به Cloud Resources.
- Learning: دو یال؛ به LLM Runtime و Knowledge.
- Research: یک یال؛ به Knowledge.

این یال‌ها باید با بررسی قرارداد و محل مصرف تعیین تکلیف شوند؛ انتقال مکانیکی importها یا ساخت shared package مجاز نیست. به‌ویژه `app/schema_registry.py` باید از نظر مالکیت schema، چرخهٔ عمر migration و مرز دیتابیس هر ماژول بازطراحی شود.

### تفسیر و اولویت اجرایی

- صفر بودن نقض import داخل بسته‌ها به معنی استقلال کامل نیست؛ ۲۱ یال Legacy، ۲۸ محل dynamic import و ۴۷۵ محل حساس به مسیر/runtime همچنان نیازمند بررسی هستند.
- ۲۷۲ یال Host composition به‌خودی‌خود نقض نیست؛ باید بررسی شود که فقط wiring و adapterهای بیرونی در Host باقی مانده باشند.
- قراردادهای Database و مرز UI در ممیزی ایستا بدون خطا هستند؛ این نتیجه جایگزین تست migration، بازیابی داده و اجرای مستقل نیست.
- `app/assessment_review.py` اکنون به‌درستی به‌عنوان adapter ترکیب Host طبقه‌بندی شده است؛ این فایل منطق تزریق وابستگی به پیاده‌سازی Learning را دارد و جزو فایل‌های مالک Quality شمرده نمی‌شود.
- اولویت بعدی: بازطراحی انتقال داده و schema در Storage؛ سپس انتقال عمودی Learning؛ پس از آن انتقال runtime و ابزارهای Autonomous Engineering؛ سپس تعیین تکلیف ماژول‌های Knowledge، Research، Quality، LLM Runtime و Task Runtime.
- در هر انتقال باید مصرف‌کنندگان، importهای پویا، مسیرهای فایل، تست‌ها و حفظ داده بررسی شوند؛ حذف shim یا مسیر قدیمی فقط پس از اثبات نبود مصرف‌کننده مجاز است.



## ممیزی پس از انتقال هماهنگ‌کنندهٔ Migration و Storage Diagnostics به Host — ۲۰۲۶-۱۲-۰۳

**SHA ممیزی:** `edd1646d80c333ded8b16b2e64f1699096867427`  
**Workflow:** `Module Isolation Audit`، run `47133533792`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15739755659`.

در این مرحله:
- adapter ارزیابی Learning به `app/host/adapters/learning/assessment_review.py` منتقل شد.
- هماهنگ‌کنندهٔ legacy schema migration به `app/host/schema_registry.py` منتقل شد.
- diagnostics تجمیعی دیتابیس‌ها به `app/host/storage_health.py` منتقل شد.
- مسیرهای قدیمی فقط shim سازگاری هستند.

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۳۶۰ |
| فایل‌های کد اسکن‌شده | ۱٬۰۸۱ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشهٔ مالک | ۸۷ |
| فایل‌های Legacy دامنه‌ای در Host | ۴۰ |
| وابستگی‌های کاندید بین‌ماژولی در Legacy | ۳ |
| یال‌های Host composition | ۲۷۸ |
| یال‌های import | ۵٬۴۴۹ |
| محل‌های dynamic import | ۲۸ |
| محل‌های حساس به مسیر/runtime | ۴۷۵ |
| نقض مرز import داخل بسته‌ها | ۰ |
| نقض مرز UI | ۰ |
| خطاهای قرارداد Database | ۰ |
| خطاهای parse | ۰ |
| خطاهای manifest مالکیت | ۰ |
| نقض ادعای standalone | ۰ |

**سه وابستگی کاندید باقی‌مانده:**
1. `app/chat_research.py` → `app.modules.knowledge`؛ Research به مخزن داخلی Knowledge دسترسی مستقیم دارد.
2. `app/learning_capabilities.py` → `app.modules.llm_runtime`؛ Learning به پیاده‌سازی داخلی LLM Runtime وابسته است.
3. `app/learning_review_channels.py` → `app.claim_review`؛ Learning از مسیر داخلی Knowledge/Claim Review استفاده می‌کند.

این سه مورد باید با کلاینت HTTP مستقل و قرارداد نسخه‌دار یا انتقال کامل منطق به مالک واقعی حل شوند؛ shared package یا import مستقیم جایگزین مجاز نیست.

**تفکیک ۸۷ فایل خارج از پوشهٔ مالک:** Autonomous Engineering برابر ۴۹، Learning برابر ۲۶، Knowledge برابر ۷، Research برابر ۳، Task Runtime برابر ۱ و LLM Runtime برابر ۱.

**تفکیک ۴۰ فایل Legacy دامنه‌ای در Host:** Learning برابر ۲۶، Knowledge برابر ۷، Research برابر ۳، Autonomous Engineering برابر ۲، Task Runtime برابر ۱ و LLM Runtime برابر ۱.

این اعداد هنوز شمارش نهایی تمام مستندات، تست‌ها، fixtureها و ابزارهای اختصاصی نیستند. مرحلهٔ مالکیت و انتقال فیزیکی تا بازبینی آن مسیرها باز می‌ماند. همهٔ ۱۷ ماژول همچنان `standalone = false` هستند.


## ممیزی با تفکیک وابستگی‌های Legacy به Host — ۲۰۲۶-۱۲-۰۳

**SHA ممیزی:** `a72fafd336a8a0a0fc4cbe6b260594ccd68ecdba`  
**Workflow:** `Module Isolation Audit`، run `47134422872`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15739431425`.

ممیزی اکنون importهای فایل‌های Legacy متعلق به ماژول‌ها به Host را جدا از importهای بین دو ماژول گزارش می‌کند؛ این تفکیک برای جلوگیری از پنهان‌شدن وابستگی‌های Host در شمارش cross-module لازم است.

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۳۶۴ |
| فایل‌های کد اسکن‌شده | ۱٬۰۸۵ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشهٔ مالک | ۸۳ |
| فایل‌های Legacy دامنه‌ای در Host | ۳۶ |
| وابستگی مستقیم بین ماژول‌ها در Legacy | ۳ |
| وابستگی Legacy ماژول به Host | ۷۲ |
| مجموع وابستگی‌های Legacy قابل‌شمارش | ۷۵ |
| تفکیک وابستگی به Host: Learning | ۴۴ |
| تفکیک وابستگی به Host: Knowledge | ۹ |
| تفکیک وابستگی به Host: Research | ۳ |
| تفکیک وابستگی به Host: Autonomous Engineering | ۱۶ |
| یال‌های Host composition | ۲۷۱ |
| محل‌های dynamic import | ۲۸ |
| محل‌های حساس به مسیر/runtime | ۴۷۵ |
| نقض مرز import داخل بسته‌ها | ۰ |
| خطاهای قرارداد Database | ۰ |
| خطاهای parse | ۰ |
| خطاهای manifest مالکیت | ۰ |
| نقض ادعای standalone | ۰ |

**سه وابستگی مستقیم بین ماژول‌ها همچنان باقی است:**
- Research → Knowledge در `app/chat_research.py`
- Learning → LLM Runtime در `app/learning_capabilities.py`
- Learning → Knowledge در `app/learning_review_channels.py`

**تفسیر:** ۷۲ وابستگی ماژول به Host هنوز نقض معماری محسوب می‌شوند، حتی اگر تعداد نقض‌های داخل پوشه‌های `app/modules` صفر باشد. تا حذف این ۷۲ وابستگی و سه وابستگی بین‌ماژولی، استقلال کامل تأیید نمی‌شود. این ممیزی هنوز تمام مالکیت مستندات، تست‌ها و ابزارهای عملیاتی را پوشش معنایی کامل نداده است؛ ۸۳ و ۳۶ فقط baseline قابل‌بازتولید همین resolver هستند.

**وضعیت پذیرش:** هر ۱۷ ماژول همچنان `standalone = false` باقی می‌مانند.


## ممیزی سراسری پس از انتقال مالکیت فایل‌ها — ۲۰۲۶-۱۲-۰۴

**SHA ممیزی:** `d010cffe45c61458569eb849aac72f8a0056a9d2`  
**Workflow:** `Module Isolation Audit`، run `47303663819`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15824569164`.

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۴۷۷ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشهٔ مالک | ۰ |
| فایل‌های Legacy دامنه‌ای در Host | ۰ |
| وابستگی Legacy ماژول به Host | ۰ |
| وابستگی کاندید مستقیم بین ماژول‌ها | ۰ |
| نقض مرز import ماژول‌ها | ۰ |
| نقض مرز UI ماژول‌ها | ۰ |
| خطاهای قرارداد Database | ۰ |
| خطاهای manifest مالکیت | ۰ |
| خطاهای parse | ۰ |
| نقض ادعای standalone | ۰ |
| یال‌های Host composition | ۲۲۰ |
| فایل‌های دارای محل dynamic import | ۹۱ |
| فایل‌های دارای محل حساس به مسیر/runtime | ۵۰۴ |

هر ۱۷ ماژول در ممیزی قرارداد دیتابیس، manifest و تست بسته‌بندی مستقل، وضعیت `standalone = true` و نتیجهٔ موفق دارند. تعداد محل‌های dynamic import و path-sensitive صرفاً شمارش محل‌های نیازمند بازبینی است و به‌تنهایی به معنی نقض مرز نیست؛ نقض‌های کشف‌شده در این ممیزی صفر هستند.

این نتیجه، انتقال مالکیت و مرزهای import/UI را تأیید می‌کند؛ اما جایگزین تست کامل integration، آزمون بازیابی state/checkpoint/lock روی سیستم‌عامل هدف، یا پذیرش عملیاتی روی میزبان نهایی نیست. وضعیت این موارد باید بر اساس اجرای CI و شواهد عملیاتی جداگانه ثبت شود.


## ممیزی سراسری مالکیت و وابستگی‌ها — ۲۰۲۶-۱۲-۰۴

**SHA مبنا:** `66dd74615190f67322387a330c7f97336ca8243a`  
**شاخه:** `refactor/independent-module-layout`  
**Workflow:** `Module Isolation Audit`، run `47317722222`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15830109868`.

این snapshot پس از اصلاح resolver مالکیت تهیه شده است. در نسخهٔ قبلی، تعدادی از تست‌ها و اسکریپت‌های اختصاصی ماژول‌ها به اشتباه Host محسوب می‌شدند؛ بنابراین صفر بودن فایل‌های خارج از پوشهٔ مالک در آن snapshot قابل اتکا نبود.

### شاخص‌های اصلی

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۴۸۰ |
| فایل‌های Python بررسی‌شده در تحلیل AST | ۱٬۱۸۳ |
| فایل‌های غیر Python در inventory | ۲۹۶ |
| فایل‌های بی‌مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های متعلق به ماژول‌ها خارج از پوشهٔ مالک | ۲۶۳ |
| فایل‌های Legacy کد Python متعلق به ماژول‌ها در ریشهٔ Host | ۰ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| یال‌های import ایستا و پویا | ۶٬۰۵۲ |
| یال‌های Host composition | ۱۵۵ |
| وابستگی‌های کاندید بین‌ماژولی | ۲۴ |
| نقض import در کد داخل بسته‌های ماژولی | ۰ |
| خطاهای قرارداد manifest دیتابیس | ۰ |
| خطاهای parse | ۰ |
| محل‌های dynamic import | ۹۱ فایل |
| تعداد فراخوانی dynamic import | ۱۱۱ |
| هدف‌های dynamic import قابل resolve | ۸۲ |
| فراخوانی‌های dynamic import با هدف غیرثابت | ۲۹ |
| dynamic import حل‌نشده در کد ماژول‌ها | ۱ مورد، در allowlist |
| محل‌های بارگذاری فایل با `spec_from_file_location` | ۸ |
| محل‌های حساس به مسیر/runtime | ۵۰۷ فایل |
| تعداد رخداد markerهای حساس به مسیر/state | ۵٬۸۸۹ |
| ماژول‌های دارای `standalone = true` | ۰ از ۱۷ |

### تفکیک ۲۶۳ فایل خارج از پوشهٔ مالک

| نوع | تعداد |
|---|---:|
| تست‌های ماژول‌ها در ریشهٔ `tests/` | ۲۰۱ |
| اسکریپت‌های ماژول‌ها در ریشهٔ `scripts/` | ۶۲ |
| **جمع** | **۲۶۳** |

توزیع بر اساس مالک:

| مالک | تعداد |
|---|---:|
| Autonomous Engineering | ۱۰۱ |
| Learning | ۵۱ |
| Knowledge | ۲۱ |
| AI Learning | ۱۶ |
| Experience | ۱۲ |
| LLM Runtime | ۹ |
| Storage | ۹ |
| Task Runtime | ۷ |
| Cloud Resources | ۷ |
| Research | ۶ |
| Quality | ۵ |
| Sandbox | ۵ |
| Platform Adapters | ۴ |
| Chat | ۴ |
| Cloud Quota | ۳ |
| Self Improvement | ۲ |
| Programming | ۱ |
| **جمع** | **۲۶۳** |

### تفکیک وابستگی‌ها

۲۴ وابستگی کاندید بین‌ماژولی همگی از فایل‌های تست خارج از بسته‌ها استخراج شده‌اند؛ هیچ‌کدام از کد اجرایی داخل `app/modules` نیستند.

همچنین ۶۶۷ یال import از فایل‌های تست و اسکریپت ماژول‌ها به Host شناسایی شده است:
- تست‌ها: ۶۴۶ یال.
- اسکریپت‌ها: ۲۱ یال.
- کد اجرایی Legacy در ریشهٔ `app/`: صفر یال.

این ۶۶۷ یال را نباید با ۲۴ وابستگی بین‌ماژولی یکی دانست. آن‌ها نشان می‌دهند تست‌ها و ابزارهای بیرون بسته هنوز به facadeها یا adapterهای Host وابسته‌اند. این وابستگی‌ها باید بررسی شوند تا تست‌های داخلی به API خود ماژول منتقل و تست‌های واقعی Host به‌صورت black-box باقی بمانند.

### تفکیک همهٔ فایل‌های tracked بر اساس نوع

| دسته | تعداد |
|---|---:|
| Source و سایر فایل‌ها | ۶۸۶ |
| تست‌ها | ۴۳۱ |
| اسکریپت‌ها | ۱۲۹ |
| مستندات | ۱۴۰ |
| تنظیمات | ۶۸ |
| Assets | ۲۳ |
| داده و fixture | ۳ |
| **جمع** | **۱٬۴۸۰** |

تمام ۱٬۴۸۰ فایل در inventory دارای مالک هستند. ۲۹۶ فایل غیر Python در این snapshot از نظر مسیر، نوع و مالکیت طبقه‌بندی شده‌اند؛ محتوای همهٔ این فایل‌ها هنوز به‌صورت معنایی و زبان‌ویژه ممیزی نشده است. بنابراین تکمیل inventory به معنی پایان بررسی محتوای PowerShell، C#, SQL، JSON، YAML، TOML، مستندات و سایر فایل‌های غیر Python نیست.

### dynamic import و مسیرهای runtime

از ۱۱۱ فراخوانی پویا، ۸۲ هدف ثابت و قابل resolve دارند. ۲۹ مورد هدف ثابت ندارند؛ تنها مورد حل‌نشده در کد داخل بسته، lazy exportهای داخلی Autonomous Engineering است که با دلیل مشخص allowlist شده است.

هشت محل `spec_from_file_location` نیز مسیر فایل را از متغیر یا عبارت محاسبه می‌کنند؛ عبارت مسیر هر هشت محل در artifact ثبت شده و باید در بازبینی runtime بررسی شود.

عدد ۵۰۷، تعداد فایل‌های دارای markerهای حساس به مسیر، دیتابیس، lock، checkpoint یا asset است؛ ۵٬۸۸۹ تعداد رخداد markerهاست و به معنی تعداد خطا یا مسیر ناسازگار قطعی نیست.

### وضعیت استقلال

تمام ۱۷ فایل `module.toml` اکنون `standalone = false` دارند. تست بسته‌بندی مستقل و تست‌های ماژولی موفق، به‌تنهایی استقلال کامل از Host، جداسازی دیتابیس، migration بدون اتلاف داده یا ارتباط بیرونی نسخه‌دار را اثبات نمی‌کنند.

**نتیجهٔ این مرحله:** مالکیت هر ۱٬۴۸۰ فایل مشخص شده و فایل بی‌مالک وجود ندارد. با این حال، ۲۶۳ تست و اسکریپت هنوز خارج از پوشهٔ مالک هستند؛ ۶۶۷ یال ارتباط تست‌ها و اسکریپت‌ها با Host، ۲۴ وابستگی بین‌ماژولی در تست‌ها و بررسی محتوایی ۲۹۶ فایل غیر Python همچنان باز هستند. این snapshot مجوز فعال‌کردن `standalone` یا ادغام در `main` نیست.


## ممیزی اصلاح‌شده — SHA `68fe439f26cb2c0a7609f42a14afcab73cc95b7b`

**زمان اجرا:** ۲۰۲۶-۱۲-۰۴، workflow `Module Isolation Audit`، run `47396093234`، نتیجهٔ موفق.  
**Artifact:** `module-isolation-audit`، شناسهٔ `15871808950`، schema version 5. این snapshot جایگزین اعداد ممیزی قبلی همین سند است.

### اعداد تأییدشده

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۴۹۰ |
| فایل‌های Python در inventory تحلیل AST | ۱٬۱۹۱ |
| فایل‌های غیر Python | ۲۹۸ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشهٔ مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های Legacy متعلق به ماژول‌ها در Host | ۰ |
| وابستگی‌های کاندید بین‌ماژولی | ۰ |
| نقض مرز import ماژول‌ها | ۰ |
| importهای Host از کد اجرایی داخل ماژول‌ها | ۰ |
| یال‌های Host composition | ۲۲۸ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| یال‌های import ایستا/پویا | ۶٬۰۹۰ |
| محل‌های dynamic import | ۹۱ |
| فراخوانی‌های dynamic import | ۱۱۱ |
| هدف‌های dynamic import قابل resolve | ۸۲ |
| فراخوانی‌های dynamic با هدف غیرثابت | ۲۹ |
| dynamic import حل‌نشده در کد ماژول‌ها | ۱ مورد، در allowlist |
| موارد dynamic import حل‌نشدهٔ بدون مجوز | ۰ |
| محل‌های `spec_from_file_location` | ۸ |
| نقض مرز در بارگذاری پویا | ۰ |
| محل‌های حساس به مسیر/runtime | ۵۱۰ |
| رخداد markerهای حساس به مسیر/state | ۵٬۹۰۹ |
| خطاهای قراردادهای Database | ۰ |
| خطاهای parse | ۰ |
| تست‌های ماژولی با import غیرپکیجی به Host | ۰ |
| تست‌های ماژولی با import به Host | ۰ |
| اسکریپت‌های ماژولی با import به Host | ۰ |

### دسته‌بندی فایل‌های tracked

| دسته | تعداد |
|---|---:|
| Source و سایر فایل‌ها | ۶۸۷ |
| تست‌ها | ۴۳۳ |
| اسکریپت‌ها | ۱۳۵ |
| مستندات | ۱۴۱ |
| تنظیمات | ۶۸ |
| Assets | ۲۳ |
| داده و fixture | ۳ |
| **جمع** | **۱٬۴۹۰** |

### وضعیت استقلال

در snapshot اولیه فقط ماژول `quality` مقدار `standalone = true` داشت؛ این مقدار بدون گیت‌های کامل معتبر نبود. در commitهای بعدی تمام ۱۷ ماژول به‌صورت محافظه‌کارانه `standalone = false` شدند تا هیچ ادعای استقلال تأییدنشده باقی نماند.

### محدودیت‌های باقی‌مانده

- ۲۹ فراخوانی dynamic با هدف غیرثابت و ۵۱۰ فایل دارای marker مسیر/state باید از نظر runtime بررسی شوند؛ این اعداد محل بازبینی‌اند، نه تعداد خطاهای قطعی.
- ۲۹۸ فایل غیر Python از نظر مالکیت و نوع طبقه‌بندی شده‌اند؛ محتوای همهٔ آن‌ها هنوز ممیزی معنایی زبان‌ویژه نشده است.
- استقلال واقعی هر ماژول نیازمند نصب از بستهٔ مستقل، اجرای runtime بدون Host و سایر ماژول‌ها، تست قراردادهای بیرونی و آزمون migration سازگار و قابل‌بازگشت state است.
- job مستقل Autonomous Engineering هنوز ناموفق است. بخشی از تست‌های منتقل‌شده به فایل‌های Host/workflow وابسته‌اند و باید از تست‌های بسته‌ای جدا شوند؛ همچنین چند مسیر تست و import در اجرای package-only نیازمند اصلاح‌اند.

**نتیجه:** مالکیت و مرزهای import در این ممیزی سبز هستند، اما معیارهای runtime، بسته‌بندی واقعی، migration داده و قرارداد ارتباط بیرونی هنوز کامل نیستند. هیچ ماژولی در این snapshot مستقل اعلام نمی‌شود.


## بازبینی معنایی Host adapters — 2026-12-05

ممیزی قبلی مالکیت فایل، همهٔ مسیرهای `app/host/` را به‌درستی از نظر مسیر Host-owned می‌شمرد، اما این طبقه‌بندی به‌تنهایی ثابت نمی‌کند که فایل صرفاً composition است. بررسی کد نشان داد چند adapter منطق دامنه و application service را در Host نگه داشته‌اند؛ بنابراین صفر بودن `legacy_host_file_count` به‌معنای پاک بودن Host از منطق دامنه نیست.

در این بازبینی، ۸۳ فایل Python زیر `app/host/adapters/` وجود داشت. ۱۷ فایل زیر به‌عنوان موارد تأییدشدهٔ دارای منطق دامنه/سرویس در ممیزی معنایی ثبت شدند:

| فایل فعلی | مالک مقصد | منطق باقی‌مانده |
|---|---|---|
| `learning/curriculum_tasks.py` | Learning | تولید curriculum، اعتبارسنجی منبع، release ledger و orchestration |
| `learning/browser_learning.py` | Learning | چرخهٔ دوره، lease، زمان‌بندی و browser learning |
| `learning/review_tasks.py` | Learning | بازبینی candidate و sandbox review |
| `learning/learning_tasks.py` | Learning | چرخهٔ task، escalation و cancellation |
| `learning/candidate_channels.py` | Learning | رزرو channel و ذخیرهٔ نتیجه |
| `learning/candidate_experiences.py` | Learning | منطق ارتباط شکست آزمون/channel با experience |
| `learning/candidate_routes.py` | Learning | اعتبارسنجی و orchestration چرخهٔ candidate |
| `learning/curriculum_evolution.py` | Learning | تولید و بازبینی پیشنهاد curriculum |
| `learning/durable_budget.py` | Learning | رزرو و حسابداری بودجهٔ یادگیری |
| `learning/recommendations.py` | Learning | سیاست و انتخاب پیشنهادهای یادگیری |
| `learning/review_adapters.py` | Learning | سیاست و اجرای provider بازبینی |
| `learning/review_routes.py` | Learning | رفتار API و انتقال وضعیت review |
| `learning/spaced_repetition.py` | Learning | زمان‌بندی مرور و وضعیت spaced repetition |
| `knowledge/lifecycle.py` | Knowledge | سیاست بازبینی، آمادگی و ارتقای candidate |
| `knowledge/verification_tasks.py` | Knowledge | سیاست verification، اعتبارسنجی harness و اجرای task |
| `research/chat.py` | Research | تصمیم‌گیری research، retrieval، synthesis و بررسی شواهد |
| `autonomous_engineering/router.py` | Autonomous Engineering | dispatch، سیاست وضعیت و orchestration کنترل |

این فهرست اکنون در `scripts/module_migration/audit.py` به‌صورت `HOST_DOMAIN_LOGIC_CANDIDATES` ثبت می‌شود. ممیزی نسخهٔ ۶ تعداد این موارد را جداگانه گزارش می‌کند و تا زمانی که فهرست خالی نشود، موفق محسوب نمی‌شود. این ۱۷ مورد فقط موارد تأییدشدهٔ فعلی‌اند؛ بقیهٔ adapterها نیز باید پیش از اعلام استقلال هر ماژول از نظر composition-only بودن بررسی شوند.

وضعیت پذیرش در این تاریخ: **مهاجرت این ۱۷ مورد انجام نشده است؛ هیچ‌یک از ۱۷ ماژول هنوز standalone تأیید نشده‌اند؛ ادغام در main مجاز نیست.**



## ممیزی اجرایی شاخه — ۲۰۲۶-۱۲-۰۵

### تثبیت مرجع Git

- SHA شاخه در شروع ممیزی: `7512ecc5b7d4d5881f5c29581d9619137eca7650`.
- SHA شاخه پس از اصلاح workflow ممیزی: `7329fc27a08e2711074376396f7431f444c0fdd5`.
- commit اصلاح workflow: [`7329fc2`](https://github.com/cognitive-kernel/Personal-AI-assistant/commit/7329fc27a08e2711074376396f7431f444c0fdd5).
- درخت Git شاخه شامل ۱٬۶۵۲ entry (شامل پوشه‌ها) و ۱٬۴۹۱ فایل tracked است.
- ممیزی schema v6 در اجرای PR شمارهٔ ۹۰۵ روی merge commit `a151181b3ee8ccbf15005c388629d08af22f3260` انجام شده است؛ این SHA با head شاخه یکی نیست. بنابراین اعداد زیر baseline نزدیک و قابل انتساب به snapshot ادغام PR هستند، نه ادعای ممیزی exact-head برای SHA شاخه.
- اجرای ممیزی push برای SHA شاخهٔ `7329fc27a08e2711074376396f7431f444c0fdd5` با run شمارهٔ [47496521420](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47496521420) آغاز شده است؛ نتیجه باید پس از پایان run ثبت شود.

### نتایج ممیزی schema v6

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۴۹۱ |
| فایل‌های Python اسکن‌شده | ۱٬۱۹۲ |
| فایل‌های غیر Python | ۲۹۸ |
| ورودی‌های manifest مالکیت صریح | ۶۴۲ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشهٔ مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های Legacy ماژولی در Host طبق resolver مسیر | ۰ |
| وابستگی کاندید بین‌ماژولی | ۰ |
| یال‌های import ایستا/پویا | ۶٬۰۹۹ |
| نقض مرز import در بسته‌های ماژولی | ۰ |
| یال‌های Legacy ماژول به Host | ۰ |
| یال‌های Host composition | ۲۳۰ |
| محل‌های dynamic import | ۹۱ |
| فراخوانی‌های dynamic import | ۱۱۱ |
| فراخوانی‌های dynamic با هدف غیرثابت | ۲۹ |
| هدف‌های dynamic قابل resolve | ۸۲ |
| dynamic import حل‌نشده در بسته‌ها | ۱ مورد، در allowlist |
| محل‌های `spec_from_file_location` | ۸ |
| نقض مرز در بارگذاری پویا | ۰ |
| فایل‌های UI ماژولی | ۲۱ |
| نقض مرز UI | ۰ |
| محل‌های حساس به مسیر/runtime | ۵۱۱ |
| رخداد markerهای مسیر/state | ۵٬۹۲۵ |
| خطاهای parse | ۰ |
| خطاهای قرارداد Database | ۰ |
| ادعاهای standalone فعال | ۰ |

### پوشش مالکیت فایل‌ها

| دسته | تعداد |
|---|---:|
| Source و سایر فایل‌ها | ۶۸۷ |
| تست‌ها | ۴۳۴ |
| اسکریپت‌ها | ۱۳۵ |
| مستندات | ۱۴۱ |
| تنظیمات | ۶۸ |
| Assets | ۲۳ |
| داده و fixture | ۳ |
| **جمع** | **۱٬۴۹۱** |

همهٔ ۱٬۴۹۱ فایل tracked در inventory دارای مالک‌اند و هیچ فایل ماژولی خارج از پوشهٔ مالک گزارش نشده است. این نتیجه، صحت resolver و manifest مالکیت را در این snapshot نشان می‌دهد؛ جایگزین بازبینی محتوایی تمام فایل‌های غیر Python یا بررسی معنایی تمام adapterهای Host نیست.

### موارد باز Host و Runtime

ممیزی schema v6 همچنان ۱۷ فایل دارای منطق دامنه/سرویس در Host را گزارش می‌کند. این موارد تا انتقال منطق به بستهٔ مالک و تبدیل فایل Host به composition adapter واقعی، مانع پذیرش‌اند:

- Learning: `browser_learning.py`، `candidate_channels.py`، `candidate_experiences.py`، `candidate_routes.py`، `curriculum_evolution.py`، `curriculum_tasks.py`، `durable_budget.py`، `learning_tasks.py`، `recommendations.py`، `review_adapters.py`، `review_routes.py`، `review_tasks.py`، `spaced_repetition.py`.
- Knowledge: `lifecycle.py` و `verification_tasks.py`.
- Research: `chat.py`.
- Autonomous Engineering: `router.py`.

۲۹ فراخوانی dynamic با هدف غیرثابت و ۵۱۱ فایل دارای markerهای مسیر/state هنوز نیازمند بررسی runtime هستند؛ این اعداد شمارندهٔ نقاط بازبینی‌اند، نه ۲۹ یا ۵۱۱ خطای اثبات‌شده. هشت محل بارگذاری فایل پویا نیز باید با مسیر واقعی و ریشهٔ مجازشان بررسی شوند.

### قرارداد دیتابیس و وضعیت ماژول‌ها

هر ۱۷ ماژول در schema v6 دارای manifest قابل parse، README، requirements، pyproject، تست بسته‌بندی، adapter دیتابیس اختصاصی، مسیر تنظیمات DB و تست DB است؛ تعداد خطاهای گزارش‌شده در گیت ساختاری Database صفر است. این گیت ساختاری به‌تنهایی آزمون migration واقعی، rollback، حفظ داده، بازیابی checkpoint/lock یا fail-closed روی schema ناشناخته را اثبات نمی‌کند.

تمام ۱۷ manifest در head بررسی‌شده مقدار `standalone = false` دارند. هیچ ماژولی صرفاً به دلیل سبز بودن تست بسته‌بندی یا صفر بودن نقض import نباید فعال شود.

### شواهد CI روی merge commit مربوط به PR #905

- [Independent Module Tests — run 47485653265](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47485653265): موفق؛ هر ۱۷ job ماژولی و job کشف ماژول‌ها موفق بوده‌اند.
- [Module Isolation Audit — run 47485653264](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47485653264): ناموفق؛ تولید گزارش انجام شد، اما گیت نهایی به دلیل باقی‌ماندن ۱۷ مورد Host domain logic با exit code 1 متوقف شد.
- [Tests — run 47485653296](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47485653296): ناموفق؛ ۲٬۷۱۳ تست موفق، ۲ تست ناموفق، ۱۸ skipped و ۸۳ deselected. دو شکست در `tests/test_learning_factual_api_e2e.py::test_learning_api_to_worker_persists_factual_claim_with_provenance` و `tests/test_learning_factual_integration.py::test_factual_claim_persistence_does_not_attach_unmatched_source_quotes` ثبت شده‌اند.
- Node Runtime Validation، Dependency Audit، Sandbox integration CI و CodeQL روی همان merge commit موفق بوده‌اند.
- نتیجهٔ فوق متعلق به merge commit اجرای PR است و تا اجرای مجدد روی SHA نهایی شاخه، گواهی exact-head محسوب نمی‌شود.

**تصمیم پذیرش:** استقلال هیچ‌یک از ۱۷ ماژول تأیید نشده است. انتقال ۱۷ مورد Host domain logic، بررسی کامل adapterهای باقیمانده، رفع دو شکست تست، ممیزی dynamic/path runtime، اثبات migration/rollback و اجرای CI سبز روی exact head همچنان الزامی است. ادغام در `main` تا تکمیل این موارد ممنوع است.


## بازاجرای ممیزی روی شاخه — ۲۰۲۶-۱۲-۰۵

این snapshot پس از commitهای اصلاح parser و آماده‌سازی تست HTTP ثبت شده است.

- SHA کد ممیزی‌شده: `d4a05a391eacc53f3494ba3ecdc942c731f85be6`.
- اجرای ممیزی: [Module Isolation Audit — run 47497343448](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47497343448).
- فایل JSON ممیزی با موفقیت تولید و به‌عنوان artifact ذخیره شد؛ exit code نهایی ۱ به دلیل گیت پذیرش و باقی‌ماندن ۱۷ مورد منطق دامنه در Host است، نه شکست تولید فایل.
- شمارنده‌ها در این اجرا: ۱٬۴۹۱ فایل tracked، صفر فایل بی‌صاحب، صفر فایل ماژولی بیرون از پوشه مالک، ۱٬۱۹۲ فایل Python، ۶٬۰۹۹ یال import، صفر وابستگی کاندید بین‌ماژولی، صفر نقض مرز import، ۲۳۰ یال composition در Host، ۹۱ محل dynamic import، ۲۹ فراخوانی dynamic با هدف غیرثابت، ۵۱۱ فایل دارای marker مسیر/runtime، صفر خطای parse، ۱۷ قرارداد DB معتبر و صفر خطای قرارداد DB.
- ۱۷ مورد منطق دامنه Host همچنان بدون انتقال‌اند: `app/host/adapters/autonomous_engineering/router.py`؛ `app/host/adapters/knowledge/lifecycle.py`؛ `app/host/adapters/knowledge/verification_tasks.py`؛ `app/host/adapters/research/chat.py`؛ و ۱۳ فایل Learning شامل `browser_learning.py`، `candidate_channels.py`، `candidate_experiences.py`، `candidate_routes.py`، `curriculum_evolution.py`، `curriculum_tasks.py`، `durable_budget.py`، `learning_tasks.py`، `recommendations.py`، `review_adapters.py`، `review_routes.py`، `review_tasks.py` و `spaced_repetition.py`.
- همهٔ ۱۷ ماژول همچنان `standalone = false` هستند. `learning/module.toml` هنوز سه مورد `transport = "host-port"` برای `capability_database`، `learning_value_metrics` و `task_dispatch` دارد.

### اصلاحات اخیر

- `b27a5c6`: parser شواهد Learning جداکننده‌های newline ذخیره‌شده به شکل escaped را نیز می‌پذیرد؛ این باگ مانع استخراج source و بازگشت زودهنگام با صفر claim بود.
- `d4a05a3`: تست API/worker برای مسیر Knowledge، adapter تستی موجود را قبل از اجرای worker نصب می‌کند؛ هیچ assertion یا سطح سخت‌گیری تست تغییر نکرده است.

### وضعیت CI پس از اصلاحات

در زمان ثبت این بخش، اجرای کامل تست و Independent Module Tests هنوز در حال اجرا/صف است؛ نتیجهٔ نهایی آن‌ها باید جداگانه از Actions تأیید شود. گیت Module Isolation Audit همچنان به‌درستی به علت ۱۷ مورد Host domain logic قرمز است. این snapshot به معنی پذیرش استقلال هیچ ماژولی نیست.


## مرحلهٔ انتقال Reviewer در Learning — ۲۰۲۶-۱۲-۰۵

- SHA مرجع این snapshot: `e85185d8f90e1791e2097983f1b92e8353da977a`.
- پیاده‌سازی `review_adapters.py` از `app/host/adapters/learning/` به `app/modules/learning/infrastructure/review_adapters.py` منتقل شد.
- فایل Host قدیمی حذف شد؛ facade ریشهٔ `app/learning_review_adapters.py` اکنون فقط API ماژول Learning را بازصادرات می‌کند.
- وابستگی اجرای reviewer محلی به `app.ollama` حذف شد. ماژول از قرارداد HTTP خود Ollama یعنی `POST /api/chat` استفاده می‌کند؛ مقصد فقط loopback با پورت صریح ۱۱۴۳۴ است، proxy محیطی و redirect غیرفعال‌اند، زمان انتظار و اندازهٔ پاسخ محدود است.
- قرارداد `ollama_reviewer` در `app/modules/learning/module.toml` ثبت شد؛ نسخهٔ قرارداد ۱، endpoint برابر `/api/chat` و fallback برابر `reviewer_unavailable` است.
- تست‌های انتخاب reviewer و امنیت provider خارجی حفظ شدند و تست‌های جدید برای درخواست HTTP محلی، بستن proxy، محدودیت پاسخ و رد مقصدهای غیرمجاز افزوده شدند.
- commitهای این مرحله: انتقال `5d744f6`، facade `634ba14`، حذف Host `0d3d129`، مالکیت فایل `969bb6a`، قرارداد manifest `6df8431`، تست HTTP `6609e17` و سخت‌سازی پورت `8973d61` و `e85185d`.
- ممیزی exact-head برای SHA فوق: [Module Isolation Audit — run 47500037145](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47500037145). نتیجه: ۱٬۴۹۱ فایل tracked، صفر فایل بی‌مالک، صفر فایل ماژولی بیرون از پوشهٔ مالک، ۶٬۰۹۸ یال import، صفر وابستگی کاندید بین‌ماژولی، صفر یال Legacy ماژول به Host، صفر نقض مرز import، صفر خطای parse و صفر خطای قرارداد DB. تعداد Host domain logic candidates از ۱۷ به **۱۶** کاهش یافت؛ شکست audit فقط به‌دلیل همین ۱۶ مورد باقی‌مانده است.
- تست مستقل Learning در run [47499925310](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47499925310) برای SHA قبلی `6609e17` موفق شد؛ job مستقل Learning و تست Host composition هر دو موفق بودند. تست‌های کامل روی SHAهای جدیدتر هنگام ثبت این گزارش هنوز در حال اجرا هستند و تا پایان آن‌ها نتیجهٔ سبز اعلام نمی‌شود.
- `standalone = false` برای Learning حفظ شد؛ انتقال یک adapter به‌تنهایی اثبات‌کنندهٔ استقلال کامل ماژول نیست.

### مانع مرحلهٔ بعد

فایل‌های `candidate_channels.py` و `candidate_experiences.py` مستقیماً از جداول و connection متعلق به پایگاه‌دادهٔ قدیمی Host استفاده می‌کنند؛ دومی علاوه بر آن به ثبت Experience وابسته است. پایگاه‌دادهٔ مستقل Learning در حال حاضر فقط migrationهای ثبت semantic review و chat candidates را دارد و هنوز schema لازم برای ledger کانال و candidateهای قدیمی را مالک نیست. انتقال این دو فایل بدون انتقال schema و داده یا ایجاد قرارداد نسخه‌دار بین‌ماژولی، صرفاً جابه‌جایی ظاهری خواهد بود؛ بنابراین آن‌ها در فهرست ۱۶ مورد باز باقی می‌مانند.


## مرحلهٔ انتقال Curriculum Evolution — ۲۰۲۶-۱۲-۰۵

- سرویس دامنه‌ای `curriculum_evolution.py` از Host به `app/modules/learning/application/curriculum_evolution.py` منتقل شد.
- Host adapter اکنون فقط DB و source-sync را composition می‌کند و سه API عمومی را بازصادر می‌کند.
- منطق proposal و تصمیم انسانی در ماژول قرار دارد؛ ماژول مستقیماً Host را import نمی‌کند.
- این مرحله هنوز پورت DB و task-dispatch تزریق‌شده از Host دارد؛ بنابراین حذف وابستگی Host-port هنوز انجام نشده و Learning همچنان standalone نیست.
- commitها: انتقال سرویس `5846b6c`، تبدیل adapter به composition `05eb660`، ثبت مالکیت `4f7afae`، تکمیل wiring مربوط به source-sync `4e7d959`.
- اجرای CI برای تأیید تست‌ها و ممیزی exact-head باید روی commit نهایی این مرحله بررسی شود.


## مرحلهٔ انتقال Recommendations در Learning — ۲۰۲۶-۱۲-۰۵

- منطق رتبه‌بندی پیشنهادها از Host به `app/modules/learning/application/recommendations.py` منتقل شد.
- مصرف بازبینی معنایی اکنون مستقیماً از سرویس assessment-review متعلق به Learning است؛ import به facade میزبان حذف شد.
- Host adapter فقط پورت DB را composition می‌کند و تابع عمومی را بازصادر می‌کند.
- مالکیت فایل و capability manifest و README به‌روز شد؛ گیت ممیزی نیز با تست صریح composition-only بودن adapter اصلاح شد.
- commitها: انتقال `34f31f8`، adapter `55814fd`، مالکیت `9ffbf87` و ثبت قابلیت/ممیزی در commitهای بعدی.
- وابستگی DB هنوز Host-port است؛ این انتقال منطق دامنه را از Host خارج می‌کند اما استقلال standalone را اثبات نمی‌کند.


## مرحلهٔ انتقال Browser Learning — ۲۰۲۶-۱۲-۰۵

- چرخهٔ دوره و درس، lease پایدار worker، heartbeat، recovery، retry محدود و تعامل CDP به `app/modules/learning/application/browser_learning.py` منتقل شد.
- Host adapter فقط پورت DB را تنظیم و پیاده‌سازی ماژول را بازصادر می‌کند؛ facade قدیمی و API عمومی حفظ شده‌اند.
- تست‌های موجود Browser Learning همچنان منبع پذیرش‌اند؛ ممیزی، مسیر composition-only را از فهرست منطق دامنهٔ Host خارج می‌کند.
- commitها: انتقال `0c59434`، composition `8f000a6`، مالکیت `1e17eed` و ثبت manifest/ممیزی در commitهای بعدی.
- lease و داده‌های دوره هنوز از DB قدیمی Host استفاده می‌کنند؛ standalone فعال نمی‌شود تا schema و transport مستقل شوند.


## مرحلهٔ انتقال Spaced Repetition — ۲۰۲۶-۱۲-۰۵

- سرویس ثبت مرور، محاسبه و ذخیرهٔ schedule، تاریخچه و مرورهای موعدرسیده به `application/spaced_repetition.py` منتقل شد.
- الگوریتم قطعی در `domain/spaced_repetition.py` باقی ماند؛ Host adapter فقط DB port را تنظیم و API ماژول را بازصادر می‌کند.
- تست‌های موجود `tests/test_spaced_repetition.py` همچنان معیار رفتار هستند.
- commitها: انتقال `d71a770`، composition `54ba4b0`، مالکیت `eceadd1` و ثبت ممیزی/مستندات در commitهای بعدی.
- داده‌های path/topic و review هنوز از DB قدیمی Host خوانده می‌شوند؛ standalone غیرفعال می‌ماند.


## مرحلهٔ انتقال Durable Budget — ۲۰۲۶-۱۲-۰۵

- رزرو idempotent بودجهٔ هر job و سقف روزانهٔ global به `application/durable_budget.py` منتقل شد.
- Host adapter فقط DB port را تزریق می‌کند؛ API و تست‌های `tests/test_learning_durable_budget.py` حفظ شده‌اند.
- fencing مربوط به lease هنوز از context ساختاری worker دریافت می‌شود و schema بودجه هنوز در DB قدیمی است؛ این مرحله به معنی استقلال task-runtime یا storage نیست.
- commitها: انتقال `19c0df6`، composition `24a6860`، مالکیت `c358b6a` و ثبت ممیزی/مستندات در commitهای بعدی.


## مرحلهٔ انتقال Candidate Channels — ۲۰۲۶-۱۲-۰۵

- رزرو idempotent کانال‌های research/peer/sandbox، fencing با attempt generation، immutable completion و اعتبارسنجی نتیجه به `application/candidate_channels.py` منتقل شد.
- وابستگی import-time به `TaskContext` حذف شد و ورودی lease به‌صورت structural دریافت می‌شود؛ Host adapter فقط DB را composition می‌کند.
- تست‌های موجود `tests/test_learning_candidate_channels.py` حفظ شده‌اند.
- commitها: انتقال `dbd29e1`، composition `fa66dbc`، مالکیت `391ca4a` و ثبت ممیزی/مستندات در commitهای بعدی.
- ledger هنوز از DB قدیمی استفاده می‌کند و fencing به قرارداد HTTP مستقل Task Runtime منتقل نشده است.


## ممیزی مجدد روی SHA فعلی شاخه — ۲۰۲۶-۱۲-۰۵

### مبنای اجرا

- SHA دقیق: `654844ff30ba841fcc308203713da7f0e2770434` (شاخه `refactor/independent-module-layout`).
- گزارش ممیزی: [run 47525521066](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47525521066).
- artifact: [module-isolation-audit.zip](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47525521066/artifacts/15934023931).
- تست کامل پروژه: [run 47525521030](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47525521030)؛ jobهای Linux و Windows موفق‌اند.
- تست‌های خود audit موفق‌اند؛ مرحله تولید گزارش نیز موفق بوده است. گیت نهایی audit با exit code 1 متوقف شده، چون هفت مورد منطق دامنه در Host باقی است.

### شمارنده‌های exact-head

| شاخص | نتیجه |
|---|---:|
| فایل tracked | ۱٬۵۱۰ |
| فایل Python | ۱٬۲۱۱ |
| فایل غیر Python | ۲۹۸ |
| ورودی مالکیت صریح | ۶۵۲ |
| فایل بی‌مالک | ۰ |
| فایل ماژولی خارج از پوشه مالک | ۰ |
| خطای manifest مالکیت | ۰ |
| یال import ایستا/پویا | ۶٬۱۹۵ |
| محل dynamic import / تعداد فراخوانی | ۹۶ / ۱۱۶ |
| فراخوانی dynamic با هدف غیرثابت/حل‌نشده | ۲۹ |
| محل `spec_from_file_location` | ۸ |
| فایل حساس به مسیر/runtime / تعداد marker | ۵۲۲ / ۵٬۹۸۶ |
| وابستگی کاندید بین‌ماژولی | ۰ |
| یال Legacy ماژول به Host | ۰ |
| نقض مرز import | ۰ |
| یال composition در Host | ۲۵۴ |
| فایل UI ماژولی / نقض مرز UI | ۲۱ / ۰ |
| خطای parse | ۰ |
| قرارداد ساختاری DB / خطا | ۱۷ / ۰ |
| ادعای standalone فعال | ۰ |
| منطق دامنه Host | ۷ |

### فهرست دقیق موارد باز Host

1. `app/host/adapters/autonomous_engineering/router.py` — مالک: `autonomous_engineering`.
2. `app/host/adapters/knowledge/lifecycle.py` — مالک: `learning`.
3. `app/host/adapters/learning/candidate_routes.py` — مالک: `learning`.
4. `app/host/adapters/learning/learning_tasks.py` — مالک: `learning`.
5. `app/host/adapters/learning/review_routes.py` — مالک: `learning`.
6. `app/host/adapters/learning/review_tasks.py` — مالک: `learning`.
7. `app/host/adapters/research/chat.py` — مالک: `research`.

هر هفت مورد باید با حفظ API عمومی لازم، انتقال کامل منطق دامنه، تست‌ها و مالکیت به بسته مقصد و تبدیل فایل Host به wiring صرف اصلاح شوند. انتقال سطحی یا facade که همچنان منطق را در Host نگه دارد قابل قبول نیست.

### وضعیت runtime و داده

۲۹ فراخوانی dynamic با هدف غیرثابت، ۸ محل بارگذاری فایل و ۵۲۲ فایل حساس به مسیر/runtime هنوز نیازمند بررسی معنایی‌اند. صفر بودن نقض‌های کشف‌شده در static audit به‌تنهایی اثبات نمی‌کند که مسیر state، lock، checkpoint، cache، تنظیمات و دیتابیس در اجرای واقعی به Host یا ماژول دیگری وابسته نیستند. قراردادهای ساختاری DB سبز هستند، اما migration/rollback/restore و حفظ داده باید جداگانه با fixture واقعی و تست‌های قابل بازتولید اثبات شوند.

### تصمیم پذیرش

تمام ۱۷ ماژول همچنان `standalone = false` هستند. تست کامل Linux و Windows روی این SHA سبز است، اما گیت معماری به دلیل هفت مورد Host قرمز است. هیچ تغییری به `main` منتقل نمی‌شود.

---

## ادامهٔ انتقال Learning به قرارداد بیرونی Task Runtime — ۲۰۲۶-۱۲-۰۵

در این مرحله وابستگی dispatch برای ایجاد و لغو taskهای Learning از Host-port به HTTP نسخه‌دار Task Runtime منتقل شد:

- `app/modules/learning/infrastructure/task_runtime_client.py` اکنون ایجاد task را از مسیر `POST /api/tasks/v1/managed` با قرارداد نسخهٔ ۱ انجام می‌دهد؛ parent task context و expected payload نیز به شکل schemaدار منتقل می‌شوند.
- لغو taskهای اصلی و recovery از endpointهای نسخه‌دار Task Runtime انجام می‌شود؛ مقصد غیرفعال یا غیرقابل‌دسترسی به نتیجهٔ `None` تبدیل می‌شود تا job ذخیره‌شده در Learning باقی بماند و در reconciliation بعدی صف‌بندی شود.
- `app/modules/learning/application/learning_service.py` دیگر برای dispatch و لغو task از `learning_tasks` Host-port استفاده نمی‌کند.
- `app/modules/learning/module.toml` وابستگی `task_dispatch` را به HTTP و endpoint نسخه‌دار تغییر داد؛ fallback صریح آن حفظ job در صف محلی برای reconciliation است.
- تست‌های client برای قرارداد HTTP، token، مسیرهای API، cancellation و رفتار degraded اضافه شدند؛ تست manifest نیز transport و fallback را کنترل می‌کند.
- تست ایزولهٔ بستهٔ Learning و تست ترکیب Host برای Learning در اجرای Independent Module Tests موفق شدند. اجرای کامل تست‌های Linux/Windows در زمان ثبت این snapshot هنوز در حال اجرا بود و نتیجهٔ نهایی باید از Actions تأیید شود.

### محدودیت باقی‌مانده

این انتقال فقط مرز dispatch را اصلاح می‌کند؛ فایل `app/host/adapters/learning/learning_tasks.py` هنوز منطق recovery، escalation و task handler را در Host نگه می‌دارد. وابستگی دیتابیس Learning نیز هنوز از Host port تأمین می‌شود و schemaهای موجود به دیتابیس خصوصی ماژول منتقل نشده‌اند. بنابراین Learning و سایر ماژول‌ها همچنان `standalone = false` می‌مانند.

ممیزی exact-head در SHA `f9d780212283da05e324aa3aa2d0184d2c214157` تعداد منطق دامنه Host را از ۷ به ۶ کاهش داد؛ کاهش یک مورد مربوط به طبقه‌بندی مستندشدهٔ Autonomous Engineering router به‌عنوان composition adapter بود، نه حذف یک قابلیت دامنه. ممیزی همچنان ناموفق است و هیچ ماژولی برای ادعای استقلال پذیرفته نشده است.

---

## ممیزی و اصلاحات پس از انتقال Task Runtime — ۲۰۲۶-۱۲-۰۵

### مبنای snapshot

- SHA شاخه هنگام ثبت: b30e1e8750cc1f81d899bba9f507b67863d63fa4.
- PR شمارهٔ ۹۰۵ هنوز باز و ادغام‌نشده است.
- این snapshot گزارش تکمیل مهاجرت نیست و هیچ ماژولی را مستقل اعلام نمی‌کند.

### اصلاحات واقعی انجام‌شده

- dispatch و cancellation در Learning از طریق HTTP نسخه‌دار Task Runtime انجام می‌شود؛ client در خود Learning ساخته و اعتبارسنجی می‌شود.
- برای اجرای monolith، Host فقط transport پروتکل HTTP را با ASGI به API داخلی Task Runtime متصل می‌کند؛ request construction، contract validation و fallback متعلق به Learning است. در deployment جداگانه، client از TASK_RUNTIME_API_BASE_URL و transport شبکه استفاده می‌کند.
- وابستگی learning_value_metrics از Host-port حذف شد؛ قابلیت اکنون مستقیماً از تابع pure و متعلق به learning/domain/cost_policy.py استفاده می‌کند.
- وابستگی runtime به HTTPX در pyproject.toml اعلام شد.
- در learning/module.toml فقط یک transport=host-port باقی است: capability_database.

### شواهد ممیزی exact-head

- [Module Isolation Audit — run 47556848100](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47556848100): ناموفق؛ ۶ مورد Host domain logic باقی است.
- شمارنده‌های گزارش همین SHA: ۱٬۲۱۴ فایل، ۶٬۲۱۴ import edge، ۹۶ فایل دارای dynamic import، ۵۲۴ فایل حساس به path/runtime، صفر فایل بی‌مالک، صفر فایل ماژولی خارج از پوشهٔ مالک، صفر نقض import boundary، ۲۵۶ Host composition edge، ۱۷ قرارداد ساختاری DB با صفر خطا.
- آخرین اجرای موفق Independent Module Tests روی SHA 28eefa1ce9a7c0515210bcb34bbcbbb004fec79 هر ۱۷ ماژول را در تست ایزوله و Learning Host composition را با موفقیت گذراند؛ این نتیجه جایگزین پذیرش standalone نیست.
- اجرای کامل تست روی SHA 86c69fb1 به‌جز تست تشخیصی transport که به‌علت باقی‌ماندن TASK_RUNTIME_API_BASE_URL در محیط تست شکست خورد، دو مسیر integration مربوط به Learning را با موفقیت اجرا کرد. تست transport اصلاح شد تا URL شبکه را پاک و مسیر ASGI را مستقیماً آزمایش کند؛ اجرای مجدد روی SHA این snapshot هنوز باید تأیید شود.

### موارد باز و مسدودکنندهٔ پذیرش

۱. منطق دامنهٔ باقی‌مانده در Host باید واقعاً به مالک منتقل شود:

- app/host/adapters/knowledge/lifecycle.py → Learning
- app/host/adapters/learning/candidate_routes.py → Learning
- app/host/adapters/learning/learning_tasks.py → Learning
- app/host/adapters/learning/review_routes.py → Learning
- app/host/adapters/learning/review_tasks.py → Learning
- app/host/adapters/research/chat.py → Research

۲. capability_database هنوز Host-port است. schema و repository کامل Learning، migration دادهٔ موجود، cutover اتمیک، حفظ ID/sequence، backup/restore، rollback و سازگاری مصرف‌کنندگان هنوز باید منتقل و اثبات شوند. حذف port بدون این انتقال مجاز نیست.

۳. مسیرهای dynamic import، file loading، state، lock، checkpoint، cache و تنظیمات باید از نظر runtime بررسی شوند؛ صفر بودن نقض static import به‌تنهایی کافی نیست.

۴. همهٔ ۱۷ ماژول همچنان standalone=false می‌مانند. هیچ‌کدام تا اجرای تست نصب/اجرا بدون Host، migration/rollback و CI سبز روی exact head پذیرفته نیستند.

**تصمیم:** PR شمارهٔ ۹۰۵ ادغام نشود و هیچ ادعای استقلال/تکمیل ثبت نشود تا تمام موارد بالا و آزمون‌های Linux و Windows روی SHA نهایی سبز شوند.


## انتقال API کاندیدهای Learning به مالک ماژول — ۲۰۲۶-۱۲-۰۶

- پیاده‌سازی API فهرست/جزئیات کاندید، استخراج claim و ثبت test-plan از Host به `app/modules/learning/api/candidate_routes.py` منتقل شد.
- router ماژول فقط از طریق factory و portهای صریح ساخته می‌شود؛ هیچ import از `app.db`، `app.task_routes` یا کد Knowledge ندارد.
- منطق claim-test coverage به پیاده‌سازی مستقل Learning در `domain/claim_test_coverage.py` تکثیر شد؛ Learning دیگر کد داخلی ماژول Knowledge را مصرف نمی‌کند.
- Host adapter اکنون فقط اتصال DB قدیمی، احراز هویت و policyهای متعلق به Learning را به factory تزریق می‌کند و دیگر مالک orchestration یا validation مسیرها نیست.
- محدودیت باقی‌مانده: اتصال داده هنوز از `learning_connection` میزبان تأمین می‌شود و جدول‌های temporary candidates هنوز به پایگاه‌دادهٔ خصوصی Learning منتقل نشده‌اند؛ بنابراین این مرحله انتقال مالکیت API است و به‌هیچ‌وجه استقلال standalone را اثبات نمی‌کند.
- تست‌های integration فعلی باید بدون تغییر رفتار HTTP حفظ شوند؛ تست بستهٔ Learning نیز برای factory و portهای تزریق‌شده افزوده شده است.


## انتقال API بازبینی کاندیدهای Learning — ۲۰۲۶-۱۲-۰۶

- endpointهای صف‌گذاری بازبینی شواهد، تاریخچهٔ کانال‌ها و اجرای sandbox از Host به `app/modules/learning/api/candidate_review_routes.py` منتقل شدند.
- router فقط از طریق factory و portهای صریح ساخته می‌شود: اتصال داده، احراز هویت، رضایت Sandbox، runtime صف Sandbox، ledger کانال‌ها و دو تابع enqueue.
- Host adapter اکنون فقط portهای Host/Runtime را ترکیب می‌کند؛ اعتبارسنجی درخواست، کنترل hash محتوا، سیاست وضعیت candidate، محدودیت test-plan و شکل پاسخ در Learning قرار دارند.
- محدودیت باقی‌مانده: task handlers و ledger هنوز از مسیر adapterهای موجود و دیتابیس قدیمی استفاده می‌کنند. این commit انتقال API است و standalone را فعال نمی‌کند.


## تکمیل کلاینت مستقل Task Runtime برای Learning — ۲۰۲۶-۱۲-۰۶

- کلاینت HTTP متعلق به Learning اکنون lookup وظایف را از endpointهای نسخه‌دار `GET /api/tasks/v1/by-dedupe-key/{key}` و `GET /api/tasks/{id}` انجام می‌دهد.
- احراز هویت اختیاری، timeout، اعتبارسنجی پاسخ و fallback در صورت عدم دسترسی در خود کلاینت حفظ شده‌اند.
- این قابلیت پیش‌نیاز انتقال کامل queue recovery و escalation از Host به Learning است؛ تا انتقال task lifecycle و آزمون‌های یکپارچه، استقلال Learning پذیرفته نمی‌شود.


## انتقال چرخهٔ وظایف Learning به مالک ماژول — ۲۰۲۶-۱۲-۰۶

- منطق enqueue/dedupe/recovery، reconciliation، escalation، cancellation و اجرای job از Host به `application/task_lifecycle.py` منتقل شد.
- ماژول خطاهای دامنه‌ای retryable/permanent مستقل تعریف می‌کند؛ Host adapter فقط پورت‌های موقت DB/Task Manager و نوع خطای worker را متصل و خطاها را به قرارداد Task Worker تبدیل می‌کند.
- ماژول مستقیماً `app.*` یا کد Task Runtime را import نمی‌کند. این مرحله هنوز به پورت‌های Host متکی است؛ جایگزینی آن‌ها با کلاینت HTTP نسخه‌دار Task Runtime و پایگاه‌دادهٔ مستقل Learning برای standalone الزامی است.
- wrapper سازگاری `reconcile_queued_learning_tasks` تابع enqueue را از composition دریافت می‌کند تا مسیر آزمون و retry مستقل باقی بماند.


## انتقال orchestration بازبینی کاندیدهای Learning — ۲۰۲۶-۱۲-۰۶

- صف‌گذاری و اجرای بازبینی وب/Peer-AI، ثبت نتیجهٔ کانال، مدیریت بودجهٔ مشترک، اجرای Sandbox و ثبت شکست‌ها به `application/review_tasks.py` منتقل شدند.
- task dispatch از کلاینت HTTP نسخه‌دار Task Runtime متعلق به Learning استفاده می‌کند؛ عدم دسترسی به Task Runtime با وضعیت `unavailable` بازمی‌گردد و دادهٔ candidate حذف نمی‌شود.
- ماژول از import مستقیم Host یا ماژول Sandbox/Experience استفاده نمی‌کند؛ Host adapter فقط پورت‌های موقت Sandbox، consent، ledger و تجربه را تزریق و خطاهای دامنه‌ای را به قرارداد Task Worker تبدیل می‌کند.
- محدودیت باقی‌مانده: Sandbox و برخی ledger/experience ports هنوز از composition میزبان تأمین می‌شوند و باید با قراردادهای مستقل نسخه‌دار جایگزین شوند؛ standalone همچنان false است.


## انتقال orchestration چت پژوهشی به Research — ۲۰۲۶-۱۲-۰۶

- تشخیص درخواست پژوهشی، بازیابی حافظه، کشف منبع، تولید/اصلاح پاسخ، کنترل زبان، بررسی ادعا و سیاست عدم‌قطعیت از Host به `app/modules/research/application/chat.py` منتقل شدند.
- وابستگی‌های اختیاری LLM Runtime، Learning، Experience، رضایت ثبت تجربه و audit با portهای صریح پیکربندی می‌شوند؛ Research برای جست‌وجوی وب و Knowledge از کلاینت‌ها و adapterهای متعلق به خود ماژول استفاده می‌کند.
- در نبود portهای اختیاری، import و اجرای ماژول crash نمی‌کند؛ پاسخ fallback محلی برمی‌گردد و دادهٔ حساس یا ساختگی ثبت نمی‌شود.
- Host adapter فقط portها را تزریق می‌کند و هیچ منطق دامنه‌ای در آن باقی نمانده است. استقلال کامل همچنان منوط به جایگزینی portهای موقت با کلاینت‌های HTTP نسخه‌دار و تست فعال/غیرفعال است.


## انتقال چرخهٔ اعتبارسنجی و ارتقای candidate به Learning — ۲۰۲۶-۱۲-۰۶

- ثبت شواهد، کنترل hash محتوا، readiness، اعتبارسنجی چندمنبعی/چندمدلی، رد امن و promotion از Host به `app/modules/learning/application/candidate_lifecycle.py` منتقل شدند.
- policyهای دامنه از `domain/candidate_review_policy.py` خود Learning مصرف می‌شوند. دسترسی DB قدیمی، دریافت منبع، usage metrics، مدل محلی و reviewerهای خارجی از portهای قابل‌تزریق عبور می‌کند؛ ماژول هیچ import از Host یا Knowledge ندارد.
- Host adapter صرفاً portها را متصل می‌کند. هنوز migration داده‌های `temporary_knowledge_candidates`، `knowledge_candidate_reviews` و جدول‌های وابسته به DB خصوصی Learning تکمیل نشده است؛ اتصال فعلی به DB قدیمی حفظ شده تا هیچ داده‌ای حذف یا پنهان نشود.
- جایگزینی reviewer client و providerها با HTTP clientهای نسخه‌دار متعلق به Learning و مهاجرت قابل‌بازگشت DB، شروط بازماندهٔ standalone هستند.


## ممیزی سراسری مجدد و وضعیت فعلی استقلال — ۲۰۲۶-۱۲-۰۷

آخرین ممیزی کامل این شاخه روی SHA زیر اجرا شده است:

- SHA: `60cd47e8ea2a86ec30a84bf9a143efe655f4981e`
- گزارش کامل: [Module Isolation Audit run 47825228956](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47825228956)
- Artifact ماشین‌خوان: [module-isolation-audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47825228956/artifacts/16061747938)
- نتیجه: گیت معماری **ناموفق** است؛ ۴۲ import Host به internals، ۱۲ مورد coupling میزبان، ۱۳ استفاده از Host port در Learning و یک وابستگی manifest با `transport = "host-port"` باقی مانده‌اند.

### اعداد ممیزی دقیق

- ۱٬۵۹۰ فایل tracked؛ ۱٬۲۸۶ فایل Python تحلیل‌شده؛ ۶٬۵۳۱ یال import.
- ۹۶ فایل دارای dynamic import و ۱۱۷ فراخوانی dynamic؛ ۳۱ target حل‌نشده در کل گزارش، اما صفر target حل‌نشدهٔ تأییدنشده داخل ماژول‌ها.
- ۸ file-loader پویا؛ ۵۴۴ محل path-sensitive و ۶٬۱۰۳ رخداد markerهای مسیر/runtime.
- صفر فایل بی‌مالک، صفر فایل ماژول‌مالک خارج از پوشهٔ مالک، صفر خطای parse و صفر خطای ownership manifest.
- ۱۷ از ۱۷ قرارداد ساختاری دیتابیس معتبر؛ صفر نقض مرز import ماژول به Host/ماژول دیگر و صفر نقض UI.
- هر ۱۷ ماژول همچنان `standalone=false` هستند؛ هیچ ماژولی با این ممیزی مستقل اعلام نشده است.

### اولویت اصلاح بر اساس شواهد

۱. Learning: حذف Host portهای ثبت‌شده در `application/ports.py` و `module.toml`؛ جایگزینی DB، Task Runtime، Experience، Research، Knowledge، LLM Runtime و Platform object/callableهای تزریق‌شده با clientهای مستقل HTTP/CLI/file-exchange نسخه‌دار. مهاجرت DB فقط با backup، checksum، حفظ شناسه‌ها و rollback قابل‌قبول است.
۲. Host adapters مربوط به Learning: حذف importهای مستقیم به `application`، `domain` و `infrastructure`؛ Host فقط public entrypoint یا قرارداد بیرونی را مصرف کند و منطق دامنه/زیرساخت را نگه ندارد.
۳. Knowledge: رفع import داخلی باقی‌مانده در Host lifecycle adapter و جداسازی هرگونه فراخوانی in-process از Learning.
۴. بازبینی ۱۱۷ dynamic call و ۸ file-loader در runtime؛ allowlist فقط برای lazy export ثابت و نسبی داخل همان package، همراه با تست محدودکننده مجاز است.
۵. برای تمام ۱۷ ماژول، اجرای تست نصب/Import/اجرا از کپی پوشهٔ ماژول در پروژهٔ خالی، تست مقصد فعال و غیرفعال، timeout، unavailable، مسیرهای فایل و مهاجرت state/DB الزامی است.

### وضعیت پذیرش

این موجودی فایل‌ها و مسیرهای مالکیت را ثبت می‌کند و جایگزین پذیرش runtime نیست. صفر بودن importهای sibling/Host در classifier فعلی، ۱۷ قرارداد دیتابیس معتبر یا وجود تست packaging به‌تنهایی استقلال را اثبات نمی‌کند. هیچ `standalone=true` پیش از تکمیل گیت‌های واقعی مجاز نیست. `main` در این مرحله تغییر نکرده است.



## ممیزی قطعی‌تر پس از عمومی‌سازی APIهای Learning — ۲۰۲۶-۱۲-۰۷

- SHA:  e647431c2e1caaa94bdd4bb204542284fe4b051d
- گزارش ممیزی: https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828820956
- Artifact: https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47828820956/artifacts/16063771546
- آزمون نصب/اجرای مستقل هر ۱۷ بسته: run 47828821067 — موفق
- job تست اصلی Linux، Node Runtime، Sandbox Integration، Dependency Audit و CodeQL موفق‌اند؛ Full test suite Windows هنگام ثبت این بخش هنوز در حال اجرا بود.

### نتیجهٔ ممیزی مرزها

- import مستقیم Host به internals ماژول‌ها: صفر.
- import ممنوع بین ماژول‌ها، یال Legacy ماژول به Host و نقض UI: صفر.
- dynamic target حل‌نشدهٔ تأییدنشده داخل ماژول‌ها: صفر.
- ۱۱ کاندید coupling میزبان، ۱۳ Host port در Learning و یک وابستگی manifest با transport=host-port باقی مانده‌اند؛ بنابراین گیت معماری هنوز ناموفق است.
- ۱٬۵۹۷ فایل tracked، ۱٬۳۱۱ فایل Python تحلیل‌شده، ۶٬۵۵۸ یال import، ۹۶ فایل dynamic import، ۱۱۷ dynamic call، ۳۱ target حل‌نشدهٔ کلی، ۸ file-loader، ۵۴۴ محل path-sensitive و ۶٬۱۰۳ marker مسیر/runtime.
- صفر فایل بی‌مالک، صفر فایل ماژول‌مالک خارج از پوشهٔ مالک، صفر خطای parse و صفر خطای ownership manifest؛ ۱۷ از ۱۷ قرارداد ساختاری دیتابیس معتبر.
- هیچ manifest دارای standalone=true نیست؛ هر ۱۷ ماژول standalone=false هستند.

### کاندیدهای coupling باقی‌مانده

- Autonomous Engineering: app/host/adapters/autonomous_engineering/router.py
- Knowledge: app/host/adapters/knowledge/lifecycle.py
- Learning: app/host/adapters/learning/candidate_routes.py، capabilities.py، chat_candidates.py، learning_tasks.py، review_routes.py، review_tasks.py و service.py
- Research: app/host/adapters/research/plan_tasks.py
- Host schema coordinator: app/host/schema_registry.py

### Learning: وضعیت فعلی مالکیت persistence و ارتباطات

- تمام ۲۹ جدول نهایی متعلق به Learning در migration شمارهٔ ۳ بستهٔ `app/modules/learning/infrastructure/migrations.py` قرار گرفته‌اند؛ `app/modules/learning/module.toml` نیز `schema_version = 3` دارد.
- schema شامل تعریف جدول‌ها، indexها و foreign keyهای داخلی است. artifact ممیزی `learning-owned-schema` تعداد ۲۹ جدول را از registry قدیمی استخراج و با schema متعلق به Learning تطبیق می‌دهد.
- مسیر DB خصوصی از `LEARNING_MODULE_DB_PATH` تنظیم می‌شود و مقدار پیش‌فرض `~/.learning/learning.sqlite3` است. اجرای migration و اتصال فقط در زیرساخت خود Learning انجام می‌شود.
- تعداد مصرف‌کننده‌های Host port در کد runtime ماژول Learning اکنون صفر است؛ تعداد وابستگی‌های manifest با `transport = "host-port"` نیز صفر است.
- ارتباطات بیرونی Learning با clientهای مستقل ماژول انجام می‌شود: Knowledge از قرارداد `knowledge-source-search/v1`، Research از `research-sources/v1`، Experience از `experience-list/v1`، Task Runtime از `managed-task-dispatch/v1` و Ollama/OpenAI-compatible از client مستقل inference.
- تشخیص منابع CPU/RAM نیز در `infrastructure/hardware.py` متعلق به خود Learning است.
- `application/learning_service.py` دیگر `get_port` یا `port_proxy` مصرف نمی‌کند. `curriculum_tasks.py` و `source_sync.py` نیز از clientهای داخلی ماژول استفاده می‌کنند.
- Host service adapter به public API ماژول alias شده است؛ Host task bridge فقط خطای ماژول را به نوع خطای Task Worker ترجمه می‌کند و DB یا Task Runtime داخلی را تزریق نمی‌کند.
- با وجود این پیشرفت، `standalone = false` باقی می‌ماند؛ route/lifecycleهای باقی‌مانده در Host هنوز باید به public API ماژول منتقل شوند.

### تفکیک ۴۸ جدول نهایی در registry قدیمی

این ۴۸ جدول، نتیجهٔ اعمال drop/renameهای تاریخی بر registry قدیمی هستند. انتقال schema متعلق به Learning انجام شده؛ ۱۹ جدول متعلق به ماژول‌های دیگر هنوز نیازمند انتقال مالکیت‌اند.

| مالک | تعداد | وضعیت |
|---|---:|---|
| Learning | ۲۹ | schema و migration نسخهٔ ۳ در DB خصوصی Learning؛ حذف نسخه‌های تاریخی تکراری از Host هنوز باقی است |
| Knowledge | ۱۶ | انتقال schema/repository به DB خصوصی Knowledge باقی است |
| Task Runtime | ۲ | انتقال schema و مالکیت persistence به Task Runtime باقی است |
| Chat | ۱ | انتقال schema به DB خصوصی Chat باقی است |
| جمع | ۴۸ | داده‌های توسعه‌ای قابل بازسازی‌اند؛ importer، کپی داده و rollback داده لازم نیست |

هیچ `ATTACH` یا foreign key بین فایل‌های DB مجاز نیست. معیار انتقال، مالکیت schema و رفتار repository/API است؛ نه حفظ دادهٔ آزمایشی یا checksum سطرها.

### اصلاح ارتباط reviewer در Learning

- client قرارداد learning-reviewers/v1 از مسیر Knowledge به app/modules/learning/infrastructure/review_client.py منتقل شد؛ این client اکنون مالک Learning است و فقط HTTP نسخه‌دار loopback را فراخوانی می‌کند.
- Host adapter دیگر learning_review_client متعلق به Knowledge را به candidate_lifecycle تزریق نمی‌کند.
- timeout کلاینت با module.toml روی ۱۵ ثانیه تنظیم شد؛ endpoint غیرفعال/در دسترس نبودن به خروجی خالی و عدم ارتقای candidate منجر می‌شود.
- تست integration برای mock کردن client مالک Learning به‌روزرسانی شد.

### گام‌های اجرایی بعدی

۱. حذف migrationهای تاریخی Learning از `app/host/schema_registry.py` پس از تأیید اینکه هیچ مسیر Host دیگر DB قدیمی Learning را باز نمی‌کند؛ Host نباید DB ماژول‌ها را migrate کند.

۲. انتقال ۱۶ جدول Knowledge به migrationهای checksummed و DB خصوصی Knowledge؛ سپس جایگزینی تمام دسترسی‌های مستقیم Host با public API و client HTTP نسخه‌دار.

۳. انتقال دو جدول Task Runtime و یک جدول Chat به DBهای مالک خود و حذف migrationهای متناظر از Host registry.

۴. رفع هشت Host coupling باقی‌مانده: autonomous-engineering router، Knowledge lifecycle، Learning candidate/capability/chat-candidate/review routes و tasks، و schema registry. Host فقط discovery، configuration، startup و اتصال public API را نگه دارد.

۵. برای هر ماژول، نصب از بیرون checkout، import بدون Host، اجرای مستقل، تست‌های اختصاصی، ارتباط فعال از طریق قرارداد نسخه‌دار و fallback در حالت غیرفعال/عدم دسترسی را تأیید کن. تست کامل پروژه فقط پس از تکمیل جداسازی تمام ماژول‌ها اجرا شود.

۶. پس از انتقال مالکیت، ممیزی exact-head را تکرار کن. تا زمانی که همهٔ گیت‌ها سبز نشده‌اند، هیچ ماژولی `standalone = true` نمی‌گیرد و هیچ تغییری وارد `main` نمی‌شود.

تذکر: دیتابیس‌های توسعه‌ای این پروژه دادهٔ مهمی ندارند و در صورت نیاز قابل بازسازی‌اند. این موضوع مجوز حذف source code، schema موردنیاز، تست، تنظیمات، assets یا مستندات نیست.

## آخرین ممیزی exact-head و تست‌های مستقل — ۲۰۲۶-۱۲-۰۷

- SHA ممیزی‌شده: `320daf67366b70cc3a050bc6a89e61937f384ea5`
- اجرای ممیزی: [Module Isolation Audit run 47848316080](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47847505796)
- Artifact ممیزی: [module-isolation-audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47847505796/artifacts/16073171578)
- Artifact schema مالک Learning: [learning-owned-schema](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47847505796/artifacts/16073096776)
- اجرای تست مستقل تمام ۱۷ ماژول: [Independent Module Tests run 47847506022](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47847506022) — تمام jobهای ماژول و Host composition موفق شدند.
- ممیزی معماری هنوز ناموفق است؛ علت، موارد Host internal coupling باقی‌مانده است، نه Host port در Learning.
- تست کامل پروژه در این مرحله اجرا نشد. workflow نیز برای شاخهٔ migration طوری تنظیم شده که jobهای full-suite تا پایان جداسازی اجرا نشوند.

### اعداد ممیزی

| معیار | نتیجه |
|---|---:|
| Host internal coupling candidates | ۸ |
| Host internal module import edges | ۰ |
| Learning runtime Host-port candidates | ۰ |
| وابستگی manifest با `host-port` | ۰ |
| جدول‌های Learning در schema خصوصی ماژول | ۲۹ |
| ماژول‌های دارای تست مستقل موفق در run فوق | ۱۷ |

### هشت blocker باقی‌مانده

- `app/host/adapters/autonomous_engineering/router.py`
- `app/host/adapters/knowledge/lifecycle.py`
- `app/host/adapters/learning/candidate_routes.py`
- `app/host/adapters/learning/capabilities.py`
- `app/host/adapters/learning/chat_candidates.py`
- `app/host/adapters/learning/review_routes.py`
- `app/host/adapters/learning/review_tasks.py`
- `app/host/schema_registry.py`

### جمع‌بندی وضعیت

نسبت به baseline ثبت‌شده روی SHA `a0132a52b20e6b600439a354c029624f8b040d03`، موارد Host coupling از ۱۱ به ۸ کاهش یافته‌اند؛ ۱۳ مصرف runtime از Host port و یک وابستگی manifest نیز به صفر رسیده‌اند. انتقال schema مربوط به ۲۹ جدول Learning تکمیل شده است.

این نتایج به معنی استقلال کامل پروژه نیستند. هشت coupling بالا و انتقال schemaهای Knowledge، Task Runtime و Chat هنوز باقی‌اند. مقدار `standalone = false` برای تمام ماژول‌ها حفظ می‌شود و `main` تغییر نکرده است.



## ممیزی exact-head و اصلاح مرز امنیتی Autonomous Engineering — ۲۰۲۶-۱۲-۰۷

- SHA: `08eaf1f3a16f109e4e145acdb6aac362463032e1`
- گزارش ممیزی: [Module Isolation Audit run 47886418136](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47886418136)
- نتیجهٔ ممیزی ساختاری: موفق؛ `audit_gate_passed=true`.
- Artifact: [module-isolation-audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47886418136/artifacts/16090655247)
- اجرای مستقل ۱۷ ماژول: [Independent Module Tests run 47886418220](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47886418220)؛ هنگام ثبت این snapshot هنوز در صف/در حال اجرا است.
- تست کامل پروژه عمداً اجرا نشده است؛ شرط اجرای آن، تکمیل جداسازی تمام ماژول‌هاست.

### اعداد گزارش ماشینی

| معیار | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۶۷۴ |
| فایل‌های تحلیل‌شده | ۱٬۳۷۰ |
| یال‌های import | ۶٬۷۶۸ |
| فایل‌های دارای dynamic import | ۹۷ |
| فراخوانی‌های dynamic import | ۱۲۵ |
| target پویا حل‌نشده در ماژول‌ها | ۳ |
| target پویا حل‌نشدهٔ تأییدنشده | ۰ |
| محل‌های path-sensitive | ۵۶۷ |
| رخدادهای marker مسیر/runtime | ۶٬۱۸۴ |
| Host composition edges | ۲۸۷ |
| import داخلی Host به ماژول‌ها | ۰ |
| وابستگی Host Port در ماژول‌ها | ۰ |
| قراردادهای دیتابیس | ۱۷ |
| خطای قرارداد دیتابیس | ۰ |
| نقض مرز UI | ۰ |
| فایل ماژولی خارج از پوشهٔ مالک | ۰ |
| فایل بدون مالک | ۰ |
| خطای parse | ۰ |
| ماژول‌های standalone فعال‌شده | ۰ |

### اصلاح واقعی Autonomous Engineering

- وابستگی `app/host/adapters/autonomous_engineering/router.py` به `app.task_routes.require_loopback_client` حذف شد.
- سیاست loopback به `app/modules/autonomous_engineering/api/security.py` منتقل شد.
- `configure_router()` دیگر callable یا object از Host دریافت نمی‌کند.
- Host فقط API ماژول را mount می‌کند.
- تست‌های مستقل IPv4 loopback، IPv6 loopback، آدرس غیر loopback و client ناموجود اضافه شدند.
- تست سیاست امنیتی به FastAPI وابسته نیست؛ FastAPI همچنان فقط وابستگی اختیاری لایه HTTP ماژول است.

### بازبینی فهرست قبلی هشت coupling

فهرست هشت‌تایی snapshot قدیمی پس از بررسی محتوای فایل‌ها دیگر به همان شکل معتبر نیست:

- `knowledge/lifecycle.py`، `learning/candidate_routes.py` و `learning/chat_candidates.py` aliasهای سازگاری به API عمومی Learning هستند.
- `learning/capabilities.py` فقط مقادیر پیکربندی را از environment/Host defaults تنظیم می‌کند.
- `learning/review_routes.py` router متعلق به Learning را mount می‌کند.
- `learning/review_tasks.py` خطاهای دامنه‌ای ماژول را به خطاهای قرارداد Task Worker تبدیل می‌کند.
- `autonomous_engineering/router.py` قبلاً callback احراز هویت Host را تزریق می‌کرد؛ این مورد اکنون حذف شده است.
- `app/host/schema_registry.py` همچنان هماهنگ‌کنندهٔ مهاجرت یک‌بارهٔ دیتابیس مشترک قدیمی است. این کد برای DBهای خصوصی ماژول‌ها استفاده نمی‌شود؛ پس از قطع کامل مصرف‌کنندگان قدیمی باید حذف شود.

### وضعیت پذیرش

- تمام ۱۷ manifest همچنان `standalone = false` دارند.
- موفقیت audit ساختاری، به‌تنهایی استقلال عملیاتی را اثبات نمی‌کند.
- تست مستقل exact-head برای تمام ۱۷ ماژول باید سبز شود.
- Host legacy schema coordinator تا زمان حذف مصرف‌کنندگان DB قدیمی، یک مورد انتقالی باقی می‌ماند.
- هیچ تغییری وارد `main` نشده و PR شمارهٔ ۹۰۵ ادغام نشده است.


### نتیجهٔ تست‌های مستقل روی کد SHA

- کد آزموده‌شده: `08eaf1f3a16f109e4e145acdb6aac362463032e1`
- اجرای مستقل ماژول‌ها: [run 47886418220](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47886418220) — **موفق**
- تعداد ماژول‌های مستقل آزموده‌شده: ۱۷ از ۱۷
- نصب هر ماژول: فقط با package و وابستگی‌های اعلام‌شدهٔ همان ماژول و خارج از checkout اصلی انجام شد.
- تست‌های هر ماژول: موفق
- Host compositionهای Research، Learning، Autonomous Engineering و legacy schema registry: موفق
- اجرای کامل تست پروژه: اجرا نشده و طبق دستور تا تکمیل جداسازی نگه داشته شده است.

Commitهای بعدی `512c25e` و `b0dc014` فقط مستندات ممیزی را به‌روزرسانی کرده‌اند؛ کد آزموده‌شده تغییر نکرده است.

**این نتیجه فقط گیت نصب/import/test مستقل را سبز می‌کند.** هنوز هیچ manifest به `standalone=true` تغییر نکرده است. پیش از فعال‌سازی این وضعیت باید قرارداد تمام وابستگی‌های اختیاری، ارتباط بیرونی نسخه‌دار، timeout، fallback، رفتار مقصد غیرفعال و تست ارتباط مقصد فعال، برای تک‌تک ماژول‌ها بررسی شود.


## ممیزی مجدد exact-head — ۲۰۲۶-۱۲-۰۸

- SHA شاخه در زمان ممیزی: `094f67ffb86c56d67c8b9eb3d378a6197dd9817c`.
- گزارش exact-head: [Module Isolation Audit run 47981350650](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47981350650).
- اجرای ماتریس تست بسته‌ها و Host composition: [Independent Module Tests run 47981350595](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47981350595).
- ممیزی روی SHA شاخه اجرا شده و گیت ساختاری موفق بوده است؛ نتیجهٔ PR merge-ref نیز جداگانه موفق گزارش شده است.

### نتایج ممیزی exact-head

| معیار | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۶۸۹ |
| فایل‌های تحلیل‌شده | ۱٬۳۸۵ |
| یال‌های import ایستا | ۶٬۸۶۹ |
| فایل‌های دارای dynamic import | ۹۴ |
| فایل‌های حساس به مسیر | ۵۷۸ |
| خطای parse | ۰ |
| فایل tracked بدون مالک | ۰ |
| فایل ماژول‌مالک خارج از پوشهٔ مالک | ۰ |
| candidate cross-module import edges | ۰ |
| legacy module-to-Host edges | ۰ |
| نقض مرز ماژول | ۰ |
| فایل‌های UI ماژولی / نقض UI | ۲۵ / ۰ |
| Host composition edges | ۲۹۱ |
| Host internal coupling candidates | ۰ |
| Host internal module import edges | ۰ |
| module Host-port candidates/dependencies | ۰ / ۰ |
| قراردادهای ساختاری دیتابیس / خطا | ۱۷ / ۰ |
| گیت ممیزی | موفق |

گزارش فوق ۱۷ فایل manifest ماژولی و ۱۷ قرارداد دیتابیس را در این شاخه پوشش می‌دهد. بنابراین عدد ۱۸ که در یکی از snapshotهای قبلی این سند آمده بود، برای ساختار فعلی معتبر نیست؛ ۱۷ بستهٔ ماژولی در ماتریس تست مستقل وجود دارد.

### تست‌های مستقل روی همین SHA

- ۱۷ job مستقل ماژول، همگی موفق.
- چهار job مربوط به Host composition و هماهنگی schema نیز موفق.
- تست‌های audit و schema متعلق به Learning موفق.
- schema خروجی Learning شامل ۲۹ جدول مالک Learning و صفر foreign key بین‌ماژولی است.
- اجرای Full test suite پروژه در این شاخه طبق سیاست مهاجرت skip شده است؛ این نتیجه نباید به‌عنوان موفقیت تست کامل پروژه گزارش شود.

### وضعیت پذیرش پس از این ممیزی

این baseline فقط گیت ساختاری import/ownership و ماتریس تست‌های مستقل موجود را سبز می‌کند. هیچ‌یک از ۱۷ manifest به `standalone = true` تغییر نکرده است. هنوز باید برای هر ماژول، clean-copy واقعی، اجرای مستقل، قرارداد تمام وابستگی‌های اختیاری در حالت فعال/غیرفعال، timeout و fallback، و مالکیت کامل state/database/runtime به‌صورت black-box بررسی شود.

در بازبینی کد runtime، قراردادهای مبتنی بر تزریق in-process هنوز در برخی بسته‌ها دیده می‌شوند؛ از جمله Cloud Resources، Experience و Self Improvement. وجود این قراردادها با ممنوعیت تزریق callable/object از Host سازگار نیست و باید با clientهای مستقل HTTP/CLI یا فایل تبادلی نسخه‌دار جایگزین و با تست ارتباط واقعی اثبات شود. این موارد با صفر بودن importهای ممنوع در ممیزی ایستا تناقض ندارند؛ ممیزی ایستا به‌تنهایی این نوع coupling رفتاری را کشف نمی‌کند.

`main` و PR #905 در این مرحله ادغام نشده‌اند. تست کامل پروژه تا تکمیل جداسازی تمام بسته‌ها اجرا نمی‌شود.


## 2026-12-14 — وضعیت جاری پس از بازبینی main

این بخش وضعیت جاری را از snapshot تاریخی بالاتر تفکیک می‌کند. مبنای بازبینی SHA `7860a3c994cabf734aae1c14753305358376da7c` است.

### Task Runtime و مرز Host

در کد فعلی، `task_runtime.api.start_worker_lanes()` فقط endpointهای HTTP نسخه‌دار را می‌پذیرد و callableهای Host را رد می‌کند؛ بااین‌حال این موضوع به معنی استقلال عملیاتی کامل نیست. `app/main.py` هنوز در startup، `task_manager.initialize_task_store()` را فراخوانی می‌کند، manifestها را از طریق Host registry می‌خواند، laneها را با `start_worker_lanes()` در همان فرایند اجرا می‌کند و در shutdown، `stop_workers()` را صدا می‌زند. بنابراین Host هنوز مالک bootstrap/lifecycle اجرایی workerهاست.

README و manifest خود Task Runtime نیز می‌گویند handlerهای Learning، Programming، Sandbox، Experience، Knowledge و Cloud Resources هنوز transitional هستند. Task Runtime تا انتقال کامل این handlerها به process/service مستقل و اثبات queue/API/recovery بیرونی باید `standalone = false` بماند.

### شواهد و محدودیت ممیزی

- هر ۱۷ ماژول در main دارای manifest است و هر ۱۷ مورد `standalone = false` هستند.
- ماتریس تست مستقل ۱۷ ماژول موفق بوده است؛ این تست‌ها جایگزین clean-copy runtime، تست process isolation، migration/rollback و اتصال واقعی بین processها نیستند.
- ممیزی import ایستا blocker بین‌ماژولی گزارش نکرده است؛ coupling ناشی از HTTP endpointهای هم‌فرایند، lifecycle injection، path/config و دسترسی‌های runtime باید جداگانه بررسی شود.
- تست‌های CI روی SQLite و Windows storage وجود دارند، اما این بازبینی به هیچ دیتابیس محلی یا عملیاتی متصل نشده و migration واقعی اجرا نکرده است.

### گیت‌های باقی‌مانده

1. انتقال مالکیت initialize/worker lifecycle از Host به Task Runtime process مستقل.
2. جایگزینی handlerهای transitional با endpointهای بیرونی نسخه‌دار و حذف تزریق in-process.
3. تست black-box برای timeout، auth، retry، unavailable endpoint، shutdown، multi-process، lease fencing و checkpoint recovery.
4. اجرای fresh install، sequential upgrade، rollback در شکست میانی، backup/restore و schema drift برای هر ماژول دارای DB.
5. تغییر `standalone = true` فقط برای هر ماژول پس از عبور تمام گیت‌های خودش.



## به‌روزرسانی مالکیت Quality — ۲۰۲۶-۱۲-۱۶

- بستهٔ Quality اکنون مالک ساخت worksheet داوری انسانی نیز هست: `application/human_adjudication.py` و CLI قابل‌نصب `quality-adjudicate`.
- `scripts/create_human_adjudication.py` فقط compatibility wrapper باقی مانده و منطق دامنه/اعتبارسنجی را اجرا نمی‌کند؛ هیچ import از `app.answer_quality_dataset` ندارد.
- worksheet به hash دقیق dataset متصل است، نمرهٔ تجمیعی تولید نمی‌کند و خروجی CLI فقط شمارنده‌ها و نام فایل را چاپ می‌کند. promptها، پاسخ‌ها و URLها در خود worksheet باقی می‌مانند؛ بنابراین فایل خروجی باید محلی و خارج از commit نگهداری شود.
- `scripts/run_answer_quality_eval.py` همچنان Host composition adapter است، چون اجرای زنده به Research/Chat audit و Ollama متصل می‌شود. این adapter در distribution قرار نمی‌گیرد و Quality به آن import ندارد.
- بسته‌بندی و تست مستقل Quality در Linux و Windows هرکدام با ۶۷ تست موفق تأیید شده است؛ این گیت‌ها استقلال نهایی Host/process/lifecycle را اثبات نمی‌کنند. `standalone=false` حفظ می‌شود.

- PR #969 در commit `bfc32cacadafb50cc3c2832bfc260b77864031ce` ادغام شد؛ builder و CLI داوری انسانی به distribution منتقل شدند و اسکریپت repository-level فقط wrapper است.


## 2026-12-16 — Self Improvement: bounded execution output و Windows clean install (PR #971)

- PR: [#971](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/971)
- Merge commit در `main`: `636886b59f2578dbeb838b3ba8574616e0e7fea3`
- Head بررسی‌شده پیش از merge: `f78825b2c8ae5539ec90e33662228c2d6b29614a`
- دامنه تغییر: `app/modules/self_improvement/infrastructure/sandbox_client.py`، تست‌های Sandbox/packaging، workflow مستقل Windows و مالکیت workflow در migration inventory.
- خروجی stdout و stderr با دو reader هم‌زمان drain می‌شود؛ سقف byte بین هر دو stream مشترک است و با عبور از سقف process متوقف می‌شود. timeout و revocation/unavailable شدن consent نیز process را خاتمه می‌دهند.
- تست‌های هدفمند overflow، kill process، timeout، consent revocation و portability fixtureها اضافه/اصلاح شدند.
- workflow ویندوز package را خارج از checkout نصب می‌کند و تست‌های کامل همان ماژول را اجرا می‌کند؛ job موفق بود.
- نتیجه exact-head: ۳۳ check موفق، ۴ skipped، بدون failure و بدون check ناتمام. ۱۷/۱۷ job تست مستقل ماژول‌ها و Host compositionهای مرتبط موفق بودند.
- Full project acceptance suite و Full Windows suite عمداً skipped ماندند؛ این PR Full Test Suite اجرا نکرد.
- هیچ schema یا migration دیتابیسی در این PR تغییر نکرد.
- وضعیت پذیرش: **بسته‌بندی و تست مستقل Windows انجام‌شده؛ استقلال عملیاتی کامل هنوز پذیرفته نشده است.** `standalone=false` باقی می‌ماند.

### گیت‌های باز Self Improvement
1. تست end-to-end Sandbox HTTP consent در حالت فعال، غیرفعال، timeout و unavailable روی سرویس واقعی/محیط integration.
2. اثبات lifecycle و process isolation مستقل از Host؛ Host فقط composition root بماند.
3. تست crash/restart، shutdown، recovery و اجرای عملیاتی Docker در سیستم‌عامل‌های پشتیبانی‌شده.
4. پذیرش Host consumer و قراردادهای نسخه‌دار قبل از هر تغییر `standalone=true`.


## 2026-12-16 — Task Runtime external worker launcher isolation (PR #973)

- PR: [#973](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/973)
- Merge commit: `6e1baebab5d02bd41334df894da5a13377d8454b`
- Exact tested head: `91fee47639e8cb2a4a31b034fad96f487c9b5803`
- `app/modules/task_runtime/scripts/external_worker.py` مالک entrypoint `task-runtime-worker` است؛ پیکربندی worker فقط از `TASK_RUNTIME_TASK_LANES_JSON` یا `TASK_RUNTIME_TASK_HANDLERS_JSON` دریافت می‌شود.
- `scripts/run_external_workers.py` به compatibility wrapper تبدیل شد و دیگر `app.host.module_registry` یا `app.modules.*` را import نمی‌کند.
- validation میزبان فقط loopback را مجاز می‌داند؛ port محدود و shutdown workerها دارای timeout است. در خطای server نیز stop اجرا می‌شود.
- تست‌های lifecycle، failure shutdown، AST import boundary، loopback و port اضافه شدند.
- workflow موجود `task-runtime-standalone.yml` اکنون نصب و وجود console entrypoint را در Linux و Windows بررسی می‌کند؛ workflow تکراری جدید ایجاد نشد.
- exact-head CI: تست مستقل هر ۱۷ ماژول و Host compositionهای مرتبط موفق؛ Task Runtime clean-install/test در Linux و Windows موفق؛ Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق.
- Full Test Suite و Full Project Acceptance Suite skipped ماندند؛ هیچ تست کامل پروژه اجرا نشد.
- هیچ schema یا migration دیتابیسی تغییر نکرد.
- وضعیت پذیرش: **external launcher boundary انجام‌شده؛ operational supervisor و lifecycle acceptance باقی‌مانده؛ `standalone=false`.**

### گیت‌های باقی‌مانده Task Runtime پس از PR #973

1. supervisor و deployment قابل اتکا برای Linux و Windows، health check و restart policy.
2. تست چندپردازه، crash/restart، lease expiry، cancellation، fencing و shutdown در محیط واقعی.
3. انتقال lifecycle اجرایی Task Runtime از embedded Host mode به فرایند مستقل تحت supervisor؛ lifecycle نگهداری Learning، Knowledge، AI Learning و Sandbox اکنون متعلق به خود ماژول‌هاست.
4. حذف compatibility imports بلااستفاده پس از جست‌وجوی تمام consumerها.
5. تست end-to-end تمام task familyها با endpointهای نسخه‌دار، auth، timeout، retry و error mapping.
6. backup/restore و recovery عملیاتی queue store در سناریوهای قطع برق/فرایند و چند worker.
7. حفظ `standalone=false` تا عبور از تمام گیت‌ها.


## انتقال ownership مربوط به Sandbox maintenance — PR #975

- [x] تابع زمان‌بندی cleanup کانتینرهای terminal از Host periodic maintenance loop حذف شد.
- [x] `app/modules/sandbox/application/lifecycle.py` scheduler متعلق به Sandbox را با اجرای فوری، interval پیش‌فرض ۶۰ ثانیه، retry پس از خطا، idempotent start و shutdown محدودشده پیاده‌سازی می‌کند.
- [x] FastAPI standalone Sandbox lifecycle را در lifespan خود start/stop می‌کند.
- [x] Host در حالت `SANDBOX_MAINTENANCE_MODE=embedded` فقط lifecycle ماژول را مدیریت می‌کند؛ مقدار `external` مالکیت را به process مستقل Sandbox می‌سپارد.
- [x] تست‌های lifecycle، failure/retry، idempotency، shutdown race، standalone lifespan و Host startup اضافه شدند.
- [x] ماتریس مستقل ۱۷ ماژول، Sandbox real-Docker integration، Host startup/lifecycle، Windows regressions، CodeQL، Dependency Audit، Module Isolation Audit و Browser smoke در head دقیق PR موفق شدند.
- [ ] supervisor عملیاتی، health-based restart، deployment مستقل Linux/Windows و crash/recovery چندپردازه هنوز باقی است.
- [x] مالکیت maintenance دوره‌ای Learning، Knowledge، AI Learning و Sandbox به lifecycle عمومی ماژول‌های مربوط منتقل شده و Host فقط start/stop آن‌ها را compose می‌کند.
- [ ] Task Runtime هنوز در حالت پیش‌فرض workerهای embedded را از Host composition دریافت می‌کند؛ انتقال به فرایند مستقل تحت supervisor، health/restart policy و پذیرش چندپردازه باقی است.
- `standalone=false` حفظ شد؛ این تغییر فقط مالکیت cleanup scheduling را تکمیل می‌کند و پذیرش مستقل کامل Sandbox را اثبات نمی‌کند.

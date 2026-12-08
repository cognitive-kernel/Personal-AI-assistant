# فهرست مالکیت و نقشهٔ مهاجرت ماژول‌ها

> مبنا: درخت مخزن در شاخهٔ `refactor/independent-module-layout` در زمان تهیهٔ این سند. این سند فهرست اولیهٔ فایل‌های دامنه‌ای است؛ پیش از هر جابه‌جایی باید گراف import و مصرف مسیرهای فایل در همان SHA دوباره تولید شود.

## وضعیت استقلال LLM Runtime — ۲۰۲۶-۱۲-۰۸

ماژول `app/modules/llm_runtime/` به‌عنوان بستهٔ مستقل نصب‌پذیر و قابل‌آزمون آماده شده است:

- بسته: `portable-llm-runtime`؛ import: `llm_runtime`؛ Python `>=3.10`.
- هسته بدون dependency ثالث runtime؛ HTTP/server/hardware/test به‌صورت optional extras.
- API نسخه‌دار `/api/llm/v1`، CLI مستقل، Ollama/OpenAI-compatible adapters و transport محدودشده.
- SQLite اختصاصی با `LLM_RUNTIME_DB_PATH`، migration/checksum و repository اختصاصی.
- تست مرزی AST برای رد importهای Host و sibling modules.
- تست clean-copy خارج از checkout و core install بدون optional dependencies.

### شواهد تست

[Workflow مستقل Linux و Windows](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556849):

- Windows: **۱۰۰ تست موفق**؛ نصب core بدون optional dependencies و smoke test موفق.
- Ubuntu Linux: **۱۰۰ تست موفق**؛ نصب core بدون optional dependencies و smoke test موفق.
- job مربوط به `llm_runtime (isolated)` در ماتریس عمومی استقلال ماژول‌ها نیز موفق است.

### محدودیت پذیرش

- `standalone = false` باقی می‌ماند؛ گیت کامل Host composition و full-project acceptance هنوز برای کل مخزن سبز نیست.
- اجرای عمومی PR به‌دلیل failure مستقل `Legacy schema registry Host orchestration` ناموفق گزارش شده است؛ job ایزولهٔ LLM Runtime در همان اجرا موفق بوده است.
- full project acceptance در این اجرا skip شده، چون هنوز همهٔ ماژول‌ها standalone اعلام نشده‌اند.
- PR شمارهٔ 917 باز است و هنوز merge نشده است.

جزئیات پیاده‌سازی و شواهد: `app/modules/llm_runtime/docs/INDEPENDENCE.md`.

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

### بررسی دستی runtime — blockerهای اصلی

بررسی `app/main.py` و adapterهای آن نشان داد orchestration مربوط به Task Runtime هنوز کاملاً به مرز بیرونی منتقل نشده است. ممیزی دستی ۸ مسیر زیر را به‌عنوان blocker ثبت می‌کند:

- `app/main.py`: ساخت workerهای Task Runtime، ثبت callableهای دامنه و تزریق callbackهای maintenance.
- `app/host/adapters/learning/learning_tasks.py`: تزریق Task Runtime و connection به handlerهای Learning.
- `app/host/adapters/learning/review_tasks.py`: اجرای درون‌پردازه‌ای handlerهای review.
- `app/host/adapters/learning/curriculum_tasks.py`: wrapper و monkey-patch اجرای curriculum.
- `app/host/adapters/learning/knowledge_graph_tasks.py`: اجرای منطق graph در Host.
- `app/host/adapters/knowledge/lifecycle_tasks.py`: اجرای task اعتبارسنجی Knowledge در Host.
- `app/host/adapters/knowledge/verification_tasks.py`: ترکیب Knowledge با سرویس‌های Host.
- `app/host/adapters/sandbox_tasks.py`: تزریق Task Manager متعلق به Host به Sandbox.
- `sandbox_language_handler` و `factual_verification_handler` نیز به‌صورت callable محلی وارد registry می‌شوند.
- Host هنوز `TaskRuntime` را مستقیماً می‌سازد و callbackهای maintenance/cleanup را به worker تزریق می‌کند.
- fallback مربوط به dead-letter نیز با callable محلی ساخته می‌شود.
- این موارد باید به endpointهای HTTP نسخه‌دار، CLI/subprocess یا فایل تبادلی نسخه‌دار منتقل شوند. Host فقط باید manifestها را کشف کند، endpoint config را بدهد و lifecycle را مدیریت کند.

### وضعیت Task Runtime

- API مستقل `task_runtime.api.create_app()` و `create_router()` اضافه شده است.
- اجرای مستقل از طریق `python -m task_runtime` با پیش‌فرض loopback و پورت 8081 فراهم شده است.
- `task_runtime.api.start_workers()` و `stop_workers()` برای مالکیت lifecycle workerها اضافه شده‌اند؛ این API فقط endpointهای HTTP نسخه‌دار را می‌پذیرد و callableهای Host را رد می‌کند.
- تست‌های مستقل این ماژول و تست Host composition موفق‌اند.
- این قابلیت‌ها هنوز جایگزین worker orchestration درون‌پردازه‌ای `app/main.py` نشده‌اند؛ بنابراین `standalone = false` باقی می‌ماند.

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
| `modules/llm_runtime` | `ollama.py`، `ollama_context.py`، `urls.py`، `transport.py`، `memory.py` و `usage_metrics.py` (provider orchestration، context policy، secure transport، telemetry، persistence، API و scripts مستقل؛ clean-copy test روی Linux و Windows: هرکدام ۱۰۰ تست موفق؛ گیت Host/full-project هنوز باقی است) |
| `modules/task_runtime` | `task_*.py` (queue/event repository، private DB/migrations، lease/fencing، checkpoint، controls، worker/scheduler و API در package؛ Host/external writer cutover باقی است) |
| `modules/storage` | `db.py`، `db_backup.py`، `backup_scheduler.py`، `schema_*.py`، `storage_*.py` |
| `modules/self_improvement` | `self_improvement*.py` |
| `modules/quality` | `answer_quality*.py`، `assessment_review.py` |
| `modules/platform_adapters` | `hardware.py` و `windows_powershell.py`؛ بستهٔ مستقل سخت‌افزار/PowerShell با API تنظیمات تزریقی است. `config.py` |

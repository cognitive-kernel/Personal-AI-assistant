# نقشه وابستگی ماژول‌ها

## هدف و دامنه
این سند اصول معماری وابستگی را تعریف می‌کند. لایه‌بندی زیر یک **فرضیه اولیه** است؛ نقشه قطعی باید از import graph، `module.toml`، `pyproject.toml` و مسیرهای اجرای واقعی استخراج شود.

## اصول معماری

- قراردادها و مدل‌های پایدار در لایه contracts/primitives یا API عمومی مالک تعریف شوند.
- ماژول دامنه نباید implementation داخلی Host را import کند.
- اتصال به سرویس خارجی از طریق port/interface تعریف‌شده و adapter در مرز integration انجام می‌شود.
- وابستگی بین ماژول‌ها باید صریح، یک‌طرفه، حداقلی و نسخه‌پذیر باشد.
- چرخه‌هایی مانند A→B→A ممنوع‌اند.
- دسترسی مستقیم یک ماژول به private state، فایل‌ها یا تنظیمات ماژول دیگر ممنوع است.
- Host می‌تواند به‌عنوان composition root چند ماژول را به هم متصل کند؛ جهت وابستگی نباید از ماژول به Host برگردد.

## لایه‌بندی هدف (نیازمند تطبیق با شواهد)

| لایه مفهومی | ماژول‌ها | مسئولیت نمونه |
|---|---|---|
| پایه و قرارداد | `storage`، `task-runtime`، `platform-adapters` | persistence ports، task contracts و مرزهای platform |
| runtime و اجرا | `llm-runtime`، `sandbox`، `cloud-resources`، `cloud-quota` | اجرای مدل، ایزوله‌سازی، منابع و سهمیه |
| قابلیت‌های دامنه | `knowledge`، `learning`، `ai-learning`، `chat`، `programming`، `research`، `quality`، `experience` | منطق مستقل حوزه‌ای |
| orchestration | `autonomous-engineering`، `self-improvement` | گردش‌کار سطح بالا و ثبت بهبود |

## قواعد جهت وابستگی

| مصرف‌کننده | وابستگی مجاز | وابستگی ممنوع |
|---|---|---|
| هر ماژول | public contracts و third-party dependencies اعلام‌شده | Host private internals و private state ماژول دیگر |
| ماژول دامنه | ports و APIهای عمومی نسخه‌پذیر | import مستقیم پیاده‌سازی داخلی همسایه |
| `autonomous-engineering` | ports برای Git، اجرا و orchestration | coupling سخت به GitHub/Codex یا lifecycle میزبان |
| `self-improvement` | storage/task contracts از طریق interface | نوشتن مستقیم در state خصوصی دیگر ماژول‌ها |
| Host | public APIها و adapters ماژول‌ها | انتقال منطق دامنه و مسئولیت داخلی ماژول به Host |

## چک‌لیست ساخت نقشه واقعی

- [ ] استخراج import graph تمام ۱۷ ماژول
- [ ] استخراج dependencies، dev dependencies و optional extras از تمام `pyproject.toml`ها
- [ ] مقایسه imports واقعی با dependencies اعلام‌شده
- [ ] شناسایی importهای Host به ماژول و ماژول به Host
- [ ] شناسایی چرخه‌ها و وابستگی‌های بین‌ماژولی
- [ ] شناسایی دسترسی مستقیم به فایل، DB، cache و config خارج از مالکیت ماژول
- [ ] تعیین owner هر قرارداد عمومی و داده
- [ ] تعیین نسخه و policy سازگاری قراردادهای مشترک
- [ ] تعیین نقاط تزریق ports و محل پیاده‌سازی adapters
- [ ] تولید نمودار نهایی بر اساس داده واقعی و ثبت آن در این سند

## دفتر ثبت یال‌های وابستگی

| From | To | نوع (`runtime`/`dev`/`optional`/`port`) | دلیل | مجاز؟ | اقدام اصلاحی |
|---|---|---|---|---|---|
| TBD | TBD | TBD | پس از استخراج ثبت شود | TBD | TBD |

## ثبت چرخه‌ها و couplingهای ممنوع

| شناسه | مسیر/چرخه | فایل‌ها | شدت | اقدام | وضعیت |
|---|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD | باز |

## یال‌های وابستگی ممیزی‌شده — Quality (PR #913)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `quality` | Python standard library | runtime | JSONL، SQLite، HTTP client، CLI | بله | بدون third-party runtime dependency |
| `quality` | `quality.answer.v1` endpoint | HTTP contract | تولید پاسخ benchmark | بله | adapter متعلق به خود Quality |
| `quality` | `quality.audit.v1` endpoint | optional HTTP contract | metadata ممیزی منبع | بله | اختیاری؛ در نبود endpoint ادامه بدون audit |
| `quality` | `quality.models.v1` endpoint | HTTP contract | inventory مدل | بله | adapter متعلق به خود Quality |
| `quality` | SQLite اختصاصی | persistence | تاریخچه اجرای redacted | بله | `QUALITY_DB_PATH` و migration مستقل |
| legacy runner | Host / Chat / Ollama | in-process imports | مسیر اجرای قدیمی در `scripts/run_answer_quality_eval.py` | خارج از distribution | Host compatibility adapter؛ بسته Quality به آن وابسته نیست |
| `quality` | هیچ وابستگی بیرونی | package-local application service و CLI | ساخت worksheet داوری انسانی، اعتبارسنجی hash دیتاست و rubric خالی | بله | `quality-adjudicate`؛ بدون model call و بدون امتیاز تجمیعی؛ خروجی حاوی داده حساس باید محلی بماند |

## یال‌های وابستگی ممیزی‌شده — Storage (PR #914)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `storage` core | Python standard library | runtime | SQLite، migration، checksum، backup/restore، scheduler | بله | تنها dependency اجباری |
| `storage.api` | FastAPI و Pydantic | optional | HTTP routes و request validation | بله | در extraهای `http`/`server` |
| `storage.api.app` | Uvicorn | optional | اجرای standalone loopback API | بله | در extra `server` |
| test suite | `httpx2` | test-only | HTTP TestClient | بله | `requirements.txt` و test extra؛ نه core runtime |
| `storage` | `STORAGE_DB_PATH` | configuration | دیتابیس کاتالوگ متعلق به خود ماژول | بله | default مستقل در home کاربر |
| `storage.backup` | مسیرهای DB settings/learning/cloud_resources/task_runtime | injected file-path contract | تهیه snapshotهای verified | مشروط/مجاز | مسیرها صریح از env/config؛ Storage مالک schema یا connection آن DBها نیست |
| Host | `storage.api.routes.create_storage_router` | injected ports | embedding و اتصال به Host | بله | implementation و config Host به داخل Storage import نمی‌شوند |
| Host backup scheduler | Storage scheduler | public API adapter | زمان‌بندی backup | بله | فقط manifest نسخه ۳ با چهار role و metadata معتبر پذیرفته می‌شود |

**شواهد Storage:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **31 تست** و core smoke test موفق در [run #48112964479](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48112964479). Independent Module Tests نیز 31 تست Storage را موفق اجرا کرد.

**محدوده شواهد:** این ماتریس، مرز import داخل package و قراردادهای مشخص‌شده را ثبت می‌کند؛ بررسی همه مصرف‌کننده‌های بیرونی و integration graph کل مخزن هنوز تکمیل نشده است.


## وضعیت تاریخی یال‌های Task Runtime پیش از PR #973 (مبنای PR #915)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `task_runtime` core | Python standard library | runtime | SQLite، queue، lease، lock، scheduler، HTTP client و serialization | بله | بدون third-party runtime dependency |
| `task_runtime.api` | FastAPI و Pydantic | optional | HTTP routes و validation | بله | HTTP extra |
| `task_runtime.__main__` | Uvicorn | optional | standalone ASGI server | بله | HTTP extra و console script |
| `task_runtime` | `TASK_RUNTIME_DB_PATH` | configuration | صف و event store متعلق به ماژول | بله | private SQLite DB و migration history |
| `task_runtime.api.worker_service` | versioned external HTTP task endpoints | port/contract | اجرای task handlerهای ماژول‌های مالک | بله | فقط endpoint map؛ callable handlerها رد می‌شوند |
| Host adapters | `task_runtime` public API | composition adapter | اتصال queue/worker به Host | بله | dependency یک‌طرفه از Host به module |
| Host task registry | Learning/Knowledge callable handlers | transitional in-process | چند task family هنوز خارج از HTTP endpoint است | موقتاً | blocker برای `standalone=true`؛ باید به owner-module endpoints منتقل شود |
| Host runtime | Learning/Sandbox maintenance lifecycle | Host composition/API call | cleanup و نگهداری ماژول‌ها | هنوز debt معماری | schedule/ownership باید به ماژول مالک منتقل شود؛ حذف callback بدون جایگزین مجاز نیست |

**شواهد Task Runtime:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **62 تست** و core smoke test موفق در [run #48114659627](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48114659627).

**محدوده شواهد:** package core مستقل است؛ وجود task handlers و maintenance callbacks در Host composition به معنی ناتمام‌بودن استقلال کامل اجرای همه task families است.


## یال‌های وابستگی ممیزی‌شده — Platform Adapters (PR #916)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `platform_module` core | Python standard library | runtime | PowerShell discovery، subprocess، hardware parsing، JSON، SQLite | بله | بدون third-party runtime dependency |
| `platform_module.adapters.hardware` | `psutil` | optional | CPU/RAM telemetry | بله | فقط `metrics` extra؛ در نبود telemetry resource guard fail-closed |
| `platform_module.cli` | `platform-adapters.diagnostics.v1` | public CLI/JSON contract | ارائه diagnostics مستقل و قابل مصرف | بله | خروجی JSON نسخه‌دار |
| `platform_module.infrastructure.database` | `PLATFORM_ADAPTERS_DB_PATH` | configuration | private SQLite foundation | بله | schema version 0؛ فعلاً بدون domain tables |
| Host `app.hardware` compatibility alias | `platform_module` public API | composition adapter | سازگاری importهای قبلی | بله | Host به module وابسته است؛ module از Host import نمی‌کند |
| LLM Runtime | hardware/resource discovery | duplicated implementation | استقلال و جلوگیری از shared internal dependency | بله، با مالکیت مستقل | نباید Platform Adapters را به‌عنوان private shared package import کند |

**شواهد Platform Adapters:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **62 تست** و core smoke/CLI tests موفق در [run #48116488488](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488488). Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل Platform Adapters موفق است. گزارش قدیمی شکست Host legacy schema registry با کد فعلی هم‌خوان نیست: تست‌ها ۴۰ fingerprint متمایز را بررسی می‌کنند و cutover نسخه ۵۹ تعریف شده است. بازبینی consumerهای واقعی و integration graph کل مخزن هنوز تکمیل نشده است؛ پذیرش Host باید روی SHA جاری دوباره اثبات شود.


## یال‌های وابستگی ممیزی‌شده — LLM Runtime (PR #917)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `llm_runtime` core | Python standard library | runtime | HTTP transport، URL policy، context selection، SQLite، usage telemetry | بله | بدون third-party runtime dependency |
| `llm_runtime.adapters.ollama` | Ollama HTTP API | external service | health، model inventory، chat و embeddings | بله | bounded HTTP client؛ loopback default و timeout |
| `llm_runtime.adapters.ollama` | OpenAI-compatible HTTPS API | optional external service | provider جایگزین برای chat/embeddings | بله | فقط endpoint امن و credential معتبر |
| `llm_runtime.adapters.hardware` | `psutil` | optional | CPU/RAM telemetry | بله | `hardware` و `server` extras؛ بدون telemetry لازم inference fail-closed |
| `llm_runtime.api` | FastAPI/Pydantic | optional | HTTP API نسخه‌دار | بله | `http`/`server` extras |
| `llm_runtime.api.app` | Uvicorn | optional | اجرای standalone server | بله | `server` extra و console entrypoint |
| `llm_runtime.infrastructure.database` | `LLM_RUNTIME_DB_PATH` | configuration | ذخیره usage events | بله | private SQLite schema v1؛ table `model_usage_events` |
| `llm_runtime.application.usage_metrics` | Task ID | external correlation | اتصال رخداد مصرف مدل به task | بله | فقط integer correlation؛ بدون FK یا DB join |
| Host `app.ollama` | LLM Runtime public API | compatibility/composition adapter | حفظ importهای قبلی و تزریق settings snapshot | بله | Host وابسته به module است؛ module از Host import نمی‌کند |
| Host `app.usage_metrics` | Host telemetry adapter / LLM Runtime usage contract | compatibility adapter | سازگاری telemetry قدیمی | مشروط | بررسی دقیق مسیر Host adapter و migration لازم |
| Host legacy migration registry | `llm_runtime.api.learning_legacy_schema.LEGACY_MIGRATIONS` | migration compatibility data | انتقال از shared Learning schema قدیمی | مشروط/مجاز | فقط Host upgrade fragment؛ runtime مستقل LLM Runtime آن را اجرا نمی‌کند |

**شواهد LLM Runtime:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **100 تست** و core smoke test موفق در [run #48118556849](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556849). Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل LLM Runtime موفق است. گزارش قدیمی شکست Host legacy schema registry دیگر blocker جاری مستندشده نیست؛ تست‌های فعلی ۴۰ fingerprint و cutover نسخه ۵۹ را پوشش می‌دهند. بازبینی consumerهای بیرونی و integration graph کل مخزن هنوز تکمیل نشده است.


## یال‌های وابستگی ممیزی‌شده — Sandbox (PR #918)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `sandbox_runner` core | Python standard library | runtime | subprocess، SQLite، filesystem validation، timeouts و bounded IO | بله | بدون third-party runtime dependency |
| `sandbox_runner.adapters.runner` | Docker Engine/CLI | optional external service | اجرای workload داخل container | بله | image digest ثابت، network disabled، read-only mounts، resource limits؛ بدون Host fallback |
| `sandbox_runner.infrastructure.task_runtime_client` | Task Runtime HTTP contract v1 | optional service | managed task creation، lease/checkpoint و terminal task IDs | بله | HTTP client متعلق به Sandbox؛ بدون import از Task Runtime |
| `sandbox_runner.api.routes` | FastAPI/Pydantic | optional | HTTP route factory و request validation | بله | `http`/`server` extras |
| `sandbox_runner.api.app` | Uvicorn | optional | standalone server | بله | `server` extra؛ loopback-only bind |
| `sandbox_runner.application.consent` | `SANDBOX_DB_PATH` | persistence | consent state و append-only audit events | بله | private SQLite schema v1 |
| Host legacy migration registry | `sandbox_runner.api.legacy_schema.LEGACY_MIGRATIONS` | migration compatibility data | انتقال consent از Settings DB قدیمی | مشروط/مجاز | فقط Host upgrade fragment؛ runtime Sandbox آن را اجرا نمی‌کند |
| Learning | Sandbox versioned HTTP API | service contract | اجرای grading و sandbox tasks | بله | Learning orchestrates؛ Sandbox هیچ import از Learning ندارد |

**شواهد Sandbox:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **65 تست** و core smoke test موفق در [run #48120908075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120908075). Real Docker integration و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل Sandbox و real-Docker integration موفق‌اند. گزارش قدیمی شکست Host legacy schema registry blocker جاری نیست؛ پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود. بازبینی consumerهای بیرونی و integration graph کل مخزن هنوز تکمیل نشده است.


## یال‌های وابستگی ممیزی‌شده — Cloud Resources (PR #919)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `cloud_resources` core | Python standard library | runtime | URL normalization، evidence parsing، SQLite، repository و policy | بله | بدون third-party runtime dependency |
| `cloud_resources.api` | FastAPI/Pydantic | optional | HTTP routes و request validation | بله | `http` extra |
| `cloud_resources.api.app` | Uvicorn | optional | standalone loopback API | بله | `http` extra و CLI `cloud-resources-api` |
| `cloud_resources.infrastructure.http_clients` | Task Runtime HTTP contract v1 | optional service | managed tasks، lease/checkpoint و task state | بله | bounded HTTP client؛ no import/DB access |
| `cloud_resources.infrastructure.http_clients` | Research HTTP contract v1 | optional service | source discovery و verified fetch | بله | bounded HTTP client؛ provenance checks |
| `cloud_resources.infrastructure.http_clients` | Cloud Quota HTTP contract v1 | optional service | quota snapshots و consent status | بله | read-only Cloud Resources client؛ no foreign quota mutation |
| `cloud_resources.infrastructure.database` | `CLOUD_RESOURCES_DB_PATH` | persistence | candidate/claim/discovery/plan data | بله | private SQLite schema v10 |
| Host | `cloud_resources.api.create_router` | composition boundary | mount module-owned HTTP routes | بله | Host supplies no service/repository/DB implementation |
| Cloud Resources | peer module private DBs | direct database access | none | ممنوع | all peer interaction stays HTTP-only |

**شواهد Cloud Resources:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **64 تست** و core smoke test موفق در [run #48122298073](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48122298073). Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل Cloud Resources موفق است. گزارش قدیمی شکست Host legacy schema registry blocker جاری نیست؛ پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود. بازبینی consumerهای بیرونی و integration graph کل مخزن هنوز تکمیل نشده است.


## یال‌های وابستگی ممیزی‌شده — Cloud Quota (PR #920)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `cloud_quota` core | Python standard library | runtime | CSV/JSON parsing، subprocess، SQLite و consent persistence | بله | بدون third-party runtime dependency |
| `cloud_quota.api` | FastAPI/Pydantic | optional | HTTP routes و request validation | بله | `http`/`server` extras |
| `cloud_quota.api.app` | Uvicorn | optional | standalone loopback API | بله | `server` extra و `portable-cloud-quota` CLI |
| `cloud_quota.adapters.kaggle_quota_client` | Kaggle CLI | optional external executable | read-only quota CSV query | بله | explicit consent، fixed args، shell=False، allow-listed env و timeout |
| `cloud_quota.adapters.oci_quota_client` | OCI CLI | optional external executable | read-only compute service-limit JSON query | بله | explicit consent، fixed args، shell=False، allow-listed env و timeout |
| `cloud_quota.infrastructure.provider_store` | `CLOUD_QUOTA_DB_PATH` | persistence | Kaggle/OCI consent، audit و snapshots | بله | private SQLite schema v2 |
| Host legacy Cloud Resources routes/store | Cloud Quota public API/HTTP | compatibility integration | migration از provider quota storage قدیمی | مشروط | بررسی و انتقال consumerها/legacy migration باقی است |
| Cloud Resources | Cloud Quota API | service contract | quota snapshots/consent read | بله | HTTP-only؛ no import/DB access |

**شواهد Cloud Quota:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **63 تست** و core smoke test موفق در [run #48124157002](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124157002). Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل Cloud Quota موفق است. گزارش قدیمی شکست Host legacy schema registry blocker جاری نیست؛ پذیرش Host روی SHA جاری همچنان باید جداگانه تأیید شود. بازبینی consumerهای بیرونی و integration graph کل مخزن هنوز تکمیل نشده است.


## یال‌های وابستگی ممیزی‌شده — Knowledge (PR #921)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `knowledge` core | Python standard library | runtime | factual policy، source index، SQLite، metrics و benchmark | بله | بدون third-party runtime dependency |
| `knowledge.api` | FastAPI/Pydantic | optional | source و factual review routes | بله | `http` extra |
| `knowledge.infrastructure.learning_review_client` | Learning reviewer HTTP contract v1 | optional service | semantic/factual review metadata | بله | HTTP-only؛ no import/DB access |
| `knowledge.services.verification` | Sandbox HTTP/runner port | injected port | اجرای factual verification در sandbox | بله | callable/port injection؛ no Sandbox import |
| `knowledge.services.verification` | Task Runtime lease/checkpoint port | injected port | fencing و task lifecycle | بله | primitive contract؛ no Task Runtime import |
| `knowledge.services.verification` | consent/source fetch ports | injected ports | explicit authorization و evidence validation | بله | Host supplies adapters; module has no Host dependency |
| `knowledge.infrastructure.database` | `KNOWLEDGE_DB_PATH` | persistence | claims، evidence، revisions، reviews و source index | بله | private SQLite schema v3 |
| Host legacy migration registry | `knowledge.api.learning_legacy_schema.LEGACY_MIGRATIONS` | migration compatibility data | migration from legacy shared Learning schema | مشروط/مجاز | فقط Host upgrade fragment؛ runtime Knowledge از shared Learning DB استفاده نمی‌کند |

**شواهد Knowledge:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **95 تست** و core smoke test موفق در [run #48125787143](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787143). Acceptance benchmark **10/10**؛ Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** job مستقل Knowledge موفق است. گزارش قدیمی شکست Host legacy schema registry blocker جاری نیست؛ تست‌های فعلی ۴۰ fingerprint و cutover نسخه ۵۹ را در سطح کد پوشش می‌دهند. بازبینی کامل legacy transfer و integration graph کل مخزن هنوز تکمیل نشده است.


## یال‌های وابستگی ممیزی‌شده — Learning (PR #922)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `learning_module` core | Python standard library | runtime | curriculum، assessment، rubric، SQLite، source index و evaluation | بله | بدون third-party runtime dependency |
| `learning_module.api` | FastAPI/Pydantic | optional | review/source/verification route factories | بله | `http` extra |
| `learning_module.infrastructure.task_runtime_client` | Task Runtime HTTP contract v1 | optional service | managed tasks، lease/checkpoint و task state | بله | HTTP-only؛ no import/DB access |
| `learning_module.infrastructure.learning_review_client` | Knowledge reviewer HTTP contract | optional service | review metadata و candidate assessment | بله | bounded HTTP client؛ no import/DB access |
| `learning_module.application.candidate_lifecycle` | reviewer client | injected/module-owned client | optional review enhancement | بله | disabled/unavailable peer به degraded response |
| `learning_module.services.verification` | Sandbox execution port | injected port | اجرای verification code | بله | injected callable; no Sandbox import |
| `learning_module.services.verification` | Task Runtime lease/checkpoint ports | injected ports | task fencing و lifecycle | بله | primitive contract; no Task Runtime import |
| `learning_module.infrastructure.database` | `LEARNING_MODULE_DB_PATH` | persistence | assessment، candidates، curriculum و learning state | بله | private SQLite schema v4 |
| Host legacy migration registry | module-owned `learning_legacy_schema` fragments | migration compatibility | upgrade از shared Learning DB | مشروط/مجاز | fingerprint baseline و cutover جدول‌های Self Improvement در کد فعلی تعریف شده‌اند؛ پذیرش Host روی SHA جاری و بررسی rollback باقی است |

**شواهد Learning:** AST boundary test و clean-copy workflow؛ Linux و Windows هرکدام **282 تست** و core smoke test موفق در [run #48128038723](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038723). Learning Host composition/review integration، Independent Module Tests و Dependency Audit نیز موفق‌اند.

**محدوده شواهد:** گزارش ۴۰/۳۸ و باقی‌ماندن جدول Self Improvement تاریخی است. تست فعلی ۴۰ حالت migration را بررسی می‌کند و cutover نسخه ۵۹ در Host schema registry پیاده‌سازی شده است؛ پذیرش Host روی SHA جاری، migration ownership و integration graph کل مخزن همچنان نیازمند شواهد مستقل هستند.


## یال‌های وابستگی ممیزی‌شده — Self Improvement (PR #971)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `self_improvement` core | Python standard library | runtime | proposal lifecycle، Git orchestration، HTTP consent client و subprocess | بله | بدون Host یا Sandbox Python import |
| `self_improvement.infrastructure.sandbox_client` | Sandbox consent HTTP contract v1 | optional service | دریافت وضعیت consent و runtime از `GET /api/sandbox/consent` | بله | HTTP client متعلق به Self Improvement؛ timeout محدود، عدم دنبال‌کردن redirect و اعتبارسنجی contract version |
| `self_improvement.infrastructure.sandbox_client` | Docker executable و digest-pinned official Python image | optional external executable/runtime | اجرای syntax/behavior checks کاندیدا در container | بله، با consent صریح | `shell=False`، بدون network، workspace فقط‌خواندنی، محدودیت منابع و سقف ترکیبی stdout/stderr؛ overflow/timeout/revocation موجب توقف process می‌شود |
| `self_improvement` | `SELF_IMPROVEMENT_DB_PATH` | persistence | proposal ledger و immutable event history | بله | SQLite خصوصی و migration متعلق به ماژول؛ PR #971 schema را تغییر نداد |
| Host Self Improvement adapter | public Self Improvement service/API | composition boundary | mount و اتصال UI/HTTP به سرویس دامنه | بله | Host composition باقی است؛ package دامنه Host را import نمی‌کند |
| Self Improvement | Sandbox private Python package/DB | direct import/database access | هیچ‌کدام | ممنوع | ارتباط فقط از Sandbox HTTP contract؛ بدون دسترسی مستقیم به DB همسایه |

**شواهد PR #971:** check-runs روی head دقیق `f78825b2c8ae5539ec90e33662228c2d6b29614a` شامل ۳۳ موفق، ۴ skipped، صفر failure و صفر check ناتمام بود. تست مستقل هر ۱۷ ماژول، Self Improvement clean-install/test در Windows، Host composition مرتبط، CodeQL، audit و pip-audit موفق شدند. Full project acceptance و Full Windows suite طبق سیاست توسعه skipped ماندند.

**محدوده شواهد:** این تغییر bounded-output و Windows package isolation را تثبیت می‌کند؛ پذیرش end-to-end Sandbox، lifecycle مستقل Host و عملیاتی‌بودن کل ماژول را اثبات نمی‌کند. `standalone=false` حفظ می‌شود.


## یال‌های وابستگی ممیزی‌شده — Task Runtime external worker boundary (PR #973)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `task_runtime.scripts.external_worker` | `task_runtime.api` | module-internal public API | ساخت API و مدیریت lifecycle worker | بله | تمام پیاده‌سازی داخل package خود Task Runtime است |
| `task-runtime-worker` | `TASK_RUNTIME_TASK_LANES_JSON` / `TASK_RUNTIME_TASK_HANDLERS_JSON` | explicit process configuration | تعریف laneها و endpointهای HTTP نسخه‌دار | بله | config باید صریح و قابل اعتبارسنجی به process داده شود؛ auto-discovery از Host ممنوع است |
| `scripts/run_external_workers.py` | `task_runtime.scripts.external_worker:main` | compatibility entrypoint | حفظ فرمان repository-level قدیمی | بله | wrapper فقط به distribution نصب‌شده وابسته است؛ هیچ import از Host یا sibling ندارد |
| external worker process | module-owned HTTP endpoints | versioned HTTP contract | اجرای taskهای دامنه در processهای مالک | بله | endpoint map از env؛ timeout/auth/error mapping در Task Runtime |
| Host embedded startup | Task Runtime worker API | in-process composition | حفظ رفتار پیش‌فرض سازگار با نسخه‌های فعلی | موقتاً | embedded mode تغییر نکرده؛ جداسازی عملیاتی کامل نیست |
| Host runtime | Learning maintenance | lifecycle ownership | reconciliation و maintenance دوره‌ای Learning | هنوز debt | زمان‌بندی هر ۶۰ ثانیه فعال است؛ ownership باید به lifecycle ماژول‌های مالک منتقل شود |
| Sandbox module lifecycle | Docker cleanup + Task Runtime HTTP client | module-owned maintenance | cleanup دوره‌ای containerهای terminal | بله | PR #975؛ اجرای فوری، retry دوره‌ای و stop محدودشده؛ Host فقط lifecycle را در embedded mode مدیریت می‌کند |

**شواهد PR #973:** head دقیق `91fee47639e8cb2a4a31b034fad96f487c9b5803` با ۱۷/۱۷ تست مستقل ماژول، Host compositionهای مرتبط، Task Runtime clean-install Linux/Windows، Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق شد. Full Test Suite و Full Project Acceptance Suite طبق سیاست توسعه skipped ماندند.

**محدوده شواهد:** external worker launcher دیگر Host را import نمی‌کند؛ این به معنی انتقال default embedded mode، ایجاد supervisor، یا پذیرش crash/restart و deployment عملیاتی نیست. `standalone=false` حفظ می‌شود.


## Sandbox maintenance lifecycle ownership (PR #975)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `sandbox_runner.application.lifecycle` | `sandbox_runner.application.tasks.cleanup_terminal_containers` | module-internal API | اجرای فوری و دوره‌ای cleanup کانتینرهای terminal | بله | thread متعلق به Sandbox؛ interval پیش‌فرض ۶۰ ثانیه، retry پس از خطا و shutdown محدودشده |
| Sandbox standalone FastAPI lifespan | Sandbox lifecycle start/stop | module lifecycle | مدیریت زمان‌بندی در اجرای مستقل سرویس | بله | `create_app()` در lifespan ماژول start/stop می‌کند |
| Host embedded startup/shutdown | Sandbox lifecycle public API | composition adapter | حفظ حالت embedded بدون مالکیت scheduler در Host | بله | `SANDBOX_MAINTENANCE_MODE=embedded` پیش‌فرض؛ Host فقط start/stop می‌کند |
| Host external mode | Sandbox service process | deployment configuration | جلوگیری از scheduler تکراری در اجرای جداگانه | بله | `SANDBOX_MAINTENANCE_MODE=external`؛ سرویس مستقل Sandbox مالک lifecycle است |
| Host periodic maintenance loop | Sandbox cleanup callback | direct scheduling | زمان‌بندی cleanup توسط Host | خیر | از Host loop حذف شد؛ Host دیگر `cleanup_terminal_containers` را فراخوانی نمی‌کند |

**شواهد PR #975:** head دقیق `27dfafbd8f67f5628cfe413e576a2efdee173a30`؛ تست Host startup/lifecycle، Sandbox clean-install/module tests، ماتریس مستقل ۱۷ ماژول، Sandbox real-Docker integration، Windows regressions، Browser smoke، CodeQL، Module Isolation Audit و Dependency Audit موفق شدند. Full Test Suite و Full Project Acceptance Suite عمداً skipped ماندند.

**محدوده شواهد:** انتقال زمان‌بندی cleanup به Sandbox انجام شده است؛ این تغییر supervisor عملیاتی، health-based restart، process crash/recovery یا پذیرش کامل Sandbox را اثبات نمی‌کند. Learning maintenance همچنان در Host هر ۶۰ ثانیه اجرا می‌شود و انتقال مالکیت آن باقی است.


## نقشه استخراج‌شده از کد — ممیزی CI در 2026-12-21

**منبع:** خروجی module-isolation-audit از اجرای workflow شماره [50736085499](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50736085499)، روی commit شاخه PR #1074 (`5b2f3c446c5d6c01495ea9ecf4330c032bcb7979`). این گزارش از AST و فهرست فایل‌های Git استخراج شده و هیچ فایل یا دیتابیس برنامه را تغییر نداده است.

### خلاصه شواهد

| شاخص | نتیجه |
|---|---:|
| فایل‌های Python ممیزی‌شده | 1,453 |
| فایل‌های tracked با مالک نامشخص | 0 |
| فایل‌های tracked ماژولی خارج از پوشه مالک | 0 |
| یال‌های Import استخراج‌شده | 7,507 |
| خطای Parse | 0 |
| Import مستقیم بین دو مالک ماژول | 0 |
| Importهای Host به ماژول‌ها (شامل app، tests و scripts) | 349 |
| یال‌های ماژول به Host در محدوده legacy detector | 0 |
| نقض مرز Import ماژول | 0 |
| نقض مرز UI بین ماژول‌ها | 0 |
| نقض قرارداد مالکیت دیتابیس در 17 ماژول | 0 |
| فراخوانی‌های dynamic import شناسایی‌شده | 120 |
| فراخوانی‌های dynamic import بدون target استاتیک | 29 |
| dynamic file load شناسایی‌شده | 0 |
| فایل‌های دارای marker حساس به مسیر/فایل‌سیستم | 628 |

### اتصال‌های مستقیم Host به ماژول‌ها

تعداد زیر از یال‌های Import استاتیک استخراج شده است. شمارش شامل فایل‌های app/، tests/ و scripts/ است و نباید به‌عنوان تعداد وابستگی‌های production-only تفسیر شود.

| ماژول مقصد | تعداد Import از Host |
|---|---:|
| learning | 85 |
| knowledge | 40 |
| task_runtime | 40 |
| autonomous_engineering | 32 |
| experience | 32 |
| research | 21 |
| chat | 16 |
| llm_runtime | 15 |
| cloud_quota | 10 |
| cloud_resources | 10 |
| ai_learning | 9 |
| programming | 8 |
| quality | 8 |
| sandbox | 8 |
| self_improvement | 8 |
| storage | 4 |
| platform_adapters | 3 |
| **جمع** | **349** |

### تفسیر و محدودیت ممیزی

- صفر بودن Import مستقیم بین ماژول‌ها فقط درباره Importهای Python قابل‌تشخیص با AST در این snapshot صدق می‌کند؛ قراردادهای HTTP، CLI، فایل، process، environment، DB، queue و lifecycle را پوشش نمی‌دهد.
- صفر بودن legacy module-to-host edges به معنی حذف تمام وابستگی‌های عملیاتی به Host نیست؛ این شاخص فقط محدوده detector فعلی را گزارش می‌کند.
- 29 فراخوانی dynamic import بدون target استاتیک در کل محدوده اسکن وجود دارد. بررسی دستی و تعیین اینکه کدام مورد به ماژول‌ها مربوط است همچنان لازم است.
- 628 فایل دارای markerهایی مانند __file__، Path.cwd()، SQLite، lock، lease یا checkpoint هستند؛ وجود marker به‌تنهایی خطا نیست، اما نیازمند ارزیابی portability و مالکیت است.
- گزارش audit_gate_passed=true و بدون blocker بود؛ این Gate صرفاً کنترل‌های پیاده‌سازی‌شده در audit.py را تأیید می‌کند و جایگزین پذیرش استقلال عملیاتی نیست.
- هر 17 قرارداد دیتابیس از نظر وجود adapter، test و تنظیم مسیر اختصاصی در این ممیزی بدون خطا بودند؛ با این حال هر 17 manifest همچنان standalone=false هستند.

### اقدامات بعدی بر مبنای این شواهد

1. تفکیک 349 اتصال Host به سه گروه production، test و tooling و ثبت مصرف‌کننده‌های واقعی هر ماژول.
2. تکمیل فهرست قراردادهای HTTP/CLI/file و نسخه‌بندی آن‌ها؛ به‌خصوص ارتباط Task Runtime با task ownerها.
3. بازبینی 29 dynamic import حل‌نشده و ثبت موارد مجاز/غیرمجاز با دلیل.
4. بررسی 628 مورد path-sensitive و انتخاب مواردی که واقعاً مانع نصب و اجرای clean-copy هستند.
5. تکمیل ممیزی‌های جداگانه DB، lifecycle، worker recovery، Windows و امنیت پیش از تغییر standalone=true.

**وضعیت:** این بخش نقشه Import استاتیک را از حالت فرضیه خارج می‌کند؛ نقشه کامل وابستگی‌های عملیاتی و تأیید استقلال 17 ماژول هنوز باز است.

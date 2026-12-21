# چک‌لیست اصلی استقلال ۱۷ ماژول

## تعریف استقلال

یک ماژول زمانی مستقل است که بتوان آن را در محیط تمیز و بدون نصب کل Host نصب، import، پیکربندی، اجرا و تست کرد. وابستگی‌های runtime آن باید صریح و حداقلی باشند؛ قراردادهای تعامل با Host روشن باشند؛ و ماژول به مسیرها، state، تنظیمات یا چرخه‌عمر خصوصی Host وابستگی پنهان نداشته باشد.

وجود `module.toml`، `pyproject.toml` یا پوشه `tests` به‌تنهایی استقلال را اثبات نمی‌کند.

## معیارهای پذیرش اجباری برای هر ماژول

- [ ] `module.toml` معتبر و کامل است: شناسه، نسخه، وضعیت، قابلیت‌ها و قراردادهای لازم.
- [ ] `pyproject.toml` بسته قابل نصب مستقل تعریف می‌کند.
- [ ] نام توزیع و نام import مستند و قابل پیش‌بینی است.
- [ ] تمام runtime dependencies در بخش صحیح و با نسخه/محدوده مناسب تعریف شده‌اند.
- [ ] وابستگی‌های اختیاری به‌درستی در extras تعریف شده‌اند و در مسیر اصلی پنهان نیستند.
- [ ] نصب در virtualenv تمیز بدون نصب کل برنامه موفق است.
- [ ] import از working directory خارج از ریشه مخزن موفق است.
- [ ] ماژول entry point یا smoke test مستقل دارد.
- [ ] تست‌های ماژول به‌تنهایی قابل collection و اجرا هستند.
- [ ] تست‌ها در محیط تمیز پاس می‌شوند؛ skipها و دلیلشان ثبت شده است.
- [ ] قراردادهای ورودی/خروجی، خطاها و API عمومی مستند و در صورت نیاز versioned هستند.
- [ ] دسترسی به قابلیت‌های Host فقط از طریق ports/interfaces و dependency injection انجام می‌شود.
- [ ] ماژول به private internals یا فایل‌های اجرایی Host import وابسته ندارد.
- [ ] چرخه import و وابستگی ناخواسته بین ماژول‌ها وجود ندارد.
- [ ] مالکیت داده، فایل، cache، migration و تنظیمات روشن است.
- [ ] مسیرهای فایل و package data در سیستم‌عامل‌های پشتیبانی‌شده درست بسته‌بندی شده‌اند.
- [ ] اسرار، مجوزها، دسترسی شبکه و اجرای subprocess حداقلی و صریح هستند.
- [ ] تست architecture fitness/dependency boundary وجود دارد.
- [ ] مستندات نصب، پیکربندی، اجرا، تست و محدودیت‌ها کامل است.
- [ ] مقدار `standalone` فقط بعد از اثبات معیارهای لازم به `true` تغییر می‌کند.

## فهرست ۱۷ ماژول و اقدام اولیه

| ماژول | نام بسته | وضعیت اولیه/اولویت بررسی |
|---|---|---|
| `ai-learning` | `portable-ai-learning` | بررسی dependencies، extras، clean install، import و تست مستقل |
| `autonomous-engineering` | `portable-autonomous-engineering-primitives` | طبق بررسی قبلی `standalone=false`؛ انتقال orchestration و GitHub/Codex/Ollama/Host lifecycle به ports؛ رفع هشدارهای package-data |
| `chat` | `portable-chat-module` | بررسی مرز Host، public API و dependencies |
| `cloud-quota` | `portable-cloud-quota-module` | PR #1076 در main ادغام شد؛ clean install Linux/Windows، Host quota routes/consent و legacy DB migration موفق؛ standalone=true |
| `cloud-resources` | `portable-cloud-resource-primitives` | PR #1077 در main ادغام شد؛ Host consumers و versioned HTTP integration موفق؛ standalone=true |
| `experience` | `portable-experience` | PR #1079 در main ادغام شد؛ clean-install Linux/Windows، schema v7، Host routes/lifecycle، Task Runtime/Research/Learning/Sandbox peer integration موفق؛ `standalone=true` |
| `knowledge` | `portable-knowledge-primitives` | بررسی storage ports و قراردادهای داده دانش |
| `learning` | `portable-learning` | بررسی مرز مسئولیت با `ai-learning` |
| `llm-runtime` | `portable-llm-runtime` | PR #1082 در main ادغام شد؛ Linux/Windows، Host settings/provider security، usage telemetry و schema registry موفق؛ standalone=true |
| `platform-adapters` | `portable-platform-adapters` | PR #1075 در main ادغام شد؛ Windows PowerShell واقعی و Host compatibility موفق؛ standalone=true |
| `programming` | `portable-programming-assistance` | PR #1083 در main ادغام شد؛ Task Runtime/LLM Runtime HTTP و Host task/router integration موفق؛ standalone=true |
| `quality` | `portable-answer-quality-primitives` | PR #1078 در main ادغام شد؛ clean-install و تست‌های مستقل Linux/Windows، CLIهای مستقل، Host runner compatibility و Dependency Audit موفق؛ `standalone=true` |
| `research` | `portable-research` | بررسی API، telemetry و اتصال ابزارها |
| `sandbox` | `portable-sandbox-runner` | PR #1080 در main ادغام شد؛ clean install Linux/Windows، Host consumers و real Docker pinned image موفق؛ standalone=true |
| `self-improvement` | `portable-self-improvement-ledger` | PR #1086 در main ادغام شد؛ Host routes، GitHub lifecycle، legacy migration و Linux/Windows tests موفق؛ standalone=true |
| `storage` | `portable-storage-primitives` | بسته مستقل و API loopback در main؛ Linux/Windows isolated tests و core smoke evidence موجود؛ backup v3 چهارپایگاهی و restore مرحله‌ای پیاده‌سازی شده؛ `standalone=false` تا پذیرش عملیاتی، staging restore/rollback و integration نهایی |
| `task-runtime` | `portable-task-runtime-contracts` | PR #1081 در main ادغام شد؛ Host lifecycle، external mode، versioned HTTP، lease/checkpoint و crash/restart recovery روی Linux/Windows موفق؛ standalone=true |

## برگه پیگیری مستقل هر ماژول

برای هر ماژول یک نسخه از این بخش تکمیل شود:

### نام ماژول: `TBD`

- مسئول/مالک:
- وضعیت: `NOT_STARTED` / `IN_PROGRESS` / `BLOCKED` / `DONE`
- branch و آخرین commit:
- وابستگی‌های مستقیم:
- وابستگی‌های اختیاری:
- ماژول‌ها/Host ports موردنیاز:
- مشکلات معماری و فنی:
- PRها یا commitهای مرتبط:

**معیارهای پذیرش**
- [ ] manifest و بسته‌بندی
- [ ] dependencies و extras
- [ ] نصب clean environment
- [ ] import خارج از مخزن
- [ ] entry point / smoke test
- [ ] تست‌های مستقل و نتیجه بدون خطای غیرموجه
- [ ] ports/contracts و نبود Host coupling
- [ ] نبود cycle و dependency غیرمجاز
- [ ] data/config ownership
- [ ] Windows validation در صورت پشتیبانی
- [ ] مستندات تکمیل‌شده
- [ ] مقدار `standalone` با شواهد به‌روزرسانی شده

- شواهد/لینک CI:
- موارد انجام‌شده:
- موارد باقی‌مانده:
- گام بعدی:
- تاریخ تأیید استقلال:

## ترتیب اجرای پیشنهادی

این ترتیب اولیه است و پس از استخراج dependency graph واقعی باید بازبینی شود:

1. پایه‌ها: `storage`، `task-runtime`، `platform-adapters`
2. runtime و زیرساخت: `llm-runtime`، `sandbox`، `cloud-resources`، `cloud-quota`
3. قابلیت‌های دامنه: `knowledge`، `learning`، `ai-learning`، `chat`، `programming`، `research`، `quality`، `experience`
4. orchestration و بهبود: `autonomous-engineering`، `self-improvement`

## دروازه نهایی تفکیک

- [ ] معیارهای اجباری تمام ۱۷ ماژول پاس شده‌اند.
- [ ] هیچ import cycle یا dependency غیرمجاز باقی نمانده است.
- [ ] نصب و تست مستقل تمام ماژول‌ها در محیط تمیز موفق است.
- [ ] smoke/contract testها موفق هستند.
- [ ] تست یکپارچه کل پروژه موفق است.
- [ ] مستندات و migration log کامل‌اند.
- [ ] CI شاخه integration سبز است.
- [ ] diff نهایی نسبت به `main` بازبینی شده است.
- [ ] تأیید نهایی پیش از merge به `main` ثبت شده است.

## پیگیری جاری — Quality

- [x] تعریف قراردادهای HTTP نسخه‌دار برای answer، audit اختیاری و model inventory
- [x] افزودن CLI مستقل و console entry point
- [x] افزودن تست مرز import و تست قراردادهای HTTP
- [x] تقویت تست نصب ایزوله و بررسی نبود import از `app`
- [x] تست مستقل Linux موفق (۵۲ تست روی SHA `ce0ab2642b1472d50028f834f6a1a0775b78e906`)
- [x] Windows clean-install خارج از checkout و تست مستقل Quality: **۶۷ passed** روی PR #969؛ [run](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49754172246).
- [x] انتقال ساخت worksheet داوری انسانی به package و CLI مستقل `quality-adjudicate`؛ اسکریپت قدیمی فقط compatibility wrapper است.
- [x] Dependency Audit موفق
- [x] بررسی runner قدیمی: `scripts/run_answer_quality_eval.py` به‌عنوان Host compatibility/orchestration adapter خارج از distribution باقی می‌ماند؛ بسته Quality به آن وابسته نیست
- [x] بازبینی بسته‌بندی و تست Linux/Windows روی `main`؛ PR #967 و PR #969 ادغام شدند.
- [x] انتقال human-adjudication builder به package مستقل و حفظ privacy-safe CLI output.
- [ ] بازبینی Host consumers و integration gateها
- [ ] اجرای integration gateهای کل پروژه
- [ ] فقط پس از تکمیل دروازه‌ها، تصمیم درباره تغییر `standalone=false` به `true`

## پیگیری جاری — Storage

- [x] همسان‌سازی نام distribution در `pyproject.toml` و `module.toml`
- [x] حذف dependency اجباری استفاده‌نشده و جداسازی HTTP dependencies در extras
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] اصلاح scheduler برای الزام manifest نسخه ۳ با چهار store و metadata معتبر
- [x] Linux isolated tests: **31 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **31 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Storage isolated job موفق، **31 passed**
- [x] Host scheduler regression fixtures با قرارداد backup v3 هم‌تراز شدند
- [x] ثبت گزارش تکمیل و شواهد CI
- [x] پیاده‌سازی backup v3 برای settings، learning، cloud_resources و task_runtime و restore مرحله‌ای بدون تغییر دیتابیس زنده
- [x] تست‌های منفی backup/restore: فرمت‌های v1/v2، checksum/schema tampering، manifest نامعتبر، عدم overwrite، جلوگیری از restore داخل bundle، مسیرهای DB تکراری و cleanup شکست؛ PR #1032 با merge commit `fb0393eb1a2bf2659e28d656c04e3d3e810665f2`: Storage isolated برابر ۳۹ passed در Linux و ۳۹ passed در Windows، clean-install هر دو سیستم‌عامل موفق
- [ ] بازبینی کامل diff و consumerهای فعلی Storage
- [ ] integration tests مربوط به backup/restore و migration
- [ ] full-project integration و local Windows validation
- [ ] بازبینی نهایی و تعیین وضعیت `standalone`

**قاعده پیشروی:** ماژول بعدی پس از موفقیت تست‌های مستقل، clean-install و مرز معماری ماژول جاری می‌تواند آغاز شود؛ اما هیچ ماژولی تا تکمیل دروازه نهایی، `standalone=true` یا آماده merge به `main` اعلام نمی‌شود. تست یکپارچه کل پروژه همچنان شرط نهایی integration است.


## پیگیری جاری — Task Runtime

- [x] همسان‌سازی distribution metadata و افزودن console script `task-runtime`
- [x] جداسازی HTTP dependencies در extra اختیاری و test-client در `requirements.txt`
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] تقویت clean-install test با `--no-deps`، `-I -S` و بررسی نبود optional dependencies
- [x] Linux isolated tests: **62 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **62 passed**
- [x] Windows core clean-install smoke test
- [x] ثبت گزارش تکمیل و شواهد CI
- [x] انتقال task handlerهای فعال Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research به endpointهای HTTP نسخه‌دار؛ manifest جاری `remaining_in_process_task_families=[]` را ثبت می‌کند.
- [x] انتقال maintenance دوره‌ای Learning، Knowledge، AI Learning و Sandbox به lifecycle ماژول‌های مالک؛ manifest جاری `remaining_host_maintenance_callbacks=[]` را ثبت می‌کند.
- [x] افزودن supervisor فرایند خارجی با health probe، restart budget/backoff و shutdown/reap.
- [x] افزودن تست مستقل خروج ناگهانی process، بازیابی checkpoint پس از انقضای lease و رد نوشتن worker قدیمی در `app/modules/task_runtime/tests/test_process_recovery.py`.
- [x] اجرای تست crash/recovery در Task Runtime clean-install مستقل Linux و Windows و ماتریس وابستگی‌های مستقیم؛ PR #1030 exact-head CI موفق و merge commit `ffe686fdd36cd10dbce007bfdd4400df8dc80056`.
- [ ] تکمیل تست end-to-end تمام task typeها از طریق endpointهای نسخه‌دار، شامل timeout، retry، cancellation و checkpoint.
- [ ] اجرای crash/restart و lease recovery روی Windows target host و ارزیابی چند worker هم‌زمان.
- [ ] پذیرش Windows service lifecycle، deployment automation، restart و shutdown عملیاتی.
- [ ] full-project integration پس از تکمیل استقلال عملیاتی همه ماژول‌ها.
- [ ] بازبینی نهایی و تعیین وضعیت `standalone`.

**وضعیت Task Runtime:** `standalone=true`؛ Host lifecycle، external mode، versioned HTTP contracts، lease/checkpoint، crash/restart و recovery روی Linux/Windows پذیرفته شده‌اند؛ PR #1081 در main ادغام شده است.


## پیگیری جاری — Platform Adapters

- [x] یکسان‌سازی distribution و import package
- [x] افزودن CLI مستقل `platform-adapters` و `python -m platform_module`
- [x] تعریف قرارداد JSON تشخیصی `platform-adapters.diagnostics.v1`
- [x] ثبت schema_version=0 و مالکیت private SQLite foundation
- [x] اختیاری‌کردن psutil در metrics extra؛ core runtime بدون dependency ثالث
- [x] اصلاح تست database برای استفاده از public package به‌جای import از `app`
- [x] افزودن AST import-boundary test
- [x] Linux isolated tests: **62 passed**
- [x] Linux core clean-install smoke test و CLI entrypoint
- [x] Windows isolated tests: **62 passed**
- [x] Windows core clean-install smoke test و CLI entrypoint
- [x] Independent Module Tests: Platform Adapters isolated job موفق، **62 passed**
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی consumerهای فعلی `app.hardware` و compatibility aliases
- [ ] بررسی عدم coupling با LLM Runtime و سایر مصرف‌کننده‌ها
- [ ] تست عملی PowerShell در Windows؛ فراتر از mocked capability tests
- [ ] full-project integration و local Windows validation
- [ ] بازبینی نهایی PR #916 و تعیین وضعیت `standalone`

**وضعیت Platform Adapters:** `standalone=true`؛ Linux/Windows، Host alias contract و PowerShell واقعی Windows پذیرفته شده‌اند؛ PR #1075 در main ادغام شده است.


## پیگیری جاری — LLM Runtime

- [x] تأیید core runtime بدون third-party runtime dependency
- [x] نگه‌داشتن psutil و HTTP/server dependencies در extras اختیاری
- [x] اصلاح test-only legacy schema import به public package
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] افزودن HTTP extra مطابق shared module test runner
- [x] تقویت isolated packaging smoke test برای نبود Host و optional dependencies
- [x] تست server extra، API factory و console entrypoint
- [x] Linux isolated tests: **100 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **100 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: LLM Runtime isolated job موفق، **100 passed**
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی consumerهای Host مانند `app.ollama` و `app.usage_metrics`
- [ ] بازبینی migration fragment قدیمی Learning در Host composition
- [ ] بررسی remote API security و provider integration واقعی
- [ ] full-project integration پس از رفع blockerهای Learning schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #917 و تعیین وضعیت `standalone`

**قاعده LLM Runtime:** package core مستقل و تست‌های اختصاصی Linux/Windows موفق‌اند؛ اما تا بازبینی compatibility adapters، legacy migration surface و integration کل پروژه، `standalone=false` باقی می‌ماند.


## پیگیری جاری — Sandbox

- [x] حذف mandatory third-party runtime dependencies از core package
- [x] جداسازی FastAPI/Pydantic/Uvicorn در extras اختیاری
- [x] حذف OpenTelemetry dependency استفاده‌نشده
- [x] اصلاح test imports برای public package و حذف Host-only test coupling
- [x] افزودن AST import-boundary test
- [x] افزودن standalone FastAPI app و server entrypoint
- [x] enforce کردن loopback-only bind و رد non-loopback hosts
- [x] Linux isolated tests: **65 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **65 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Sandbox isolated job موفق، **65 passed**
- [x] Real Docker integration CI موفق با digest-pinned image
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی Task Runtime HTTP contract و lease/checkpoint semantics
- [ ] بازبینی Host consumers و Settings legacy consent migration
- [ ] full-project integration پس از رفع blockerهای Learning schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #918 و تعیین وضعیت `standalone`

**وضعیت Sandbox:** `standalone=true`؛ clean install Linux/Windows، Host consumer contracts، consent/migration و real-Docker isolation پذیرفته شده‌اند؛ PR #1080 در main ادغام شده است.


## پیگیری جاری — Cloud Resources

- [x] تکمیل package-dir mapping برای تمام subpackages
- [x] core runtime بدون mandatory third-party dependencies
- [x] اختیاری‌کردن FastAPI/Pydantic/Uvicorn و HTTP TestClient extras
- [x] اصلاح test-only Host import به public package
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] تقویت core clean-install smoke test برای نبود Host/peer/HTTP dependencies
- [x] schema version 10 و private repository operations در isolated packaging test
- [x] Linux isolated tests: **64 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **64 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Cloud Resources isolated job موفق، **64 passed**
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی Task Runtime/Research/Cloud Quota HTTP contracts و failure handling
- [ ] بازبینی Host consumers و migration compatibility
- [ ] full-project integration پس از رفع blockerهای Learning schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #919 و تعیین وضعیت `standalone`

**وضعیت Cloud Resources:** `standalone=true`؛ Linux/Windows، Task Runtime/Research/Cloud Quota contracts، Host composition و migration پذیرفته شده‌اند؛ PR #1077 در main ادغام شده است.


## پیگیری جاری — Cloud Quota

- [x] حذف FastAPI/Pydantic از mandatory core runtime
- [x] تعریف HTTP/server/test extras
- [x] تکمیل package-dir mapping برای API/domain/adapters/infrastructure
- [x] اصلاح Host-only test imports به public package
- [x] افزودن AST import-boundary test
- [x] تفکیک core، HTTP extra و server extra packaging tests
- [x] core clean-install smoke test با نبود Host و optional dependencies
- [x] schema v2/private provider store و consent initialization
- [x] Linux isolated tests: **63 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **63 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Cloud Quota isolated job موفق
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی Host consumers و legacy Cloud Resources migration
- [ ] تست عملی active/unavailable/timeout behavior برای provider CLIها
- [ ] بازبینی loopback API security و token configuration
- [ ] full-project integration پس از رفع blockerهای Learning schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #920 و تعیین وضعیت `standalone`

**وضعیت Cloud Quota:** `standalone=true`؛ Linux/Windows، Host facade/route/consent و legacy database migration پذیرفته شده‌اند؛ PR #1076 در main ادغام شده است.


## پیگیری جاری — Knowledge

- [x] حذف FastAPI/Pydantic/OpenTelemetry از mandatory core runtime
- [x] تعریف optional HTTP/test extras
- [x] تکمیل package-dir mapping برای API و تمام لایه‌ها
- [x] اصلاح Host-only test imports در public API و legacy transfer tests
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] تفکیک core clean-install و optional HTTP packaging tests
- [x] core smoke test با نبود Host/HTTP optional dependencies
- [x] private SQLite schema v3 و package-data benchmark assets
- [x] Acceptance benchmark: **10/10**
- [x] Linux isolated tests: **95 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **95 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Knowledge isolated job موفق
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] بازبینی legacy Learning factual-data transfer/rollback
- [ ] تکمیل Host task-ownership cutover
- [ ] بازبینی Sandbox/Task Runtime injected ports و Learning reviewer HTTP contract
- [ ] بررسی source-index DNS-pinned HTTPS/freshness در integration واقعی
- [ ] full-project integration پس از رفع blockerهای Learning schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #921 و تعیین وضعیت `standalone`

**قاعده Knowledge:** نصب و تست مستقل Linux/Windows و benchmark موفق‌اند؛ اما تا تکمیل migration و Host integration، `standalone=false` باقی می‌ماند.


## پیگیری جاری — Learning

- [x] حذف FastAPI/Pydantic/OpenTelemetry از mandatory core runtime
- [x] تعریف optional HTTP/test extras
- [x] اصلاح package-dir و package-data برای API، fixtures، docs، prompts، UI assets و scripts
- [x] اصلاح test-only Host imports در public API، legacy schema، migration، candidate، browser و task tests
- [x] اصلاح generated-artifact CLI برای public package import
- [x] افزودن AST import-boundary test برای منع Host/sibling imports
- [x] core clean-install smoke test با نبود Host/HTTP optional dependencies
- [x] private SQLite schema v4 و package assets در isolated tests
- [x] Linux isolated tests: **282 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **282 passed**
- [x] Windows core clean-install smoke test
- [x] Independent Module Tests: Learning isolated job موفق
- [x] Learning Host composition/review integration موفق
- [x] Dependency Audit موفق
- [x] ثبت گزارش تکمیل و شواهد CI
- [ ] اصلاح schema fingerprint baseline: 40 observed در برابر 38 expected
- [ ] انتقال و حذف `self_improvement_proposals` از Learning legacy schema در Self Improvement ownership migration
- [ ] بازبینی legacy Learning factual-data transfer/rollback و Host task ownership
- [ ] بازبینی Sandbox/Task Runtime ports و Learning reviewer HTTP contract
- [ ] full-project integration پس از رفع blockerهای schema registry
- [ ] local Windows validation
- [ ] بازبینی نهایی PR #922 و تعیین وضعیت `standalone`

**قاعده Learning:** package مستقل Linux/Windows و Host composition/review integration موفق‌اند؛ اما legacy schema registry همچنان blocker است. `standalone=false` باقی می‌ماند.


## پیگیری جاری — AI Learning

- [x] Distribution مستقل `portable-ai-learning` و import package `ai_learning`
- [x] حذف dependencyهای اجباری third-party از core
- [x] تعریف extras مجزای HTTP، server، test و browser
- [x] package mapping صریح برای domain/application/adapters/infrastructure/api
- [x] تعریف CLI مستقل و package-data برای dashboard و browser extension
- [x] AST boundary test برای جلوگیری از Host و sibling imports
- [x] core packaging test بدون optional dependencies و repository imports
- [x] optional HTTP/server packaging tests
- [x] Dedicated GitHub Actions برای Linux و Windows
- [x] Linux isolated: **225 passed** و core clean-install موفق
- [x] Windows isolated: **225 passed** و core clean-install موفق
- [x] Independent Module Tests: `ai_learning (isolated)` موفق
- [x] Dependency Audit موفق
- [x] گزارش تکمیل و migration log ثبت شد
- [ ] بازبینی Host composition و route registration
- [ ] تکمیل Ollama HTTP و DNS-pinned network contract tests
- [ ] بازبینی API loopback security و remote bind denial
- [ ] بازبینی migration upgrade/rollback و عدم دسترسی به Host DB
- [ ] بازبینی browser subprocess lifecycle/recovery روی Linux و Windows
- [ ] رفع Legacy schema registry Host-orchestration blocker
- [ ] full-project acceptance پس از رفع schema gate
- [ ] بازبینی نهایی diff و تعیین وضعیت `standalone`

**قاعده AI Learning:** تست مستقل Linux و Windows سبز است؛ این شرط اجازه انتخاب ماژول بعدی را می‌دهد. با این حال repository-wide schema gate و general test failures جداگانه باز هستند؛ `standalone=false` باقی می‌ماند.


## ماژول بعدی انتخاب‌شده — Experience

- [x] شرط ورود برقرار: AI Learning dedicated Linux/Windows هرکدام 225 تست موفق
- [x] انتخاب `experience` بر اساس مرزهای domain/application/API، DB خصوصی و peer contracts
- [x] ایجاد شاخه `module/experience-independence` از `refactor/independent-module-layout`
- [ ] ممیزی کامل import/dependency graph و package metadata
- [ ] تفکیک core از HTTP/server/test/browser/Docker extras در صورت نیاز
- [ ] بررسی Host/sibling imports و حذف couplingهای مستقیم
- [ ] بررسی private DB ownership و schema migration/rollback
- [ ] بررسی Research/LLM Runtime/Learning/Task Runtime HTTP contracts
- [ ] بررسی Sandbox consent و Docker isolation
- [ ] افزودن architecture/package tests و clean-copy workflow
- [x] Linux isolated tests و clean-install smoke test (job موفق)
- [ ] Windows isolated tests و clean-install smoke test (63 passed, 1 failed؛ core smoke هنوز اجرا نشده)
- [ ] Host composition و full-project acceptance
- [x] مستندسازی شواهد و مانع فعلی در Experience status و migration log
- [ ] رفع WinError 193 در تست Docker runner و اجرای مجدد Windows
- [ ] انتخاب ماژول بعدی فقط پس از موفقیت تست مستقل هر دو سیستم


### Experience — آخرین checkpoint (2026-12-09)

- [x] Linux dedicated job موفق در run #48234831075
- [ ] Windows dedicated job موفق؛ نتیجه فعلی 63 passed / 1 failed
- [ ] اصلاح تست `test_experience_docker_runner_uses_hardened_flags_and_current_consent`؛ خطای فعلی `WinError 193` در mock subprocess
- [ ] اجرای core clean-install smoke test ویندوز پس از رفع شکست
- [ ] انتخاب ماژول بعدی؛ تا سبز شدن هر دو سیستم مسدود است
- [x] ثبت وضعیت واقعی در `EXPERIENCE_MODULE_STATUS.md` و `MODULE_MIGRATION_LOG.md`


### Experience — اصلاح تست Windows و اجرای مجدد (2026-12-09)

- [x] ثبت علت شکست Windows قبلی: اجرای POSIX shebang script در subprocess
- [x] اصلاح تست با fake process مستقل از سیستم‌عامل؛ production code تغییر نکرد
- [x] ثبت commit اصلاح: `12a0d2fbe27579fe48793f1604e5e9f76e348fa7`
- [ ] اجرای مجدد Linux/Windows: run #48248876857؛ در زمان ثبت هر دو job در حال اجرا
- [ ] انتخاب ماژول بعدی تا تأیید موفقیت نهایی هر دو سیستم ممنوع است


### Experience — نتیجه نهایی تست مستقل (2026-12-09)

- [x] Linux isolated tests: **64 passed**
- [x] Linux core clean-install smoke test
- [x] Windows isolated tests: **64 passed**
- [x] Windows core clean-install smoke test
- [x] رفع ناسازگاری POSIX mock در تست Docker runner
- [x] ثبت نتیجه run #48248876857 در گزارش ماژول و migration log
- [ ] Host composition و route registration
- [ ] schema migration/rollback و ownership
- [ ] peer HTTP contract و Sandbox/Docker integration
- [ ] full-project acceptance و local Windows validation
- [ ] بازبینی نهایی PR و تعیین وضعیت `standalone`

**تصمیم:** دروازه تست مستقل Experience در Linux و Windows پاس شده و اجازه انتخاب ماژول بعدی وجود دارد؛ این موضوع به‌تنهایی به معنی standalone کامل یا مجوز merge نیست.


## ماژول بعدی — Research

- [x] Experience Linux isolated tests: **64 passed** و core smoke موفق
- [x] Experience Windows isolated tests: **64 passed** و core smoke موفق
- [x] ثبت شواهد Experience در گزارش و migration log
- [x] انتخاب Research بر اساس ممیزی اولیه metadata و peer/security boundaries
- [x] ایجاد branch `module/research-independence` از `refactor/independent-module-layout`
- [x] ایجاد گزارش برنامه: `RESEARCH_MODULE_STATUS.md`
- [ ] ممیزی dependency/import graph و source security
- [ ] تفکیک core و optional extras
- [ ] architecture/import boundary tests
- [ ] private DB migration/rollback tests
- [ ] peer HTTP contract and fail-closed tests
- [ ] SSRF/DNS pinning/redirect/TLS/response-bound tests
- [ ] clean-copy workflow Linux/Windows
- [ ] Linux isolated tests و core clean-install
- [ ] Windows isolated tests و core clean-install
- [ ] مستندسازی شواهد قبل از انتخاب ماژول بعدی

**قاعده Research:** فقط پس از موفقیت dedicated Linux و Windows test jobs، ماژول بعدی انتخاب می‌شود. `standalone=false` تا تکمیل Host integration و full-project acceptance باقی می‌ماند.


### Research — اجرای اولیه تفکیک

- [x] Core dependencies خالی و extras مستقل تعریف شدند.
- [x] README و راهنمای نصب optional extras به‌روزرسانی شدند.
- [x] Core clean-install و optional API packaging tests بازنویسی شدند.
- [x] AST import-boundary test اضافه شد.
- [x] Dedicated Linux/Windows clean-copy workflow اضافه شد.
- [ ] ممیزی dependency/import graph واقعی و تأیید نیازهای telemetry
- [ ] تست private database migration/checksum/rollback
- [ ] تکمیل security و HTTP peer contract tests
- [ ] Linux isolated workflow موفق
- [ ] Windows isolated workflow موفق
- [ ] رفع تمام CI failures و ثبت شواهد قبل از انتخاب ماژول بعدی


---

# وضعیت جاری و جایگزین snapshotهای قدیمی — 2026-12-19

این بخش وضعیت جاری را ثبت می‌کند و اطلاعات قدیمی‌تر بالا را به‌عنوان تاریخچه نگه می‌دارد. موارد قدیمی مانند «۴۰ fingerprint در برابر ۳۸» یا PRهای قدیمی باز، بدون بررسی وضعیت جدید نباید به‌عنوان blocker جاری گزارش شوند.

## پذیرش clean-install

هر ۱۷ ماژول اکنون شواهد clean-install اختصاصی Linux و Windows دارند. نتایج اخیر که در PRهای جدید ثبت شدند:

| ماژول | Linux | Windows | نتیجه |
|---|---:|---:|---|
| Autonomous Engineering | ۲۳۳ | ۲۱۴ | clean-install و core smoke موفق |
| Chat | ۴۱ | ۴۱ | clean-install و core smoke موفق |
| Programming | ۴۰ | ۴۰ | clean-install و core smoke موفق |
| Research | ۱۰۶ | ۱۰۶ | core بدون mandatory HTTP dependencies؛ smoke موفق |
| Quality | ۶۷ | ۶۷ | core smoke و private SQLite موفق |
| Self Improvement | ۲۲ | ۲۲ | migration و patch validation smoke موفق |
| LLM Runtime | ۹۹ | ۹۹ | core smoke موفق |
| Platform Adapters | ۶۲ | ۶۲ | core smoke و CLI موفق |

برای ۹ ماژول دیگر شواهد clean-install در بخش‌های تاریخی همین سند و PRهای قبلی ثبت شده‌اند. این جدول ادعای استقلال عملیاتی نیست.

## Schema ownership

در main جاری، تمام ۱۷ manifest مقدار صریح `schema_version` دارند:

| ماژول | نسخه |
|---|---:|
| ai_learning | 7 |
| autonomous_engineering | 0 |
| chat | 2 |
| cloud_quota | 2 |
| cloud_resources | 10 |
| experience | 7 |
| knowledge | 3 |
| learning | 6 |
| llm_runtime | 1 |
| platform_adapters | 0 |
| programming | 1 |
| quality | 1 |
| research | 1 |
| sandbox | 1 |
| self_improvement | 1 |
| storage | 0 |
| task_runtime | 1 |

نسخه صفر یعنی در این مرحله migration دامنه‌ای ثبت‌شده‌ای برای آن دیتابیس وجود ندارد؛ این مقدار به‌معنی حذف migration history یا نداشتن نیاز آینده نیست. تست fresh-empty schema برای Autonomous Engineering و Storage و تست migration نسخه ۱ برای Task Runtime اضافه شده‌اند.

## وضعیت legacy Learning schema registry

گزارش قدیمی ۴۰/۳۸ با وضعیت CI جاری هم‌خوان نیست. در PR #1020، job مستقل Legacy schema registry Host orchestration موفق شد؛ `tests/test_schema_registry.py` شامل ۳۰ تست موفق بود. تست fingerprint fixture، backup، row preservation، migration و integrity را پوشش می‌دهد. پذیرش repository-level موفق است؛ بررسی نسخه کپی‌شده از دیتابیس عملیاتی، در صورت نیاز، همچنان باید جداگانه و با backup تأییدشده انجام شود.

## موانع استقلال عملیاتی به تفکیک ماژول

| ماژول | گام باقی‌مانده |
|---|---|
| ai_learning | hardening URL authority و redaction خطاهای DNS/HTTP در PR #1025 ادغام شد؛ legacy schema/Host composition، قراردادهای Ollama، browser worker recovery و independent security review #52 باقی است |
| autonomous_engineering | انتقال orchestration و state/checkpoint lifecycle به ports مستقل |
| chat | legacy conversation schema و audit transfer به migration مالک ماژول |
| cloud_quota | CLI active/unavailable/timeout، Host consumer، migration rollback و loopback security |
| cloud_resources | peer HTTP contracts، Host consumers و migration compatibility |
| experience | peer contracts، Sandbox/Docker integration و Host route/DB integration |
| knowledge | factual-data transfer/rollback، Host task ownership و source-index network security |
| learning | Host legacy cutover، task ownership، Sandbox/Task Runtime ports و reviewer HTTP contract |
| llm_runtime | Host compatibility adapters، legacy migration surface و provider integration/security |
| platform_adapters | consumer compatibility و PowerShell واقعی در Windows |
| programming | Host/LLM Runtime/Task Runtime integration contracts و non-execution boundary |
| quality | Host consumer و CLI/evaluation compatibility |
| research | Host/peer integration و SSRF/DNS/redirect/TLS review |
| sandbox | Task Runtime lease/checkpoint contract و consent migration |
| self_improvement | Host UI composition، Sandbox consent و Docker operational acceptance |
| storage | consumer backup/restore و migration integration |
| task_runtime | supervisor در PR #1022 ادغام شد؛ پذیرش cross-process و multi-worker crash/restart، بازیابی lease/checkpoint در میزبان واقعی و operational acceptance حالت external باقی است؛ manifest جاری task family in-process و Host maintenance callback باقیمانده‌ای ثبت نمی‌کند |

## کنترل‌های مشترک لازم برای اعلام استقلال

- [ ] lifecycle مستقل و قابل مدیریت از بیرون process
- [ ] shutdown/cancellation/timeout و recovery با failure injection
- [ ] APIهای نسخه‌دار و compatibility/error contracts
- [ ] configuration و secrets isolation
- [ ] health/readiness، telemetry و logs مستقل از Host
- [ ] مالکیت کامل persistence، migration، integrity، backup/restore و rollback
- [ ] نبود Host/sibling import و نبود چرخه dependency
- [ ] Host cutover کامل و قابل بازگشت
- [ ] security review و authorization/network boundaries
- [ ] مستندات نصب، اجرا، upgrade و recovery

**تصمیم فعلی — ۲۰۲۶-۱۲-۲۱:** ۹ ماژول از ۱۷ ماژول (platform_adapters، cloud_quota، cloud_resources، quality، experience، sandbox، llm_runtime، task_runtime، programming) دارای standalone=true و در main ادغام شده‌اند. Self Improvement در PR #1085 پس از موفقیت تست‌های Linux/Windows، Host route/GitHub و legacy migration در انتظار تکمیل CI و merge است. ۷ ماژول دیگر هنوز وارد پذیرش نهایی نشده‌اند. Full Test Suite و Full Project Acceptance تا تکمیل و ادغام همه ۱۷ ماژول اجرا نخواهند شد.

## وضعیت PRهای قدیمی

PRهای قدیمی #914، #918، #919، #920، #921، #922، #923 و #925 بسته شده‌اند و merged محسوب نمی‌شوند. قابلیت‌های مفید آن‌ها فقط از طریق PR جدید بر پایه main و پس از بررسی diff منحصربه‌فرد منتقل شوند.


---

## به‌روزرسانی وضعیت — 2026-12-19 پس از ادغام PR #1022

مبنای این ثبت: `main` در commit `d13f0ec47667731a1d897d7d7ef9de52302ed969` و شواهد exact-head مربوط به PR #1022.

- [x] PR #1022 با عنوان «feat(task-runtime): supervise external worker process» در main ادغام شد.
- [x] Task Runtime اکنون supervisor اختیاری برای اجرای worker خارجی دارد؛ health/readiness نسخه‌دار، بررسی loopback بدون proxy، رد redirect، restart محدود با backoff، shutdown کنترل‌شده و reap فرایندهای فرزند پیاده‌سازی شده‌اند.
- [x] تست اختصاصی Task Runtime روی Linux و Windows موفق شد.
- [x] به‌دلیل تغییر workflow مشترک CI، تست‌های مستقل هر ۱۷ ماژول و Host Compositionهای انتخاب‌شده اجرا شدند و همگی موفق بودند.
- [x] Dependency Audit، Module Isolation Audit، CodeQL، Browser E2E، تست‌های اصلی انتخاب‌شده و Windows storage regressions موفق شدند.
- [ ] پذیرش supervisor در میزبان واقعی، multi-worker crash/restart، بازیابی lease/checkpoint در شرایط واقعی و پذیرش Windows target-host هنوز باز است؛ manifest جاری task family in-process و Host maintenance callback باقیمانده‌ای ثبت نمی‌کند.
- [ ] همه manifestها standalone = false نیستند؛ هفت ماژول پذیرفته‌شده در main دارای standalone = true هستند. سایر ماژول‌ها باید گیت‌های عملیاتی خود را طی کنند.
- [ ] Full Test Suite و Full Project Acceptance اجرا نشدند و تا پذیرش استقلال عملیاتی همه ماژول‌ها و ادغام تغییرات مربوطه در main معوق می‌مانند.

شواهد: PR https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1022 ؛ Tests run `50461877518`؛ Independent Module Tests run `50461877487`؛ Task Runtime Standalone run `50461877548`؛ CodeQL run `50461877566`؛ Browser E2E run `50461877499`؛ Dependency Audit run `50461877474`؛ Module Isolation Audit run `50461877484`.


---

## به‌روزرسانی وضعیت — 2026-12-19 پس از ادغام PR #1025

مبنای این ثبت: `main` در commit `66d362991f508fc5009139a5c2ae54e5d1c8843a`؛ PR #1025 با exact head `8b302317dfe7b024dfeaa4787d2b3df86a9dd3fb`.

- [x] URL منابع AI Learning در برابر userinfo خالی، پورت خالی و IPv6 zone سخت‌گیرانه‌تر شد؛ متن خام exceptionهای DNS/HTTP دیگر در رکورد منبع ذخیره نمی‌شود.
- [x] regressionها در test suite متعلق به ماژول قرار گرفتند؛ clean install و ۲۴۶ تست در Linux و ۲۴۶ تست در Windows موفق شدند.
- [x] تست‌های مستقل هر ۱۷ ماژول و Host Compositionهای انتخاب‌شده موفق شدند؛ این اجرا به‌دلیل تغییر مشترک مالکیت فایل‌ها بود و Full Test Suite نبود.
- [x] Module Isolation Audit موفق: tracked_unassigned=0، parse_errors=0، candidate_cross_module_edges=0، module_boundary_violations=0 و database_contract_failures=0 برای ۱۷ قرارداد.
- [x] CodeQL، Dependency Audit، Browser E2E، Windows storage regressions و Change-Based test job موفق شدند.
- [ ] Issue #52 همچنان به independent security review نیاز دارد؛ CI سبز جایگزین reviewer مستقل نیست.
- [ ] ماژول‌های باقی‌مانده تا اثبات lifecycle، recovery، API contract، persistence ownership، Host cutover و سایر معیارهای checklist در standalone = false باقی می‌مانند.
- [ ] Full Test Suite و Full Project Acceptance اجرا نشدند؛ تا استقلال عملیاتی همه ماژول‌ها و ادغام تغییرات مربوطه در main معوق می‌مانند.

شواهد: PR https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1025 ؛ AI Learning Standalone run `50464632460`؛ Independent Module Tests run `50464632414`؛ tests run `50464632441`؛ Module Isolation Audit run `50464632351`؛ CodeQL run `50464632364`؛ Browser E2E run `50464632412`؛ Dependency Audit run `50464632424`.


## تطبیق تکمیلی Issue #769 — API identifier contract

- PR قدیمی #738 به‌صورت مستقیم cherry-pick نمی‌شود؛ فایل تست تاریخی آن در main جاری وجود ندارد.
- قرارداد positive integer path IDs در مسیر جدید با `tests/test_api_contract_inventory.py` پوشش داده شده است: inventory باید `integer_path_parameters_without_positive_minimum == 0` باشد و تمام پارامترهای path عددی مستندشده حداقل ۱ داشته باشند.
- تست HTTP runtime برای ورودی‌های `0` و منفی می‌تواند پوشش تکمیلی باشد؛ این مورد در سطح OpenAPI یک gap پیاده‌سازی فعلی نیست.


## نهایی‌سازی تطبیق legacy PR backlog — 2026-12-19

- [x] #738: integer path IDs در API contract inventory حداقل ۱ دارند؛ تست inventory اکنون در CI هر PR اجرا می‌شود.
- [x] #752: سقف پاسخ Ollama/transport و بازیابی legacy Codex context alias در کد و regressionها وجود دارد.
- [x] #758: VerifyOnly بدون create/load/generate، فقط با بررسی metadata و allocation؛ guard تست شده است.
- [x] #730: adaptive context selection و تست‌های metadata، loaded weights و KV cache موجود است.
- [x] #747: lease epoch/fencing و stale-worker mutation regression موجود است.
- [x] #766: Windows identity/provisioning، ACLهای کم‌دسترسی و broker health/integrity regression موجود است.
- [x] #743: URL authority validation و diagnostic redaction در PR #1025 ادغام شد.
- [x] #744: non-destructive candidate lifecycle و legacy repair tooling در main وجود دارد.
- [x] #745: API contract inventory و اجرای تست در PR CI وجود دارد.
- [ ] operational acceptance چندworker، recovery، Windows target-host، benchmark و ارزیابی انسانی در Issue #290 ادامه دارد؛ independent security review در #52 جداگانه باز است.

Issue #769 پس از تطبیق legacy PRها با main در PR #1028، با state reason completed بسته شد (merge commit 2501c7cb08d938e879ba385e8e5c6b1b02d57cc9). وضعیت جاری manifestها در addendum اجرایی انتهای این فایل ثبت می‌شود.


---

## وضعیت ثبت‌شده پس از PR #1072 — ۲۰۲۶-۱۲-۲۱

- [x] PR #1070: اصلاح مستندات stale مربوط به migration fingerprint، legacy schema cutover و وضعیت Full Project Suite؛ بدون تغییر کد تولیدی یا دیتابیس.
- [x] PR #1071: تست‌های قرارداد HTTP در Task Runtime برای checkpoint/worker identity، retry statusها، permanent failure و fail-closed response validation؛ تست Task Runtime روی Linux/Windows و consumerهای مستقیم موفق.
- [x] PR #1072: محدودسازی triggerهای Browser E2E به تغییرات Host/API/UI و تست مرورگر؛ تست‌های ماژولی همچنان توسط workflowهای مستقل خود اجرا می‌شوند.
- [x] CI هدفمند PR #1072: Browser E2E، CodeQL، Dependency Audit، dashboard smoke و تست‌های عمومی مرتبط موفق.
- [x] استقلال عملیاتی Platform Adapters پس از clean install، تست Linux/Windows، Host alias contract و PowerShell واقعی تأیید شد: **۳/۱۷**.
- [ ] استقلال ۱۶ ماژول دیگر، پذیرش عملیاتی، امنیت مستقل #52 و پذیرش محصول #290 همچنان باز هستند.
- [ ] Full Test Suite و Full Project Acceptance تا استقلال کامل همه ماژول‌ها و ادغام آن‌ها در `main` اجرا نشوند.

مبنای main: `b5aa078dbd94b903215276cf97336ad1cec2794b`.


## پیشرفت اجرایی — ۲۰۲۶-۱۲-۲۱

- [x] PR #1075: تکمیل پذیرش Host compatibility و PowerShell واقعی برای Platform Adapters؛ Linux/Windows isolated، clean install و Host alias contract موفق.
- [x] `app/modules/platform_adapters/module.toml`: پس از عبور از دروازه‌های مستقل، `standalone = true` شد.
- [ ] ۱۶ ماژول دیگر: استقلال عملیاتی و ادغام در `main` باقی است.
- [ ] Full Test Suite تا تکمیل و ادغام هر ۱۷ ماژول اجرا نمی‌شود.


## پیشرفت اجرایی — Cloud Quota

- [x] Host compatibility facades برای Kaggle و OCI تست شدند.
- [x] Host routes و consent contracts تست شدند.
- [x] انتقال داده‌های legacy quota به دیتابیس اختصاصی Cloud Quota تست شد.
- [x] نصب و تست مستقل Linux/Windows و core smoke بدون Host موفق.
- [x] `app/modules/cloud_quota/module.toml`: پس از پذیرش همه گیت‌های این ماژول، `standalone = true` شد.
- [ ] ۱۵ ماژول دیگر باقی‌اند؛ Full Test Suite اجرا نمی‌شود.


## پیشرفت اجرایی — Cloud Resources

- [x] نصب و تست مستقل Linux/Windows و core smoke بدون Host موفق.
- [x] Host composition، discovery lifecycle، Task Runtime lease/checkpoint و schema migration تست شدند.
- [x] Host API routes و قراردادهای quota تست شدند.
- [x] قراردادهای HTTP با Task Runtime، Research و Cloud Quota در تست‌های ماژول و consumerهای مستقیم موفق شدند.
- [x] `app/modules/cloud_resources/module.toml`: پس از پذیرش گیت‌ها، `standalone = true` شد.
- [ ] ۱۴ ماژول دیگر باقی‌اند؛ Full Test Suite اجرا نمی‌شود.


## پیشرفت اجرایی — Quality / ۲۰۲۶-۱۲-۲۱

- [x] Quality clean-install و تست‌های مالکیتی Linux/Windows موفق.
- [x] Host runner compatibility برای Chat/Ollama موفق.
- [x] app/modules/quality/module.toml پس از پذیرش گیت‌ها به standalone = true تغییر کرد.
- [x] PR #1078 در main ادغام شد؛ merge SHA: 820e78c6499a1a6bcee724668d2f8b2ca6061c2a. شمار ماژول‌های مستقل پس از ادغام Experience برابر ۵/۱۷ است.
- [ ] ۱۳ ماژول دیگر باقی‌اند؛ Full Test Suite تا ۱۷/۱۷ اجرا نمی‌شود.


## پیشرفت اجرایی — Experience / ۲۰۲۶-۱۲-۲۱

- [x] clean-install و تست‌های مالکیتی Linux/Windows و core smoke schema v7 موفق.
- [x] Host routes، lifecycle، lease/checkpoint، Research، Learning، Sandbox، consent و UI integration موفق.
- [x] app/modules/experience/module.toml پس از پذیرش گیت‌ها به standalone = true تغییر کرد.
- [x] PR #1079 در main ادغام شد؛ merge SHA: 157bde13ccbfbb265630e861623ddb356d87d9a4. شمار ماژول‌های مستقل ۵/۱۷ است.
- [ ] ۱۲ ماژول دیگر باقی‌اند؛ Full Test Suite تا ۱۷/۱۷ اجرا نمی‌شود.


## پیشرفت اجرایی — Sandbox / ۲۰۲۶-۱۲-۲۱

- [x] Sandbox clean-install و تست‌های مالکیتی Linux/Windows و core smoke موفق.
- [x] Host route/task/consumer tests برای Sandbox، Learning practical و Experience موفق.
- [x] Real Docker integration با image رسمی و digest ثابت در PR #1080 موفق شد.
- [x] app/modules/sandbox/module.toml پس از پذیرش Host و isolated tests به standalone = true تغییر کرد.
- [x] PR #1080 در main ادغام شد؛ merge SHA: 2a2bb8f81a87459701192e05c77263c9f7f51979. شمار ماژول‌های مستقل ۶/۱۷ است.
- [ ] ۱۱ ماژول دیگر باقی‌اند؛ Full Test Suite تا ۱۷/۱۷ اجرا نمی‌شود.


## پیشرفت اجرایی — Task Runtime / ۲۰۲۶-۱۲-۲۱

- [x] Task Runtime clean-install، package tests و core smoke روی Linux/Windows موفق.
- [x] Host queue/API/worker lifecycle، lease fencing، mutation guard و Host facade موفق.
- [x] Host external mode، versioned HTTP integration و direct consumer contracts موفق.
- [x] Cross-process crash/restart، checkpoint recovery و lease fencing روی Linux/Windows موفق.
- [x] Independent Module Tests برای ۱۷ ماژول، Module Isolation Audit، Dependency Audit و CodeQL موفق.
- [x] app/modules/task_runtime/module.toml پس از پذیرش گیت‌ها به standalone = true تغییر کرد.
- [x] PR #1081 در انتظار ادغام است؛ پس از merge تعداد ماژول‌های مستقل ۷/۱۷ خواهد شد.
- [ ] ۱۰ ماژول دیگر باقی‌اند؛ Full Test Suite تا ۱۷/۱۷ اجرا نمی‌شود.


## پیشرفت اجرایی — Programming / ۲۰۲۶-۱۲-۲۱

- [x] Programming clean-install و تست‌های مالکیتی Linux/Windows و core smoke موفق.
- [x] Host task handler، route registration و LLM Runtime HTTP فعال تست شدند.
- [x] Task Runtime و optional Learning HTTP contracts در تست‌های ماژول موفق.
- [x] Programming هیچ کد تولیدشده‌ای را اجرا نمی‌کند؛ اجرای کد خارج از scope این ماژول است و در صورت نیاز فقط از Sandbox استفاده می‌کند.
- [x] app/modules/programming/module.toml پس از پذیرش گیت‌ها به standalone = true تغییر کرد.
- [x] PR #1083 در انتظار ادغام است؛ پس از merge تعداد ماژول‌های مستقل ۸/۱۷ خواهد شد.
- [ ] ۹ ماژول دیگر باقی‌اند؛ Full Test Suite تا ۱۷/۱۷ اجرا نمی‌شود.


## پیشرفت اجرایی — LLM Runtime / PR #1082

- [x] Linux/Windows clean install، core smoke و تست‌های مالکیتی موفق.
- [x] Host settings bridge، Ollama/provider security، usage telemetry privacy، schema registry و Programming HTTP consumer tests موفق.
- [x] Module Isolation Audit، Independent Module Tests، Dependency Audit و CodeQL موفق؛ Full Test Suite skipped ماند.
- [x] PR #1082 در main ادغام شد؛ merge SHA: 699d08fe683f613692922414ab8307dad8075bfb. شمار ماژول‌های مستقل در آن نقطه ۷/۱۷ بود.

## پیشرفت اجرایی — Task Runtime / PR #1081

- [x] Host queue/API/worker lifecycle، lease fencing، mutation guard و external mode موفق.
- [x] Crash/restart، checkpoint recovery و fencing روی Linux/Windows موفق.
- [x] Independent Module Tests برای ۱۷ ماژول، Module Isolation Audit، Dependency Audit، CodeQL و تست‌های هدفمند موفق.
- [x] PR #1081 در main ادغام شد؛ merge SHA: 328275f4a571952cc68b239c7c8642fd4413a361. شمار ماژول‌های مستقل ۸/۱۷ بود.

## پیشرفت اجرایی — Programming / PR #1083

- [x] Linux/Windows clean install، package/core smoke و تست‌های مالکیتی موفق.
- [x] Host task handler، route registration، LLM Runtime HTTP و Task Runtime/Learning contracts موفق.
- [x] Module Isolation Audit، Dependency Audit، CodeQL و تست‌های هدفمند موفق.
- [x] PR #1083 در main ادغام شد؛ merge SHA: 3a2de81b3154ef0a4ede46218661d78f0cf2deef. شمار ماژول‌های مستقل ۹/۱۷ است.

## در حال انجام — Self Improvement / PR #1085

- [x] Linux/Windows clean-copy install، تست‌های مالکیتی و core smoke موفق.
- [x] Host proposal routes، review-only GitHub lifecycle و legacy Learning schema cutover موفق.
- [x] Docker/Sandbox consent contract، fail-closed، output cap، timeout و process termination tests موفق.
- [x] standalone=true در branch PR؛ Module Isolation Audit پس از اصلاح ownership مستندات موفق.
- [ ] تکمیل CI جاری و merge PR #1085.
- [ ] پس از merge: ۱۰/۱۷ مستقل و ۷ ماژول دیگر باقی می‌ماند.


## وضعیت جاری پس از ادغام Self Improvement — ۲۰۲۶-۱۲-۲۱

- [x] PR #1086 ادغام شد؛ merge commit: `da14898e6bfebfe651868c116d83dc35c70fbef2`.
- [x] شمارش مستقیم تمام ۱۷ manifest در main: **۱۰/۱۷ standalone=true**.
- [ ] ۷ ماژول مستقل نشده: ai_learning، autonomous_engineering، chat، knowledge، learning، research، storage.
- [ ] workflow مربوط به Autonomous Engineering روی main با failure و بدون job قابل مشاهده است؛ علت ریشه‌ای هنوز اثبات نشده و نیازمند بررسی check-suite و metadata است.
- [ ] Full Test Suite و Full Project Acceptance تا ۱۷/۱۷ و ادغام همه ماژول‌ها deferred می‌مانند.


---

## وضعیت شمارش پس از ادغام Chat — ۲۰۲۶-۱۲-۲۱

مبنای `main`: `10ae8e02f9615965a58dff4cec9765d7d4110c47`.

**۱۲/۱۷ ماژول پذیرفته‌شده:** `cloud_quota`، `cloud_resources`، `experience`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `sandbox`، `self_improvement`، `storage`، `task_runtime` و `chat`.

**۵ ماژول باقیمانده:** `ai_learning`، `autonomous_engineering`، `knowledge`، `learning` و `research`.

- [x] PR #1091: پذیرش مستقل Chat؛ merge SHA: `10ae8e02f9615965a58dff4cec9765d7d4110c47`.
- [ ] استقلال عملیاتی پنج ماژول باقیمانده و ادغام آن‌ها در main.
- [ ] Full Test Suite و Full Project Acceptance فقط پس از ۱۷/۱۷.

### موانع باقیمانده
- `ai_learning`: Host/legacy-schema cutover و browser/worker recovery.
- `autonomous_engineering`: Host orchestration/lifecycle cutover و recovery؛ علت workflow صفر-job هنوز اثبات نشده.
- `knowledge`: legacy data cutover، task ownership و migration/rollback.
- `learning`: legacy schema cutover، handler fencing و reviewer contract.
- `research`: Host/peer integration و SSRF/DNS/redirect/proxy/TLS review.


---

## Knowledge — به‌روزرسانی مالکیت نوشتن factual claims / PR #1094

- [x] Learning task identity را از طریق قرارداد HTTP نسخه‌دار به Knowledge ارسال می‌کند.
- [x] Knowledge تراکنش خصوصی خود را تا بررسی نهایی Task Runtime lease باز نگه می‌دارد؛ lease نامعتبر موجب rollback می‌شود.
- [x] تست‌های clean-install و module-owned در Linux/Windows، Learning Host integration، Legacy schema registry Host orchestration، Module Isolation Audit، dashboard smoke، Dependency Audit و CodeQL موفق شدند.
- [x] PR #1094 در main ادغام شد؛ SHA: `5819bf13ff2d13e47942002447f94cf5935015fb`.
- [ ] `knowledge/module.toml` همچنان `standalone = false` است. legacy factual tables در Learning باقی‌اند و cleanup/cutover migration و اثبات rollback هنوز لازم است.
- [ ] پیشرفت کل همچنان ۱۲/۱۷ است؛ Full Test Suite اجرا نشده است.


## وضعیت اجرایی — ۲۰۲۶-۱۲-۲۱، پس از ادغام Knowledge

**۱۳/۱۷ ماژول مستقل و ادغام‌شده در main.**

| وضعیت | ماژول‌ها |
|---|---|
| پذیرفته‌شده در main | cloud_quota، cloud_resources، experience، llm_runtime، platform_adapters، programming، quality، sandbox، self_improvement، storage، task_runtime، chat، knowledge |
| باقی‌مانده | ai_learning، autonomous_engineering، learning، research |

- [x] Chat: PR #1091 ادغام شد؛ merge SHA: `10ae8e02f9615965a58dff4cec9765d7d4110c47`.
- [x] Knowledge: PR #1096 ادغام شد؛ merge SHA: `806455313c315a802eec1a32788edd71664a921f`.
- [x] Knowledge legacy factual data با row-count validation به DB مالک Knowledge منتقل شد؛ جداول قدیمی فقط پس از انتقال موفق retire شدند؛ backup و retry در مسیر شکست حفظ شد.
- [ ] ai_learning: تکمیل Host/legacy schema cutover و browser/worker recovery.
- [ ] autonomous_engineering: تکمیل Host orchestration/lifecycle و recovery؛ بررسی workflow صفر-job.
- [ ] learning: تکمیل legacy schema cutover، fencing تمام handlerها و reviewer contract.
- [ ] research: تکمیل Host/peer integration و بازبینی SSRF/DNS/redirect/proxy/TLS.
- [ ] Full Test Suite و Full Project Acceptance تا ۱۷/۱۷ اجرا نشوند.


## وضعیت نهایی — ۲۰۲۶-۱۲-۲۱

**۱۷/۱۷ ماژول مستقل و ادغام‌شده در main.**

| وضعیت | ماژول‌ها |
|---|---|
| انجام‌شده | ai_learning، autonomous_engineering، chat، cloud_quota، cloud_resources، experience، knowledge، learning، llm_runtime، platform_adapters، programming، quality، research، sandbox، self_improvement، storage، task_runtime |
| در حال انجام | Full Project Acceptance Suite روی main |
| باقی‌مانده | هیچ ماژولی در معیار استقلال باقی نمانده است |

- [x] AI Learning — PR #1099.
- [x] Learning — PR #1100.
- [x] Research — PR #1104.
- [x] Autonomous Engineering — PR #1105.
- [x] تمام ۱۷ manifest در main برابر `standalone=true`.
- [ ] ثبت نتیجه Full Test Suite پس از تکمیل اجرای فعلی.
- [ ] بستن Issue #52 (security review) و Issue #290 (UI/accessibility/benchmark/human adjudication) در مسیر پذیرش کلی محصول.



## نتیجه نهایی — ۲۰۲۶-۱۲-۲۱

- [x] استقلال ۱۷/۱۷ ماژول و ادغام در main.
- [x] Full Project Acceptance Suite روی Linux: ۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected.
- [x] Learning artifact verification، Markdown links (۱۷۸ فایل)، import-cycle check و دو benchmark پذیرش.
- [x] قراردادهای Knowledge/Learning و test adapter پس از Full Suite failure اصلاح شدند؛ PR #1107 و #1108 ادغام شدند.
- [x] تست‌های هدفمند Windows برای ماژول‌ها و مصرف‌کنندگان مستقیم موفق شدند.
- [ ] Full Test Suite کامل Windows هنوز اجرا نشده است.
- [ ] Issue #52: بازبینی امنیتی مستقل مرز شبکه Ollama.
- [ ] Issue #290: UI/accessibility، RTL/LTR، benchmark و human adjudication.


---

## وضعیت مرجع نهایی پروژه — ۲۰۲۶-۱۲-۲۱ / مبنای main برابر `635db1263769127eb002936e0a26b33e2167aa9a`

این بخش آخرین وضعیت قابل اتکا است و تمام snapshotهای تاریخی بالاتر/پایین‌تر این سند را از نظر شمارش و وضعیت جاری جایگزین می‌کند.

### استقلال ماژول‌ها

**۱۷/۱۷ ماژول مستقل و در `main` ادغام شده‌اند.** هر ۱۷ فایل `app/modules/*/module.toml` مستقیماً از main بررسی شده و مقدار `standalone = true` دارد:

`ai_learning`، `autonomous_engineering`، `chat`، `cloud_quota`، `cloud_resources`، `experience`، `knowledge`، `learning`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `research`، `sandbox`، `self_improvement`، `storage` و `task_runtime`.

PRهای پذیرش نهایی #1099، #1100، #1104 و #1105 در main ادغام شده‌اند. هدف اصلی این پروژه ــ استقلال عملیاتی و ادغام همه ۱۷ ماژول ــ تکمیل شده است.

### تست‌ها و شواهد

- Full Project Acceptance Suite روی Linux پس از تکمیل ۱۷/۱۷ اجرا و موفق شد: **۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected**؛ مدت ۲۶۳٫۸۸ ثانیه.
- Learning artifact verification، بررسی لینک‌های Markdown برای ۱۷۸ فایل، import-cycle boundary، lexical retrieval benchmark و fail-closed claim-to-test coverage benchmark موفق شدند.
- تست‌های مستقل ماژول‌ها و Host integrationهای مرتبط در Linux/Windows برای پذیرش ماژول‌ها موفق شدند.
- روی main فعلی، CI تست هدفمند، Module Isolation Audit، Task Runtime Standalone، CodeQL و Dependency Audit موفق‌اند.
- **Full Test Suite کامل Windows هنوز اجرا نشده است**؛ اجرای اخیر آن را skipped کرده و تست‌های هدفمند Windows به‌جای آن اجرا شده‌اند. این مورد باید جداگانه تکمیل شود و نباید skipped را passed محسوب کرد.
- اجرای workflow `.github/workflows/autonomous-codex-engineering.yml` روی main با conclusion برابر failure و فهرست صفر job ثبت شده است. علت ریشه‌ای از metadata موجود هنوز اثبات نشده؛ این مورد باز است و نباید با حدس به یک خطای کد نسبت داده شود.
- Full Test Suite پس از رسیدن به ۱۷/۱۷ اجراپذیر شد؛ بنابراین اجرای Full Project Acceptance در این مرحله با قاعده کاربر مغایرت ندارد.

### وضعیت کارها

| وضعیت | موارد |
|---|---|
| انجام‌شده | استقلال و ادغام ۱۷/۱۷ ماژول؛ تست‌های هدفمند Linux/Windows؛ Full Project Acceptance در Linux؛ Module Isolation Audit؛ CodeQL؛ Dependency Audit؛ Change-Based CI |
| در حال انجام | بررسی و رفع علت workflow اختصاصی Autonomous Engineering با failure/zero-job؛ اجرای Full Test Suite کامل Windows؛ بررسی و تعیین تکلیف PR باز #1089 برای انتقال legacy Chat audit؛ جایگزینی مستندات snapshot قدیمی با وضعیت نهایی |
| باقی‌مانده | Issue #52: بازبینی مستقل امنیتی؛ Issue #290: پذیرش UI و دسترس‌پذیری، RTL/LTR، benchmark مدل نسخه‌دار و داوری انسانی؛ شواهد عملیاتی میزبان هدف، soak/load/recovery و تمرین staging restore/rollback؛ فعال‌سازی/راستی‌آزمایی Required Status Checks در تنظیمات مدیریتی GitHub |

### PRهای باز در زمان ممیزی

- #1089: تغییر کد برای انتقال migration داده‌های audit از Learning legacy به مالکیت Chat. این PR هنوز باز است و فایل migration پیشنهادی آن در main فعلی وجود ندارد؛ بنابراین باید diff و تست‌های آن بررسی و سپس یا اصلاح/ادغام شود یا با دلیل فنی بسته شود. این مورد را با استقلال manifest ماژول Chat اشتباه نگیرید.
- #1098: PR مستندات با snapshot قدیمی ۱۳/۱۷؛ پس از ثبت این وضعیت مرجع باید با main همگام یا بسته شود تا شمارش منسوخ در PR باز باقی نماند.

### سیاست تست از این نقطه به بعد

1. تغییر یک ماژول: تست همان ماژول، clean-install و وابستگی‌های مستقیم.
2. تغییر مشترک/قرارداد: تست مصرف‌کنندگان متأثر و contract/integration tests.
3. تغییر دیتابیس: migration، schema compatibility/fingerprint، integrity، rollback و integration مرتبط.
4. تغییر امنیتی: regression امنیتی مرز مربوط، به‌علاوه CodeQL/Dependency Audit در scope مرتبط.
5. Full Test Suite فقط برای نقطه کنترل نهایی یا انتشار و پس از تحقق شرط ۱۷/۱۷ اجرا شود؛ این شرط اکنون محقق شده است.
6. تست‌های مستقل فقط با fixture و منابع مستقل موازی شوند؛ تست‌های لازم از scope حذف نشوند.

هیچ تغییر دیتابیسی در این مرحله انجام نشده است. دیتابیس پروژه در این ممیزی دست‌کاری نشده است. شمار پیشرفت از این پس بر اساس تعداد ماژول‌ها گزارش نمی‌شود؛ هدف ۱۷/۱۷ بسته شده و گزارش پیشرفت باید بر اساس gateهای سراسری محصول و شواهد exact-SHA باشد.

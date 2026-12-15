# وضعیت جامع تکمیل پروژه — 2026-12-15

> گزارش وضعیت مخزن بر اساس شواهد GitHub و CI؛ این گزارش ادعای اجرای عملیاتی روی میزبان واقعی یا اتصال به دیتابیس محلی کاربر ندارد.
>
> **مبنای به‌روزرسانی:** شاخه `main` پس از ادغام PRهای #946، #945، #944، #943، #942، #941، #940 و #939.  
> **قاعده پذیرش:** تست مستقل موفق به‌تنهایی به معنی استقلال عملیاتی یا آمادگی بهره‌برداری نیست.

## 1. خلاصه اجرایی

پروژه شامل ۱۷ ماژول دامنه‌ای است. ساختار package، تست‌های مستقل، قراردادهای HTTP نسخه‌دار، SQLite خصوصی برای برخی ماژول‌ها، migrationهای نسخه‌دار و pipelineهای Linux/Windows در مخزن وجود دارد.

در این نوبت:
- PR #946 (ثبت نتیجه ادغام #945، شواهد CI و وضعیت Autonomous Engineering) پس از موفقیت همه checkهای فعال روی HEAD دقیق در `main` ادغام شد.
- PR #942 (Task Runtime) پس از موفقیت gateهای ثبت‌شده در مستند قبلی در `main` ادغام شد.
- PR #943 (به‌روزرسانی مستند وضعیت) پس از موفقیت Full test suite Linux/Windows، Windows storage regressions، CodeQL و Dependency Audit ادغام شد.
- PR #944 (چرخه نگهداری Host) پس از موفقیت Full test suite Linux/Windows، Windows storage regressions، Independent Module Tests، Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E ادغام شد.
- PR #941 (گزارش وضعیت) و PRهای #940 (Quality)، #939 (گزارش وضعیت) نیز در `main` ادغام شده‌اند.
- PR #939 (این مستندات) پس از موفقیت Full test suite Linux/Windows، Windows storage regressions، CodeQL و pip-audit در `main` ادغام شد.
- SHA ادغام PR #944: `64a1a273c820d784c5d7926a88e69abf6cbad7b2`.
- SHA ادغام PR #943: `5bb35c6e136ad4fe79679eccd57b12968b51c47f`.
- SHA ادغام PR #942: `2205dc3831aec29765a610126894e5db6cf42c13`.
- SHA ادغام PR #940: `5d6fb80a34b8b6e8a73eff4c8dd82251e7fe89fa`.
- SHA ادغام PR #939: `5ba5a5f99f20d5eefc71aca1fa8d014e76916744`.
- همه ۱۷ ماژول در تست‌های مستقل موجود CI بررسی شده‌اند؛ با این حال مقدار `standalone=false` باید تا عبور هر ماژول از پذیرش integration/عملیاتی حفظ شود.
- هیچ اتصال به دیتابیس نصب‌شده کاربر و هیچ migration واقعی در این نوبت اجرا نشده است؛ فقط تست‌های ایزوله CI از دیتابیس موقت استفاده کرده‌اند.
- اجرای Workflow مربوط به Autonomous Engineering با failure ثبت شده و GitHub برای آن Run هیچ Job قابل مشاهده‌ای برنگردانده است؛ علت دقیق هنوز اثبات نشده است.

**نتیجه:** پروژه در وضعیت توسعه و پذیرش مهندسی پیشرفته است، اما هنوز تکمیل نهایی/آماده بهره‌برداری اعلام نمی‌شود.

## 2. تغییرات ادغام‌شده در این نوبت

| PR | تغییر | نتیجه |
|---|---|---|
| #946 | ثبت نتیجه PR #945، شواهد CI و وضعیت Workflow Autonomous Engineering | ادغام شد؛ commit `9bb37721b2a6effa01b93d61d68098f7a661cecf` |
| #944 | Host maintenance: اجرای دوره‌ای Learning maintenance تحت FastAPI lifespan، اجرای کار blocking در thread pool، لغو/انتظار در shutdown، retry دوره‌ای Sandbox cleanup و جداسازی خطاهای Learning/Sandbox | ادغام شد؛ commit `64a1a273c820d784c5d7926a88e69abf6cbad7b2` |
| #943 | به‌روزرسانی گزارش وضعیت پروژه پس از PR #942 | ادغام شد؛ commit `5bb35c6e136ad4fe79679eccd57b12968b51c47f` |
| #942 | Task Runtime: CLI، وابستگی‌های اختیاری، clean-install، تست مرز معماری، CI مستقل Linux/Windows و اصلاح مسیر دیتابیس تست | ادغام شد؛ commit `2205dc3831aec29765a610126894e5db6cf42c13` |
| #941 | به‌روزرسانی وضعیت پروژه و گزارش پیشرفت | ادغام شد |
| #940 | Quality: CLI مستقل، HTTP/JSON adapterهای نسخه‌دار، کنترل redirect/URL/timeout/اندازه پاسخ، تست معماری و packaging | ادغام شد؛ commit `5d6fb80a34b8b6e8a73eff4c8dd82251e7fe89fa` |
| #939 | مستند وضعیت جامع ۱۷ ماژول، CI، DB، PRها و معیار پذیرش | ادغام شد؛ commit `5ba5a5f99f20d5eefc71aca1fa8d014e76916744` |

### شواهد تست PR #944

روی commit بررسی‌شده PR #944، موارد زیر موفق بودند: Full test suite Linux و Windows، Windows storage regressions، Independent Module Tests، Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E. تست‌های مستقل شامل همه ۱۷ ماژول بودند. jobهای runner-python-package و Managed Python bootstrap به‌صورت skipped ثبت شدند و اجرای موفق آن‌ها محسوب نمی‌شوند. پس از ادغام، CI مربوط به push روی main در حال اجرا بود؛ نتیجه نهایی post-merge هنوز ثبت نشده است.

تغییر مهم: Host اکنون Learning maintenance را در طول عمر FastAPI به‌صورت دوره‌ای اجرا می‌کند؛ عملیات blocking به thread pool سپرده می‌شود؛ task هنگام shutdown لغو و await می‌شود؛ Sandbox cleanup نیز در maintenance دوره‌ای تکرار می‌شود و خطای یک زیرسیستم مانع اجرای زیرسیستم دیگر نیست. این تغییر مشکل زمان‌بندی maintenance را رفع می‌کند، اما crash/restart recovery و پذیرش عملیاتی کامل را اثبات نمی‌کند.

### شواهد تست PR #943

- Full test suite Linux و Windows: موفق.
- Windows storage regressions: موفق.
- CodeQL و Dependency Audit: موفق.
- `commit-broker-package`: موفق.
- `runner-python-package` و `Managed Python bootstrap`: skipped.
- CI مربوط به push پس از ادغام در main در زمان این ثبت هنوز در حال اجرا بود.

### شواهد تست PR #942

تمام gateهای فعال روی HEAD نهایی `611325d5d3294851469c2da55621a97e77365171` موفق شدند:
- Full test suite Linux و Windows.
- Windows storage regressions.
- Independent Module Tests: تمام ۱۷ ماژول موفق.
- Full Project Acceptance Suite.
- Task Runtime clean-install و isolated tests روی Linux و Windows.
- Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E.
- `runner-python-package` و `Managed Python bootstrap` به‌صورت skipped ثبت شدند و موفقیت اجرای آن‌ها محسوب نمی‌شوند.

Runها: [Full/Windows/Storage](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49502400373)، [Independent modules/Full acceptance](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49502400304)، [Task Runtime Linux/Windows](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49502400430).

تغییرات Task Runtime مرز نصب مستقل و تست معماری را تقویت کردند؛ اما `standalone=false` باقی مانده و پذیرش عملیاتی/lifecycle هنوز انجام نشده است.

### شواهد تست PR #940

تمام موارد زیر روی HEAD نهایی PR #940 موفق بودند:
- Full test suite Linux.
- Full test suite Windows.
- Windows storage regressions.
- Independent Module Tests و Full Project Acceptance Suite؛ jobهای مستقل هر ۱۷ ماژول موفق.
- Quality Standalone Windows clean-install.
- CodeQL.
- Dependency Audit.
- Browser E2E.
- Module Isolation Audit.

Runهای اصلی:
- Full/Windows tests: [49494594606](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594606)
- Independent modules: [49494594454](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594454)
- Quality Windows: [49494594477](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594477)
- CodeQL: [49494594472](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594472)
- Dependency Audit: [49494594499](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594499)
- Browser E2E: [49494594516](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494594516)

Run شماره [49494586507](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49494586507) برای Autonomous Engineering با conclusion برابر failure ثبت شده، اما endpoint مربوط به jobs آرایه خالی برگردانده است. این failure در فهرست checkهای الزامی PR #940 نبود و تست‌های پروژه فوق موفق بودند؛ بااین‌حال علت این Run نامشخص است و باید مستقل بررسی شود. تا وقتی job/log قابل مشاهده یا علت قطعی به دست نیاید، نباید علت آن را به خطای کد یا صرفاً skip نسبت داد.

### شواهد تست PR #939

- Full test suite Linux و Windows: موفق.
- Windows storage regressions: موفق.
- CodeQL: موفق.
- pip-audit: موفق.
- Managed Python bootstrap و runner-python-package به‌صورت skipped ثبت شده‌اند؛ skipped معادل موفقیت اجرای آن بخش نیست.

Runها:
- Full/Windows tests: [49493991035](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49493991035)
- CodeQL: [49493991068](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49493991068)
- pip-audit: [49493990996](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49493990996)

## 3. وضعیت ۱۷ ماژول

وضعیت «پیاده‌سازی موجود» نشان‌دهنده وجود کد در main است. «تست مستقل موفق» به اجرای job مستقل اشاره دارد و به‌تنهایی استقلال عملیاتی، صحت همه رفتارها یا پذیرش نهایی را ثابت نمی‌کند.

**نتیجهٔ بازبینی manifestها روی main:** هر ۱۷ فایل `app/modules/*/module.toml` مقدار `standalone = false` دارند. بنابراین در وضعیت فعلی هیچ‌یک از ۱۷ ماژول، حتی ماژول‌هایی که CLI، HTTP API یا تست clean-install دارند، طبق manifest به‌عنوان ماژول مستقلِ پذیرفته‌شده علامت نخورده‌اند. این مقدار نباید بدون تکمیل نصب تمیز، اجرای مستقل، مرز معماری، مالکیت داده و پذیرش عملیاتی تغییر کند.

| ماژول | قابلیت‌های موجود در مخزن | وضعیت فعلی و کار باقیمانده |
|---|---|---|
| `ai_learning` | دریافت و مدیریت دوره/سرفصل/درس، مرورگر، ذخیره‌سازی و ارزیابی دانش | تست مستقل موفق؛ port انتخابی PR قدیمی #923 و پذیرش browser/data lifecycle باقی است |
| `autonomous_engineering` | صف و اجرای کار مهندسی، Git/Codex، checkpoint، recovery و کنترل اجرا | تست مستقل و Host composition موفق؛ Workflow خودکار بدون Job قابل مشاهده failure داده؛ پذیرش Runner زنده باقی است |
| `chat` | API گفتگو، تاریخچه، بازخورد و اتصال‌های یادگیری | تست مستقل موفق؛ پذیرش end-to-end و integration کامل باقی است |
| `cloud_quota` | گردآوری read-only سهمیه OCI/Kaggle با رضایت صریح | تست مستقل موفق؛ انتقال انتخابی PR #920 و آزمون provider failure modes باقی است |
| `cloud_resources` | کشف/ارزیابی منابع و برنامه انتخاب مبتنی بر شواهد | تست مستقل موفق؛ انتقال انتخابی PR #919 و بازبینی peer contracts باقی است |
| `experience` | حافظه تجربه، نسخه‌ها، retrieval ترکیبی، feedback و اعتبارسنجی منبع | تست مستقل Linux/Windows موفق؛ integration و پذیرش عملیاتی باقی است |
| `knowledge` | منابع و قطعات دانش، FTS5، ارزیابی ادعا و شواهد factual | تست مستقل موفق؛ انتقال مالکیت داده، migration و port انتخابی PR #921 باقی است |
| `learning` | curriculum، lesson، retained knowledge، review و ارزیابی یادگیری | تست مستقل موفق؛ migration/legacy transfer و port انتخابی PR #922 باقی است |
| `llm_runtime` | اتصال Ollama/providerهای سازگار، context/resource guard و telemetry | PR #938 در main ادغام شده؛ آزمون provider زنده و مصرف‌کننده‌های واقعی Host باقی است |
| `platform_adapters` | کشف قابلیت‌های سیستم، سخت‌افزار، PowerShell و diagnostics | PR #937 در main ادغام شده؛ اعتبارسنجی روی میزبان واقعی باقی است |
| `programming` | قرارداد اجرای وظیفه برنامه‌نویسی و اتصال LLM/Task Runtime | تست مستقل موفق؛ پذیرش end-to-end با ابزارها و runtime واقعی باقی است |
| `quality` | اعتبارسنجی dataset، diagnostics، benchmark، CLI و HTTP/JSON adapters | PR #940 در main ادغام شده؛ تست‌های CI موفق؛ `standalone=false` و پذیرش Host/عملیاتی باقی است |
| `research` | کشف منبع HTTPS، کنترل SSRF/DNS، برنامه‌ریزی و اجرای task | تست مستقل و Host composition موفق؛ بازبینی امنیت شبکه و پذیرش عملیاتی باقی است |
| `sandbox` | اجرای محدود، digest-pinned، consent، timeout و audit | تست مستقل موفق؛ port انتخابی PR #918 و پذیرش عملیاتی باقی است |
| `self_improvement` | proposal ledger، lifecycle و کنترل تغییرات | تست مستقل موفق؛ بازبینی integration و اجرای کنترل‌شده باقی است |
| `storage` | migration، backup/restore و integrity verification | تست مستقل و Windows storage regressions موفق؛ port انتخابی PR #914 و restore واقعی باقی است |
| `task_runtime` | صف پایدار، worker، lease، checkpoint، fencing، API، CLI و clean-install مستقل بدون وابستگی‌های اختیاری | PR #942 ادغام شد؛ تست مستقل و clean-install Linux/Windows موفق؛ handlerهای فعال از HTTP نسخه‌دار استفاده می‌کنند؛ lifecycle، recovery، maintenance و پذیرش عملیاتی باقی است |

## 4. معماری و استقلال ماژول‌ها

### انجام‌شده / دارای شواهد
- ۱۷ ماژول در مسیر `app/modules` وجود دارند.
- تست‌های مستقل و clean-install برای چندین ماژول و تست‌های مرز معماری AST در CI وجود دارند.
- قراردادهای HTTP نسخه‌دار برای ارتباط میان برخی ماژول‌ها پیاده‌سازی شده‌اند.
- Platform Adapters و LLM Runtime در main ادغام شده‌اند.
- Quality اکنون CLI و adapterهای HTTP/JSON مالک ماژول را دارد و تغییرات آن بدون انتقال فایل‌های Host یا sibling module به main رسیده است.
- Linux و Windows full test suite و تست مستقل ۱۷ ماژول روی HEAD مربوط به PR #940 موفق بوده‌اند.

### در حال انجام
- انتقال مرحله‌ای ماژول‌های باقی‌مانده از PRهای قدیمی به branchهای تازه مبتنی بر main.
- تکمیل HTTP boundary و حذف import/callback مستقیم Host و sibling module.
- تکمیل integration واقعی ماژول‌ها با Host از طریق قراردادهای نسخه‌دار.
- تعیین مالکیت داده و migration مستقل هر ماژول.
- تکمیل recovery و lifecycle مربوط به workerها و سرویس‌ها.

### باقی‌مانده
- همه ماژول‌ها باید clean-install، import و اجرای entrypoint مستقل خارج از checkout را اثبات کنند؛ Task Runtime اکنون برای این مرز تست اختصاصی دارد.
- تمام ارتباطات بین‌ماژولی باید قرارداد نسخه‌دار، timeout، retry، authentication و رفتار peer-unavailable مشخص داشته باشند.
- وابستگی‌های متقاطع و دسترسی مستقیم به private internals باید با AST و تست runtime رد شوند.
- `standalone=false` فقط پس از تکمیل پذیرش هر ماژول تغییر کند.

## 5. وضعیت Pull Requestها

### ادغام‌شده
- #946 ثبت شواهد CI و وضعیت پروژه؛ ادغام squash با SHA `9bb37721b2a6effa01b93d61d68098f7a661cecf`.
- #945 مستند وضعیت پروژه پس از PRهای #943 و #944؛ ادغام squash با SHA `7cf99c05a7f2815d2e6cf685c0238716ece2b4c0`. 
- #944 Host maintenance lifecycle.
- #943 گزارش وضعیت پروژه.
- #937 Platform Adapters.
- #938 LLM Runtime.
- #940 Quality main-based.
- #939 گزارش وضعیت و مستندات.

### باز و نیازمند انتقال انتخابی
- #914 Storage.
- #918 Sandbox.
- #919 Cloud Resources.
- #920 Cloud Quota.
- #921 Knowledge.
- #922 Learning.
- #923 AI Learning.
- #911 پاک‌سازی گروهی تاریخچهٔ اجراهای Workflow؛ تمام checkهای فعال روی HEAD دقیق `8efd6a61f829b09311d7112d655994f430ee28cc` موفق‌اند، اما هنوز باز و **غیرقابل‌ادغام** است: وضعیت job در حافظهٔ process و FastAPI BackgroundTasks نگهداری می‌شود و با restart/چند worker قابل بازیابی نیست. بررسی فنی این مانع در [گفت‌وگوی PR](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/911#issuecomment-7733356295) ثبت شد. قبل از ادغام باید job پایدار، checkpoint/idempotency و تست crash/restart اضافه شود.
- #925 اصلاح مشترک integration handler routing.

### بسته‌شده / جایگزین‌شده
- #915 Task Runtime — تغییرات بسته‌بندی، clean-install و مرز معماری به‌صورت انتخابی در PR #942 منتقل و ادغام شد؛ شاخه واگرا بدون merge بسته شد.
- #913 Quality قدیمی — قابلیت‌های موردنیاز آن به‌صورت main-based در PR #940 پیاده‌سازی و ادغام شد؛ شاخه واگرا بدون merge بسته شد.


PRهای قدیمی #913 تا #923 بر پایه شاخه قدیمی `refactor/independent-module-layout` هستند و با main فعلی اختلاف زیادی دارند. ادغام مستقیم آن‌ها مجاز نیست. تغییرات ارزشمند باید در branch جدید از main، ماژول‌به‌ماژول و با scope محدود منتقل و دوباره روی exact HEAD تست شوند. PR #925 نیز به علت تغییرات مشترک Host و تعداد زیاد فایل‌ها باید به اصلاح محدود و مستقل بازسازی شود. بخش اصلاح origin صریح در `discover_task_handlers()` هم‌اکنون در `main` وجود دارد؛ بنابراین آن بخش از PR دیگر نیازمند انتقال نیست. باقی تغییرات آن شامل مالکیت دیتابیس و composition گسترده Host است و باید جداگانه بررسی و منتقل شود.

## 6. پایگاه داده و migration

### انجام‌شده / دارای شواهد
- چندین ماژول دارای SQLite خصوصی و migration نسخه‌دار هستند.
- تست‌های migration، integrity، schema registry و بخشی از backup/restore در CI وجود دارند.
- Windows storage regressions در Runهای مرتبط موفق شده‌اند.

### در حال انجام / باقی‌مانده
- مالکیت مستقل schema برای هر ماژول باید بررسی و در عمل اثبات شود.
- migrationها باید از دیتابیس خالی، ترتیبی، idempotent و با checksum اجرا شوند.
- rollback، forward recovery، foreign-key/integrity، backup و restore مستقل باید روی محیط توسعه واقعی تست شوند.
- دسترسی مستقیم ماژول‌ها به جداول ماژول‌های دیگر باید حذف یا از طریق API رسمی انجام شود.
- رفتار crash/restart هنگام migration و بازیابی backup باید آزموده شود.

**محدودیت این نوبت:** کاربر مجوز تغییر دیتابیس توسعه خالی را داده است، اما هیچ اتصال به دیتابیس محلی/واقعی در این نوبت برقرار نشده و هیچ schema یا migration واقعی تغییر نکرده است. بنابراین موفقیت تست‌های SQLite در CI را نباید معادل پذیرش دیتابیس نصب‌شده دانست.

## 7. کارهای باقی‌مانده با اولویت

### P0 — موانع تکمیل معماری
- [ ] تشخیص علت دقیق Autonomous Engineering run failure بدون Job قابل مشاهده (Runهای #49516878344 و #49528725943) و اصلاح امکان مشاهده log/job.
- [x] زمان‌بندی maintenance دوره‌ای Host و retry cleanup مربوط به Sandbox در PR #944 اضافه شد.
- [ ] تکمیل crash/restart recovery، lease expiry، worker supervision و پذیرش عملیاتی Task Runtime؛ handlerهای فعال Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research از HTTP endpointهای نسخه‌دار استفاده می‌کنند و انتقال handlerهای callable برای این خانواده‌ها دیگر کار باقیمانده نیست.
- [x] زمان‌بندی `_maintain_learning_runtime()` در طول عمر FastAPI، اجرای blocking در thread pool و مدیریت shutdown در PR #944 انجام شد.
- [x] import استفاده‌نشده `experience_tasks` حذف شد و Sandbox cleanup به maintenance دوره‌ای با جداسازی خطاها اضافه شد.
- [ ] تست crash/restart و recovery کامل برای Host، Task Runtime و Sandbox همچنان باقی است.
- [ ] بازسازی PRهای قدیمی بر پایه main و انتقال انتخابی تغییرات، بدون merge مستقیم شاخه‌های diverged؛ PR #915 به‌عنوان superseded بسته شد.
- [ ] ممیزی consumerهای Host و sibling imports پس از هر انتقال.
- [ ] تکمیل integration مستقل برای ماژول‌هایی که هنوز فقط تست مستقل دارند.

### P1 — داده، امنیت و پایداری
- [ ] اجرای migration از دیتابیس توسعه خالی، idempotency، checksum، rollback و forward recovery.
- [ ] اجرای backup/restore واقعی و بررسی integrity پس از restore.
- [ ] crash/restart، lease expiry، stale worker، checkpoint recovery و قطع/وصل peer.
- [ ] بازبینی مستقل امنیتی؛ CodeQL جایگزین ممیزی دستی نیست.
- [ ] بازبینی SSRF، DNS pinning، redirect، TLS، secret redaction و محدودیت پاسخ.
- [ ] ارزیابی کیفیت معنایی فارسی و انگلیسی با مدل زنده و داوری انسانی؛ تست lexical benchmark کافی نیست.
- [ ] load/soak test و اندازه‌گیری CPU/RAM/VRAM و latency.

### P2 — پذیرش عملیاتی
- [ ] اجرای end-to-end روی Windows میزبان واقعی با Runner، Ollama و Codex.
- [ ] تست شروع/توقف/ادامه/لغو، ساخت PR، بازیابی پس از crash و مالکیت process.
- [ ] نصب تمیز، update، backup، restore و rollback.
- [ ] تکمیل runbook نصب، پیکربندی امن، به‌روزرسانی و بازیابی.
- [ ] بازبینی UI، دسترس‌پذیری، keyboard-only و screen-reader.

## 8. معیار تعریف «انجام‌شده»

هر ماژول فقط وقتی کامل محسوب می‌شود که همه موارد مرتبط زیر شواهد قابل تکرار داشته باشند:
1. نصب core در محیط تمیز خارج از checkout.
2. import و اجرای entrypoint مستقل بدون Host.
3. تست مستقل Linux و Windows.
4. architecture test بدون import ممنوع یا چرخه وابستگی.
5. API/HTTP contract نسخه‌دار با رفتار آزموده‌شده خطا، timeout و authentication.
6. مالکیت DB، migration، checksum، backup/restore و rollback تأییدشده.
7. Host composition و تمام consumerهای واقعی روی main آزموده‌شده.
8. CI روی exact HEAD و post-merge main موفق.
9. بازبینی امنیتی و پذیرش عملیاتی متناسب با قابلیت.
10. مستندات نصب، تنظیم، اجرا، محدودیت‌ها و recovery به‌روز.

## 9. منابع و issueهای پذیرش

- [Issue #290 — برنامهٔ اصلی بستن همهٔ دروازه‌های پذیرش و تکمیل UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)؛ مرجع سطح برنامه برای UI، API، کیفیت یادگیری، تاب‌آوری، امنیت و پذیرش نهایی.
- [Issue #52 — بازبینی امنیتی مستقل](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)؛ تا ثبت reviewer مستقل و نتایج بازبینی نباید بسته شود.
- [Issue #769 — بازسازی انتخابی PRهای قدیمی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/769)؛ فهرست تاریخی آن نیازمند تطبیق با وضعیت فعلی main و PRهای جدید است.
- [مخزن اصلی](https://github.com/cognitive-kernel/Personal-AI-assistant)
- [گزارش مستقل Quality PR #940](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/940)
- [گزارش مستندات PR #939](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/939)
- [مستندات جداسازی ماژول‌ها](../Module%20separation%20documentation/README.md)
- [معماری](ARCHITECTURE.md)
- [راهنمای توسعه](DEVELOPMENT.md)
- [راهنمای backup دیتابیس](DATABASE_BACKUP.md)
- [معیار پذیرش](ACCEPTANCE_SCORECARD.md)

---

**وضعیت پس از ادغام #946 (۱۵ دسامبر ۲۰۲۶):** PR #946 پس از موفقیت همه checkهای فعال روی HEAD دقیق `72202c10ea6a86bb1e33bc0e5823d53b10b0675c` با روش squash در `main` ادغام شد. Merge commit و SHA شاخهٔ `main` بلافاصله پس از ادغام #946: `9bb37721b2a6effa01b93d61d68098f7a661cecf`. روی HEAD این PR، `commit-broker-package`، CodeQL، Analyze Python and JavaScript، Windows storage regressions، Full test suite Linux، Full test suite Windows و `pip-audit` موفق بودند؛ `runner-python-package` و Managed Python bootstrap به‌صورت skipped ثبت شدند.

**Post-merge CI روی SHA `9bb37721b2a6effa01b93d61d68098f7a661cecf` کامل و موفق شد:** Full test suite Linux و Windows، Windows storage regressions و runner-python-package در Run [49521206528](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49521206528)؛ Dependency Audit در Run [49521206535](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49521206535)؛ CodeQL در Run [49521206358](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49521206358). jobهای Managed Python bootstrap و commit-broker-package به‌صورت skipped ثبت شدند و اجرای موفق آن‌ها محسوب نمی‌شوند.

Autonomous Engineering روی pushهای اخیر نیز تکراراً با failure ثبت شده است؛ از جمله [Run #49516878344](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49516878344) و [Run #49528725943](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49528725943) روی main. برای Run جدید #49528725943، Workflow با وضعیت `active` ثبت شده اما API مربوط به jobs آرایهٔ خالی و endpoint دانلود log پاسخ 404 داده است. بنابراین هنوز هیچ job/step/log برای تشخیص علت در دسترس نیست؛ علت دقیق نامشخص است و نباید آن را به خطای کد، خطای Runner یا skip نسبت داد. فایل workflow در main triggerهای push/schedule و jobهای schedule-gate را دارد؛ بررسی پیکربندی و event processing GitHub Actions همچنان لازم است.

هیچ اتصال یا تغییری در دیتابیس توسعه کاربر انجام نشده است؛ مجوز و خالی بودن دیتابیس به‌تنهایی دسترسی اتصال ایجاد نمی‌کند.

**قاعده نگهداری:** با هر merge، شکست CI، تغییر وضعیت PR یا تکمیل gate، این سند همراه تاریخ، SHA، لینک اجرا و شواهد دقیق به‌روزرسانی شود. skipped، success، failure و پذیرش انسانی/میزبان نباید با یکدیگر یکی فرض شوند.

---

## بازبینی تکمیلی — 2026-12-15، پس از PR #947

**مبنای این بازبینی:** شاخه main روی commit cd4adcaf897058cef5ffc3f236b2d427d46c306e. این بخش وضعیت زنده مخزن را از وضعیت ثبت‌شده در بخش‌های قبلی جدا می‌کند.

### وضعیت مخزن و CI

- PR #947 با موضوع ثبت وضعیت ادغام PR #946 و CI مربوطه، در main ادغام شده است؛ commit فعلی main برابر cd4adcaf897058cef5ffc3f236b2d427d46c306e است.
- در زمان این بازبینی ۹ PR باز وجود داشت: #925، #923، #922، #921، #920، #919، #918، #914 و #911.
- PRهای #914 و #918 تا #923 و #925 هنوز به شاخه refactor/independent-module-layout متکی‌اند، نه main؛ بنابراین پیش از ادغام باید اختلاف آن شاخه با main بازبینی و تغییرات موردنیاز به شاخه‌های تازه مبتنی بر main منتقل شوند. صرفاً تغییر base کافی نیست.
- PR #911 روی main پایه‌گذاری شده، اما به دلیل نگهداری state عملیات حذف در حافظه process و اجرای آن با FastAPI BackgroundTasks، برای عملیات مخرب durable نیست. این PR تا انتقال job به Task Runtime پایدار، ثبت snapshot و checkpoint هر حذف، idempotency، recovery پس از restart و تست crash/restart نباید ادغام شود.
- روی SHA فعلی main، CodeQL و Dependency Audit موفق شده‌اند؛ Windows storage regressions موفق شده؛ job تست کامل Windows هنگام ثبت این گزارش هنوز در حال اجرا بوده است. jobهای runner-python-package موفق و دو job bootstrap/commit-broker به‌صورت skipped ثبت شده‌اند. وضعیت نهایی تست کامل Windows و تست کامل Linux باید پس از پایان run دوباره بررسی شود.
- Workflow مربوط به Autonomous Engineering برای همین SHA با conclusion برابر failure ثبت شده است، اما API مربوط به jobs آرایه خالی برگردانده و endpoint دریافت logs نیز 404 داده است. علت failure از شواهد قابل دسترس اثبات نشده است؛ آن را نه به خطای کد و نه به skip نسبت ندهید.
- در تنظیمات قابل مشاهده مخزن، main به‌عنوان protected گزارش نشده است. فعال‌سازی required checks و جلوگیری از push مستقیم به main باید در تنظیمات مدیریتی GitHub انجام شود.

### وضعیت انجام‌شده، در حال انجام و باقی‌مانده

| وضعیت | موارد |
|---|---|
| انجام‌شده در مخزن | وجود ۱۷ ماژول دامنه‌ای؛ قراردادهای API نسخه‌دار برای ارتباط میان بخشی از ماژول‌ها؛ Task Runtime با صف پایدار، worker، lease، checkpoint، fencing، API و CLI؛ تست‌های مستقل Linux/Windows؛ pipelineهای تست، CodeQL و dependency audit؛ پوسته داشبورد و تست‌های مرورگر ثبت‌شده در سوابق قبلی؛ ادغام PR #947 |
| در حال انجام | انتقال انتخابی ماژول‌ها به بسته‌های قابل نصب مستقل؛ اصلاح integration handlerها در PR #925؛ تکمیل پذیرش Host و lifecycle؛ تکمیل و پایدارسازی چرخه Autonomous Engineering؛ پایان CI روی exact main SHA |
| باقی‌مانده و مسدودکننده | durable کردن عملیات bulk cleanup در PR #911؛ بازپایه‌گذاری و بررسی ۷ PR ماژول (#914 و #918 تا #923) و یک PR یکپارچه‌سازی (#925) روی main؛ تعیین تکلیف failure گردش‌کار Autonomous Engineering؛ تکمیل full CI روی SHA نهایی؛ فعال‌سازی branch protection و required checks؛ ممیزی کامل قراردادهای API و مالکیت داده/migration؛ ارزیابی زنده مدل با digest ثابت و داوری انسانی؛ بررسی امنیتی مستقل Issue #52 و triage هشدارهای CodeQL؛ تست عملیاتی روی میزبان Windows شامل soak، crash/restart، backup، staging restore و rollback؛ بازبینی دستی دسترس‌پذیری و screen reader؛ اثبات parity گردش‌کارهای UI |

### وضعیت استقلال معماری

- تعداد ماژول‌های موجود: ۱۷.
- تعداد ماژول‌هایی که در این بازبینی به‌عنوان مستقلِ پذیرفته‌شده قابل اعلام‌اند: صفر؛ manifest هر ۱۷ ماژول باید تا تکمیل معیارهای استقلال، standalone = false باقی بماند.
- وجود تست مستقل یا CLI به‌تنهایی استقلال را اثبات نمی‌کند. معیار پذیرش باید شامل clean-install، اجرای مستقل، مرز import/dependency، API contract، مالکیت داده و migration، lifecycle و شواهد عملیاتی باشد.
- ماژول‌های مستقل موردنیاز اما هنوز غایب در ساختار top-level فعلی: ریاضیات، زبان/NLP مستقل، بینایی و صوت، و علوم/دانش تخصصی. این‌ها باید به‌عنوان توسعه‌های آتی ثبت شوند، نه قابلیت موجود.

### محدودیت شواهد و اقدامات دیتابیس

- این بازبینی فقط به محتوای مخزن و GitHub Actions دسترسی داشت؛ به میزبان اجرای محلی، سرویس Ollama/Codex، Runner ویندوز یا دیتابیس نصب‌شده دسترسی عملیاتی نداشت.
- بنابراین در این نوبت هیچ دیتابیس واقعی تغییر نکرده و migration روی دیتابیس کاربر اجرا نشده است. خالی بودن دیتابیس توسعه، مجوز مناسبی برای تست migration روی یک دیتابیس disposable است؛ اما پیش از اجرای آن باید مسیر اتصال و هویت دیتابیس دقیقاً تأیید شود.
- هیچ‌یک از gateهای هدف‌میزبان، live-model evaluation، داوری انسانی یا بررسی امنیتی مستقل صرفاً با CI مخزن قابل پاس‌شدن نیست.

**نتیجه:** پروژه همچنان در وضعیت توسعه و پذیرش مهندسی است. موارد انجام‌شده در بالا دارای شواهد مخزن/CI هستند؛ موارد باقی‌مانده باید به تغییرات کد و تست‌های قابل تکرار تبدیل شوند. تا رفع blockerهای durability، CI، امنیت و عملیات، اعلام تکمیل ۱۰۰٪ یا ادغام PRهای مشروط مجاز نیست.


---

## بازبینی زنده مخزن — 2026-12-15، پس از ادغام PR #948

این بخش وضعیت قبلی همین سند را با وضعیت واقعی مخزن در زمان بازبینی جایگزین می‌کند. مبنای این بازبینی، شاخه `main` با SHA زیر است:

- **Main:** `16ba8f3ceca806ee3709ac45d77eedf93508b17d`
- **PR #948:** ادغام‌شده؛ مستندات بازبینی قبلی را به main اضافه کرد.
- **تغییرات اجرایی در این بازبینی:** هیچ کد runtime یا دیتابیس تغییر نکرده است. این بازبینی فقط با GitHub API انجام شده و به محیط محلی/میزبان ویندوز یا دیتابیس کاربر دسترسی نداشته است.

### وضعیت CI روی SHA دقیق main

| گردش‌کار / job | وضعیت مشاهده‌شده |
|---|---|
| CodeQL Security Analysis | موفق |
| Dependency Audit / pip-audit | موفق |
| Linux test suite | موفق |
| Windows storage regressions | موفق |
| Runner Python package | موفق |
| Full test suite (Windows) | هنگام بازبینی در حال اجرا |
| Autonomous Engineering workflow | شکست؛ Run شماره `49543784568`، بدون Job قابل مشاهده در API |

Run مربوط به Autonomous Engineering با conclusion برابر `failure` ثبت شده، اما endpoint مربوط به Jobs آرایه خالی برگردانده است. بنابراین علت شکست از شواهد قابل دسترس قابل تعیین نیست؛ نسبت دادن آن به runner، YAML یا کد بدون log معتبر مجاز نیست. پس از دسترسی به گزارش تشخیصی GitHub Actions باید این مورد ریشه‌یابی و رفع شود.

### وضعیت PRهای باز در زمان بازبینی

| PR | موضوع | وضعیت / تصمیم |
|---|---|---|
| #925 | یکپارچه‌سازی مسیر API ماژول‌ها | base شاخه قدیمی `refactor/independent-module-layout`؛ نیازمند انتقال/بازپایه‌گذاری روی main و اجرای تست دقیق |
| #923 | استقلال AI Learning | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #922 | استقلال Learning | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #921 | استقلال Knowledge | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #920 | استقلال Cloud Quota | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #919 | استقلال Cloud Resources | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #918 | استقلال Sandbox | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #914 | استقلال Storage | Draft؛ base قدیمی؛ نیازمند بازپایه‌گذاری و پذیرش مستقل |
| #911 | حذف گروهی سوابق اجرای Autonomous Engineering | روی main پایه‌گذاری شده، اما state عملیات در حافظه process نگهداری می‌شود؛ در restart/crash یا چند worker قابل اتکا نیست. تا انتقال به Task Runtime پایدار، checkpoint، recovery و تست restart/crash ادغام نشود. |

هیچ‌یک از PRهای بالا صرفاً بر اساس موفقیت CI قدیمی یا عنوان PR قابل ادغام نیستند. نتایج CI باید روی SHA دقیق head پس از بازپایه‌گذاری و با base فعلی معتبر باشند.

### فهرست واقعی ماژول‌های موجود

در `app/modules` تعداد ۱۷ ماژول و برای هرکدام `module.toml` وجود دارد:

`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

**نتیجه بررسی manifestها: هر ۱۷ ماژول مقدار `standalone = false` دارند.** بنابراین تعداد ماژول‌های پذیرفته‌شده به‌عنوان مستقل و قابل نصب/اجرا به‌صورت مستقل در manifest فعلی صفر است. وجود package، CLI، API یا تست مجزا به‌تنهایی استقلال عملیاتی را اثبات نمی‌کند.

نمونه محدودیت‌های مستندشده:
- **Task Runtime:** صف SQLite خصوصی، lease/fencing، checkpoint، worker و API نسخه‌دار دارد؛ اما manifest صراحتاً پذیرش standalone را به تکمیل مالکیت lifecycle میزبان، بازیابی cross-process و پذیرش عملیاتی مشروط کرده است.
- **Storage:** migration، backup/restore و API factory دارد؛ اما `standalone=false` است و پذیرش کامل استقلال انجام نشده است.
- **AI Learning:** lifecycle آموزشی، API/UI و دیتابیس خصوصی دارد؛ اما `standalone=false` است و هنوز به‌عنوان ماژول مستقل پذیرفته نشده است.

### قابلیت‌ها و وضعیت تکمیل

| حوزه | وضعیت |
|---|---|
| هسته Python و ساختار packageهای ماژولی | پیاده‌سازی شده؛ مرزهای استقلال نهایی نشده |
| Chat، Research، Learning، Knowledge، Experience | پیاده‌سازی پایه موجود؛ parity، ارزیابی و پذیرش end-to-end باز |
| LLM Runtime و اتصال Ollama/Codex | adapterها و guardrailها موجود؛ ارزیابی مدل زنده و میزبان واقعی باز |
| Programming، Quality، Sandbox | package/API/CLI و تست‌های بخشی موجود؛ پذیرش استقلال و عملیاتی باز |
| Storage و backup/restore | primitives و تست‌های ایزوله موجود؛ staging restore/rollback روی میزبان واقعی باز |
| Task Runtime | primitives پایدار و قراردادهای نسخه‌دار موجود؛ crash/restart و cross-process acceptance باز |
| Autonomous Engineering | workflow و UI موجود؛ اجرای workflow فعلی روی main با failure بدون Job قابل مشاهده، و پذیرش runner میزبان باز |
| UI داشبورد | shell، RTL و E2E موجود؛ بازبینی دستی accessibility، contrast، screen reader و parity کامل باز |
| امنیت | CodeQL و dependency audit خودکار فعال؛ بررسی مستقل Issue #52 و triage کامل هشدارها باز |
| ارزیابی پاسخ و یادگیری | guardrailها و ابزارهای ارزیابی موجود؛ benchmark زنده با مدل digest ثابت و adjudication انسانی باز |
| ماژول اختصاصی ریاضیات | در فهرست ۱۷ ماژول موجود نیست |
| ماژول اختصاصی زبان/NLP | در فهرست ۱۷ ماژول موجود نیست؛ قابلیت‌های زبانی پراکنده جایگزین ماژول مستقل نیست |
| ماژول اختصاصی بینایی و صوت | در فهرست ۱۷ ماژول موجود نیست |
| ماژول علوم تخصصی | در فهرست ۱۷ ماژول موجود نیست |

### کارهای باقی‌مانده به ترتیب اولویت

1. **رفع و تشخیص Autonomous Engineering CI:** دریافت گزارش واقعی failure، تعیین علت، اصلاح و اجرای مجدد روی SHA دقیق.
2. **تکمیل Task Runtime durability:** انتقال کارهای پس‌زمینه مخرب و طولانی از حافظه process/FastAPI BackgroundTasks به صف durable؛ ذخیره snapshot ورودی‌ها، checkpoint بعد از هر عملیات، idempotency، lease/fencing و بازیابی پس از restart/crash؛ تست چند worker.
3. **بازبینی PRهای ماژولی:** بازپایه‌گذاری یا انتقال تغییرات #914 و #918–#923 و #925 روی main، بررسی diff و dependencyها، سپس تست exact-head؛ ادغام فقط پس از سبزشدن همه gateهای لازم.
4. **تکمیل پذیرش استقلال ۱۷ ماژول:** clean install در محیط جدا، تست API/CLI، مالکیت داده و migration، نبود import معکوس/وابستگی پنهان، lifecycle مستقل، قرارداد نسخه‌دار و تست integration. مقدار standalone فقط پس از اثبات همه موارد تغییر کند.
5. **ممیزی قراردادهای API و مرزهای معماری:** inventory endpoint به endpoint، validation، authorization، redaction، timeout، retry، idempotency، error contract و data ownership.
6. **تکمیل UI و دسترس‌پذیری:** browser E2E تمام جریان‌های اصلی و خطاها، RTL/LTR، responsive، keyboard، focus، contrast و screen reader.
7. **ارزیابی مدل زنده:** اجرای benchmark نسخه‌دار فارسی/انگلیسی با model digest و تنظیمات ثابت، ثبت provenance/retrieval و داوری انسانی.
8. **امنیت مستقل:** انجام بررسی مستقل Issue #52 و رفع/آزمون مجدد یافته‌ها؛ CodeQL به‌تنهایی جایگزین این بررسی نیست.
9. **پذیرش عملیاتی Windows:** startup، runner، Ollama/Codex، pause/resume/cancel، soak/load، crash/restart، حفظ checkpoint، backup، staging restore و rollback.
10. **توسعه حوزه‌های غایب در صورت باقی‌بودن در دامنه محصول:** طراحی ماژول‌های مستقل ریاضیات، زبان/NLP، بینایی/صوت و علوم تخصصی؛ هرکدام با قرارداد و وابستگی‌های مستقل، نه ادغام در ماژول‌های موجود.
11. **حاکمیت انتشار:** فعال‌سازی branch protection و required checks از طریق دسترسی مدیریتی، post-merge CI روی main نهایی و تکمیل Issue #290 با شواهد.

### دیتابیس و ایمنی تغییرات

مالک پروژه اعلام کرده دیتابیس محیط توسعه خالی است؛ این موضوع برای طراحی migration و تست روی دیتابیس disposable مفید است، اما در این بازبینی هیچ اتصال یا مجوز اجرایی به دیتابیس دریافت نشده است. بنابراین هیچ schema، migration یا داده‌ای تغییر نکرده است. پیش از اجرای migration باید مسیر/نوع دیتابیس، تنظیمات اتصال محیط تست و روش rollback در همان محیط تأیید شود. دیتابیس production یا داده‌های خارج از محیط تست نباید هدف قرار گیرند.

### تصمیم پذیرش کلی

پروژه **در حال توسعه و تست** است و تکمیل نهایی اعلام نمی‌شود. دلیل‌های قطعی: صفر ماژول با `standalone=true`، PRهای ماژولی باز و مبتنی بر شاخه قدیمی، عملیات حذف گروهی غیر durable در PR #911، شکست Autonomous Engineering workflow، و بازبودن پذیرش‌های target-host، live-model، accessibility و independent security. Issue #290 همچنان مرجع معیار پذیرش نهایی است.


---

## بازبینی زنده و اصلاح سیاست CI — 2026-12-15

### مبنای بازبینی

- شاخهٔ اصلی: `main`
- SHA اصلی در زمان بازبینی: `5f4fa8c1aa81edd831c2ebd1a0de72f867f40eb1`
- آخرین ادغام ثبت‌شده: PR #949؛ تغییرات runtime و دیتابیس پس از آن در main این snapshot ثبت نشده‌اند.
- تعداد PRهای باز: ۱۰ مورد (#950، #925، #923، #922، #921، #920، #919، #918، #914 و #911).
- وضعیت محافظت main در آخرین دادهٔ موجود: غیرفعال؛ تنظیم Required Checks نیازمند دسترسی مدیریتی مخزن است.

### CI روی main

| Workflow | نتیجه روی SHA اصلی |
|---|---|
| Tests (Linux) | موفق |
| Full test suite (Windows) | موفق |
| Windows storage regressions | موفق |
| CodeQL Security Analysis | موفق |
| Dependency Audit | موفق |
| Autonomous Engineering | شکست تکرارشونده؛ Jobs API خروجی خالی داده و علت از log قابل دسترس مشخص نشده است |

شکست Autonomous Engineering را نباید به شکست تست‌های کد تعبیر کرد؛ علت هنوز نامشخص است و باید از گزارش تشخیصی خود GitHub Actions استخراج شود.

### تغییرات CI در این شاخه

برای جلوگیری از اجرای Full Suite در هر PR کوچک، دو workflow موجود اصلاح شده‌اند:

- `tests.yml` اکنون ابتدا scope را تعیین می‌کند. تغییر فقط در یک بستهٔ ماژولی، تست کامل Linux را اجرا نمی‌کند؛ تغییرات چندماژولی/مشترک/ناشناخته به Full Suite برمی‌گردند. تغییر در ماژول‌های Windows-sensitive، Windows regressions را حفظ می‌کند. مستندات Markdown به‌تنهایی Full Suite را اجرا نمی‌کنند، اما بررسی‌های سریع مخزن و لینک‌ها باقی می‌مانند.
- `independent-module-tests.yml` تست هر ماژول را در runner مستقل ادامه می‌دهد؛ Full project suite دیگر برای هر PR ماژولی اجرا نمی‌شود و به پذیرش نهایی (همهٔ manifestها مستقل) یا شاخهٔ مخصوص پذیرش محدود شده است.
- CodeQL، Dependency Audit و Browser E2E حذف یا غیرفعال نشده‌اند.
- سند سیاست و ماتریس انتخاب تست: [CI_TEST_SELECTION.fa.md](CI_TEST_SELECTION.fa.md).
- این تغییر هنوز روی exact head اجرا نشده است؛ نتیجهٔ آن فقط پس از تکمیل CI معتبر است.

### وضعیت جاری اجزای پروژه

| حوزه | انجام‌شده / موجود در main | در حال انجام | باقی‌مانده برای پذیرش |
|---|---|---|---|
| ساختار ماژول‌ها | ۱۷ بسته و ۱۷ manifest در `app/modules`؛ تست‌های ایزوله و قرارداد جداسازی موجود | PRهای استقلال Storage، Sandbox، Cloud Resources، Cloud Quota، Knowledge، Learning و AI Learning | هر ۱۷ بسته هنوز `standalone=false`؛ clean install، نبود وابستگی پنهان، lifecycle و مالکیت داده باید اثبات شوند |
| Chat و ارتباط | ماژول Chat و مسیرهای Host موجود | اصلاح مرزهای API و سازگاری | پذیرش end-to-end، زبان‌پذیری و UI کامل |
| LLM Runtime | adapterهای Ollama/Codex، محدودیت‌های loopback و تست‌های regression | سخت‌سازی و بررسی workflow تشخیصی | ارزیابی زنده با مدل ثابت، تست میزبان واقعی و independent security review |
| Research | بستهٔ Research، کشف منبع و مسیرهای HTTP/CLI | تکمیل مرزهای Host و استقلال بسته | ارزیابی کیفیت منابع، provenance و تست‌های end-to-end |
| Learning و AI Learning | pipelineها، curriculum، review و persistence با تست‌های متعدد | PRهای #922 و #923 | اثبات بازیابی/پایداری در اجرای بعدی، human review و پذیرش مستقل |
| Knowledge و Experience | ذخیره‌سازی، retrieval، evidence/review و کنترل promotion | PR #921 و بهبودهای evidence | آزمون کامل provenance، تعارض منابع، کالیبراسیون عدم‌قطعیت و ارزیابی انسانی |
| Programming و Quality | packageها، ابزارها و تست‌های کیفیت موجود | اصلاح قراردادهای یکپارچه و تست‌ها | پذیرش مستقل و benchmark انسانی/مدلی |
| Sandbox | اجرای محدودشده و تست‌های unit/integration موجود | PR #918 | clean install مستقل، Docker/network isolation و crash/cleanup acceptance |
| Storage | backup، restore، schema/migration و health primitives | PR #914 | پذیرش staging restore/rollback و استقلال کامل |
| Task Runtime | queue، lease/fencing، checkpoint، worker و API نسخه‌دار | تکمیل انتقال lifecycle و اتصال خانواده‌های task | recovery چندفرایندی، startup/shutdown مستقل، عملیات durable و پذیرش target-host |
| Autonomous Engineering | orchestration، UI، GitHub integration، checkpoint و workflowها موجود | PR #911 برای حذف گروهی سوابق | durable job state، snapshot، idempotency، checkpoint هر حذف، crash/restart و multi-worker؛ علت failure workflow جاری نیز باید تشخیص داده شود |
| UI | داشبورد RTL، navigation، focus و Browser E2E موجود | تکمیل parity جریان‌های اصلی | مرور دستی screen reader، contrast، keyboard و پذیرش روی میزبان واقعی |
| امنیت | CodeQL، dependency audit، loopback/network guardها و regressionها موجود | triage یافته‌ها و اصلاحات بعدی | بررسی مستقل Issue #52 و ثبت reviewer، commit، یافته‌ها و retest |
| پایگاه داده | migration runner، schema history/checksum، backup و تست‌های restore موجود | انتقال مالکیت schema و migration به بسته‌های مستقل | تست fresh DB/upgrade/rollback برای هر ماژول و پذیرش واقعی روی محیط تست؛ در این بازبینی DB متصل/ویرایش نشده است |
| حوزه‌های علمی | زیرساخت عمومی یادگیری/Research/Programming موجود | — | ماژول‌های مستقل Math، NLP/Language، Vision/Audio و علوم تخصصی هنوز در فهرست ماژول‌ها نیستند |
| انتشار و عملیات | workflowهای CI و مستندات عملیات موجود | اصلاح scope تست‌ها در این PR | branch protection، required checks، target-host soak/crash/recovery و release/rollback rehearsal |

### PRهای باز و تصمیم

| PR | وضعیت فعلی | تصمیم |
|---|---|---|
| #950 | مستندات audit قدیمی؛ فقط مستندات | با ثبت snapshot جدید در این شاخه، نیاز به همگام‌سازی/بستن به‌عنوان superseded دارد؛ تا بررسی exact-head ادغام نشود |
| #911 | تغییر حذف گروهی؛ state در حافظه و FastAPI BackgroundTasks | عدم ادغام تا انتقال به Task Runtime durable و تست crash/restart/multi-worker |
| #914 | استقلال Storage؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #918 | استقلال Sandbox؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #919 | استقلال Cloud Resources؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #920 | استقلال Cloud Quota؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #921 | استقلال Knowledge؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #922 | استقلال Learning؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #923 | استقلال AI Learning؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست مستقل |
| #925 | یکپارچه‌سازی API ماژول‌ها؛ base قدیمی و واگرا | انتقال گزینشی روی main و تست قراردادهای Host/API |

تمام PRهای ماژولی #914 و #918–#923 و #925 بر مبنای `refactor/independent-module-layout` قدیمی‌اند؛ بر اساس مقایسه با main در این snapshot، branchها diverged هستند و ادغام مستقیم آن‌ها مجاز نیست. PR #911 نیز به علت مسئلهٔ durability آمادهٔ ادغام نیست.

### اولویت‌های اجرایی باقی‌مانده

1. تکمیل و اعتبارسنجی CI مبتنی بر دامنهٔ تغییرات در همین PR؛ رفع هر شکست روی exact head.
2. انتقال PRهای ماژولی به branchهای تازه از main، یکی‌یکی، با اجرای تست مستقل و contract test مربوط.
3. پیاده‌سازی durability برای عملیات cleanup در PR #911 با Task Runtime و fault-injection.
4. تکمیل استقلال واقعی ماژول‌ها و فقط پس از پذیرش تغییر manifest به `standalone=true`.
5. تشخیص failure تکراری Autonomous Engineering workflow از logهای GitHub Actions.
6. تکمیل تست‌های migration/restore/rollback و multi-process برای دیتابیس‌های disposable هر ماژول.
7. انجام independent security review برای Issue #52.
8. تکمیل browser E2E، manual accessibility و parity UI.
9. اجرای benchmark زندهٔ فارسی/انگلیسی با model digest ثابت و adjudication انسانی.
10. اجرای target-host Windows startup/soak/crash-recovery/restore/rollback.
11. طراحی و پیاده‌سازی ماژول‌های Math، Language/NLP، Vision/Audio و علوم تخصصی در صورت تأیید دامنهٔ محصول.
12. فعال‌سازی branch protection و Required Checks و تکمیل تمام gateهای Issue #290.

### محدودیت شواهد

این بازبینی مخزن و CI از طریق GitHub انجام شده است. اتصال به دیتابیس توسعه، میزبان Windows، Ollama/Codex زنده یا محیط Docker کاربر انجام نشده؛ بنابراین هیچ migration یا تغییر داده‌ای اجرا نشده و پذیرش عملیاتی ادعا نمی‌شود. خالی بودن دیتابیس توسعه فقط امکان تست روی دیتابیس disposable را فراهم می‌کند، نه مجوز اجرای بدون بررسی روی هر connection.

# وضعیت جامع پروژه Personal AI Assistant — 2026-12-16

> این سند وضعیت مخزن را از روی کد، manifestها، Pull Requestها و شواهد GitHub Actions ثبت می‌کند. وجود کد یا موفقیت تست مستقل به‌تنهایی به معنی استقلال عملیاتی، تکمیل محصول یا آمادگی بهره‌برداری نیست.

## 1. مبنای گزارش و خلاصه

- شاخه مرجع: `main`
- SHA مبنای آخرین بازبینی این سند: `a7fde525913ff3cb8c7662774ecc59ee19763b35`.
- PR #951 اصلاح Change-Based Testing را با موفقیت ادغام کرد.
- PR #950 که گزارش قدیمی‌تر داشت، پس از جایگزینی با این وضعیت‌نامه بسته شد.
- PR #952 با موفقیت در `main` ادغام شد؛ SHA ادغام: `d0e6c263489434dd17bffa09152e705e7223e562`.
- در snapshot فعلی، ۱۷ ماژول دامنه‌ای در مخزن وجود دارد. همهٔ manifestها باید تا تکمیل پذیرش مستقل مقدار `standalone = false` داشته باشند.
- هیچ‌یک از این شواهد، اجرای نرم‌افزار روی رایانهٔ واقعی کاربر یا اتصال به پایگاه‌دادهٔ نصب‌شدهٔ او را اثبات نمی‌کند.

### وضعیت CI در main پس از PR #951

روی HEAD دقیق PR #952 یعنی `b59ddcc31b30917b76d0ff01450beade62fc7837`، workflowهای Task Runtime Standalone (Linux و Windows)، Full Test Suite ویندوز، Windows Storage regressions، تست‌های مستقل ۱۷ ماژول، Host composition، Module Isolation Audit، Browser E2E، CodeQL و Dependency Audit همگی موفق شدند. job مربوط به Full project acceptance suite به‌صورت skipped باقی ماند؛ بنابراین این CI معادل پذیرش عملیاتی کامل نیست.

پس از آخرین commit مستندات، روی SHA دقیق `5f5dbdb2e357e2b0ddb33ee6495ec63b39f91c42`:
- CodeQL: موفق (run `49730294242`).
- Dependency Audit: موفق (run `49730294283`).
- Workflow تست‌ها (`49730294346`): در زمان آخرین بازبینی هنوز در حال اجرا بود؛ Full Linux test suite، Full Windows test suite و Windows Storage regressions هنوز نتیجه نهایی نداشتند.
- Autonomous Engineering workflow (`49730292749`): با `failure` تمام شد، اما GitHub برای آن هیچ Jobی برنگرداند. این مورد هنوز علت‌یابی نشده و نباید به‌عنوان شکست تست کد گزارش شود.

## 2. سیاست نهایی انتخاب تست

PR #951 این سیاست را در CI پیاده‌سازی کرد:

| نوع تغییر | اعتبارسنجی لازم |
|---|---|
| فقط یک ماژول | تست ایزوله همان ماژول و بررسی‌های سریع مشترک |
| ماژول Windows-sensitive | تست ماژول + Windows Storage/Runtime regressions مرتبط |
| چند ماژول یا قرارداد مشترک | تست ماژول‌های متأثر، Host composition و قراردادهای بین‌ماژولی؛ در مسیرهای محافظه‌کارانه Full Suite |
| دیتابیس یا Migration | migration/schema/integration tests مرتبط؛ بررسی سازگاری و حفظ داده |
| امنیت | تست‌های امنیتی و CodeQL/Dependency Audit مرتبط |
| Workflow/CI، Host یا مسیر ناشناخته | Full Suite محافظه‌کارانه |
| پیش از پذیرش نهایی/انتشار | Full Suite لینوکس و ویندوز و gateهای امنیتی/عملیاتی |

تست‌های مستقل ماژول‌ها می‌توانند موازی اجرا شوند. این انتخاب‌گر تست، پوشش تست را حذف نمی‌کند؛ فقط اجرای تکراری Full Suite را از PRهای محدود حذف می‌کند. مسیرهای ناشناخته و تغییرات مشترک به اعتبارسنجی کامل‌تر می‌روند.

مستند سیاست: [CI_TEST_SELECTION.fa.md](CI_TEST_SELECTION.fa.md)

## 3. موجودی ماژول‌ها

«تست مستقل موفق» یعنی job مستقل ماژول در CI موفق بوده است؛ این وضعیت، clean-install خارج از checkout، اجرای مستقل در محیط واقعی یا پذیرش عملیاتی را اثبات نمی‌کند.

| ماژول | قابلیت‌های موجود در مخزن | وضعیت پذیرش و کار باقی‌مانده |
|---|---|---|
| `ai_learning` | دریافت و مدیریت دوره/درس، مرورگر، ذخیره‌سازی و ارزیابی دانش | تست مستقل موجود؛ استقلال نصب/اجرا، چرخه داده و پذیرش مرورگر باقی است |
| `autonomous_engineering` | عامل مهندسی، Git/Codex، صف، checkpoint، کنترل و داشبورد | تست مستقل و Host composition موفق؛ durable cleanup در main؛ پذیرش عملیاتی و بررسی Workflowهای بدون Job قابل مشاهده نیازمند تشخیص است |
| `chat` | API گفتگو، تاریخچه، بازخورد و اتصال‌های یادگیری | تست مستقل موجود؛ پذیرش end-to-end و قراردادهای مصرف‌کننده باقی است |
| `cloud_quota` | گردآوری read-only سهمیه سرویس‌های ابری | تست مستقل موجود؛ انتقال انتخابی از PR #920 و provider failure modes باقی است |
| `cloud_resources` | کشف/ارزیابی منابع و برنامه انتخاب مبتنی بر شواهد | تست مستقل موجود؛ انتقال انتخابی PR #919 و پذیرش providerها باقی است |
| `experience` | حافظه تجربه، retrieval، feedback و اعتبارسنجی منبع | تست مستقل موجود؛ integration، consent و پذیرش عملیاتی باقی است |
| `knowledge` | منابع و قطعات دانش، FTS5، ارزیابی ادعا و شواهد | تست مستقل موجود؛ مالکیت داده، migration و انتقال انتخابی PR #921 باقی است |
| `learning` | curriculum، lesson، مرور و ارزیابی یادگیری | تست مستقل موجود؛ migration/انتقال داده و انتقال انتخابی PR #922 باقی است |
| `llm_runtime` | اتصال providerها، guard منابع/context و telemetry | کد و تست CI موجود؛ آزمون provider واقعی و پذیرش Host باقی است |
| `platform_adapters` | کشف قابلیت سیستم، سخت‌افزار و diagnostics | کد و تست CI موجود؛ اعتبارسنجی روی میزبان واقعی باقی است |
| `programming` | قرارداد وظایف برنامه‌نویسی و اتصال runtime | تست مستقل موجود؛ پذیرش end-to-end ابزارها و runtime واقعی باقی است |
| `quality` | dataset validation، diagnostics، benchmark، CLI و HTTP/JSON API | کد و تست CI موجود؛ پذیرش مستقل/Host و تغییر manifest به standalone پس از شواهد باقی است |
| `research` | کشف منبع HTTPS، کنترل SSRF/DNS، برنامه‌ریزی و task | تست مستقل و Host composition موجود؛ آزمون امنیت شبکه و پذیرش عملیاتی باقی است |
| `sandbox` | اجرای محدود، consent، timeout و audit؛ سرویس مستقل loopback و entrypoint اختیاری | PR #953 در main ادغام شده؛ clean-install، اجرای مستقل Linux/Windows و پذیرش عملیاتی کامل باقی است |
| `self_improvement` | proposal ledger و lifecycle کنترل تغییرات | تست مستقل موجود؛ پذیرش integration و اجرای کنترل‌شده باقی است |
| `storage` | migration، backup/restore و integrity verification | تست مستقل و Windows regressions موجود؛ انتقال انتخابی PR #914 و restore واقعی باقی است |
| `task_runtime` | صف SQLite پایدار، worker، lease، checkpoint، fencing، API و CLI | تست مستقل/clean-install موجود؛ lifecycle بیرونی، بازیابی چندفرایندی و پذیرش عملیاتی باقی است |

### معیار لازم برای مستقل اعلام‌کردن هر ماژول

1. نصب تمیز در محیط جداگانه و خارج از checkout پروژه.
2. import و اجرای entrypoint بدون import از Host یا sibling module.
3. مالکیت روشن تنظیمات، دیتابیس، migration و چرخه عمر.
4. ارتباط بین‌ماژولی فقط از قرارداد نسخه‌دار با timeout، احراز هویت و خطایابی مشخص.
5. تست‌های unit، integration، contract، failure/restart و بسته‌بندی.
6. مستندات نصب، اجرا، ارتقا، پشتیبان‌گیری و بازیابی.
7. پذیرش مستقل روی Linux و Windows، هرجا پشتیبانی اعلام شده است.

تا وقتی این معیارها کامل نشده‌اند، مقدار `standalone=false` حفظ می‌شود.

## 4. وضعیت معماری کلان

### پیاده‌سازی موجود
- Host مرکزی FastAPI و ۱۷ ماژول دامنه‌ای.
- Task Runtime با دیتابیس SQLite خصوصی، queue، lease، checkpoint، fencing و workerهای HTTP نسخه‌دار.
- قراردادهای بین‌ماژولی HTTP در چند مسیر.
- ماژول‌های LLM Runtime، Platform Adapters و Quality در main.
- تست‌های مستقل ماژول‌ها، Host composition، امنیت و CI لینوکس/ویندوز.

### در حال انجام
- انتقال مرحله‌ای ماژول‌های قدیمی به بسته‌های واقعاً مستقل.
- تکمیل مالکیت داده و حذف وابستگی‌های مستقیم بین ماژول‌ها.
- انتقال کامل lifecycle و worker ownership از Host به سرویس مستقل Task Runtime.
- پذیرش و پایش durable cleanup ادغام‌شده در main و بررسی عملکرد واقعی آن با چند worker.
- بازبینی مستقل امنیتی موارد باز در issue #52.

### باقی‌مانده معماری/محصول
- هیچ ماژول فعلی در manifest به‌عنوان مستقل پذیرفته نشده است.
- ماژول‌های مستقل اختصاصی برای ریاضیات، زبان/NLP، بینایی و صوت در فهرست ۱۷ ماژول فعلی وجود ندارند.
- قابلیت‌های علوم تخصصی و یادگیری چندوجهی هنوز باید به‌عنوان دامنه‌های مستقل طراحی و ارزیابی شوند.
- issue #290 هنوز باز است و معیار جامع پذیرش محصول، کیفیت یادگیری، UI، بازیابی، امنیت و آزمون عملیاتی را دنبال می‌کند.
- پذیرش نهایی UI فارسی/RTL، دسترس‌پذیری، مرورگرها و کارکردهای end-to-end کامل نشده است.

## 5. وضعیت عملیات پاک‌سازی گروهی Autonomous Engineering

### مشکل نسخه قبلی
مسیر قدیمی عملیات گروهی، کار را در درخواست HTTP و/یا حافظه فرایند نگه می‌داشت؛ بنابراین با restart یا چند worker نمی‌توانست وضعیت را به‌طور قابل اتکا بازیابی کند.

### تغییرات در PR #952
- حذف مسیر synchronous قدیمی از service.
- ثبت عملیات به‌عنوان managed task در Task Runtime.
- snapshot صفحه‌ای تاریخچه در زنجیره Taskهای پایدار؛ هر Task حداکثر ۵ صفحه را می‌خواند و cursor و فهرست شناسه‌ها را checkpoint می‌کند.
- ایجاد زنجیره child taskهای fenced و idempotent؛ هر Task حذف حداکثر ۵ شناسه را پردازش می‌کند و cursor و شمارنده‌ها را بعد از هر حذف ذخیره می‌کند.
- بررسی مجدد مالکیت Workflow و وضعیت completed قبل از حذف.
- رفتار idempotent در crash window: اگر DELETE انجام شده ولی checkpoint ذخیره نشده باشد، پاسخ 404 تأییدشده به‌عنوان حذف‌شده ثبت می‌شود.
- سقف ۱۰٬۰۰۰ اجرا و ۵۱۲ KiB برای checkpoint؛ تاریخچه بزرگ‌تر پیش از شروع حذف رد می‌شود. اندازهٔ هر واحد کار طوری محدود شده که timeout حداکثر ۳۰۰ ثانیهٔ endpoint رعایت شود.
- ثبت handler در manifest و worker laneهای embedded/external.
- نمایش وضعیت Task و polling پیشرفت در UI.
- تست‌های واحد برای restart، idempotency، صفحه ناقص و confirmation.

**وضعیت:** PR #952 در `main` ادغام شده است. تست‌های مستقیم route/API با FastAPI TestClient، قراردادهای HTTP، confirmation، وضعیت Task، خطاهای 404/409/422/503 و محدودیت loopback اضافه شده‌اند. CI exact-head روی SHA `b59ddcc31b30917b76d0ff01450beade62fc7837` موفق شد. تست restart/idempotency و worker-lane composition نیز در CI موفق‌اند؛ اما آزمون عملیاتی crash/restart واقعی و اجرای چند worker در میزبان واقعی هنوز اثبات نشده و جزو پذیرش باقی‌مانده است.

## 6. Pull Requestها و شاخه‌های باز

در زمان به‌روزرسانی این سند، PRهای زیر باز هستند؛ #952 ادغام شده و #911 به‌عنوان نسخه قدیمی جایگزین‌شده بسته شده است:

| PR | موضوع | وضعیت |
|---|---|---|
| #914 | Storage independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #918 | Sandbox independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #919 | Cloud Resources independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #920 | Cloud Quota independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #921 | Knowledge independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #922 | Learning independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #923 | AI Learning independence | پایه قدیمی و واگرا؛ انتقال انتخابی لازم |
| #925 | Host/module handler integration | پایه قدیمی و واگرا؛ اصلاح محدود و انتقال انتخابی لازم |

مقایسه شاخه‌های قدیمی با main نشان می‌دهد:
- #914: ۳۸ جلو و ۱۲۸ عقب.
- #918: ۴۰ جلو و ۱۲۶ عقب.
- #919: ۳۲ جلو و ۱۲۶ عقب.
- #920: ۲۹ جلو و ۱۲۶ عقب.
- #921: ۳۰ جلو و ۱۲۶ عقب.
- #922: ۸۴ جلو و ۱۲۶ عقب.
- #923: ۴۹ جلو و ۱۲۶ عقب.
- #925: ۶۷ جلو و ۳۶۵ عقب.

تغییرات ارزشمند این شاخه‌ها باید ماژول‌به‌ماژول به branch جدید از main منتقل شوند؛ merge مستقیم شاخه‌های واگرا مجاز نیست.

## 7. دیتابیس و Migration

- Task Runtime دیتابیس SQLite خصوصی خود را با مسیر تنظیم‌شونده دارد.
- PR #952 فقط از schema و checkpoint موجود Task Runtime استفاده می‌کند و migration جدیدی ایجاد نکرد.
- در این نوبت هیچ دیتابیس نصب‌شدهٔ کاربر متصل یا تغییر داده نشده است؛ خالی بودن دیتابیس در محیط کاربر، دسترسی به همان محیط را به‌طور خودکار فراهم نمی‌کند.
- هر تغییر schema باید migration نسخه‌دار، تست upgrade از نسخه قبلی، rollback/recovery و تست حفظ داده داشته باشد.
- دیتابیس واقعی یا داده‌های کاربر نباید برای تست پاک یا reset شوند؛ تست‌ها باید از دیتابیس موقت و مستقل استفاده کنند.

## 8. اولویت اجرایی باقی‌مانده

1. تکمیل پذیرش عملیاتی durable cleanup ادغام‌شده: crash/restart واقعی، اجرای هم‌زمان چند worker، timeout/retry و مشاهده‌پذیری.
2. انتقال انتخابی #914، #918–#923 و بازسازی #925 بر پایه main، هر بار یک ماژول و با Change-Based Testing؛ ادغام مستقیم شاخه‌های واگرا ممنوع.
3. تکمیل lifecycle و deployment مستقل Task Runtime و حذف مالکیت اجرایی باقیمانده از Host.
4. تکمیل issue #52 با بازبینی امنیتی مستقل.
5. اجرای معیارهای issue #290 برای UI، کیفیت یادگیری، persistence/recovery و پذیرش end-to-end.
6. طراحی ماژول‌های مستقل Math، Language/NLP، Vision/Audio و علوم تخصصی؛ بدون ادعای وجود آن‌ها در نسخه فعلی.
7. پذیرش عملیاتی روی میزبان واقعی Linux/Windows و بررسی تنظیمات Ollama، GitHub CLI، Runner، Broker، backup/restore و اتصال‌های واقعی.

## 9. پیوندهای مرجع

- [Repository main](https://github.com/cognitive-kernel/Personal-AI-assistant/tree/main)
- [PR #951 — Change-Based Testing](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/951)
- [PR #952 — Durable cleanup](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/952)
- [Issue #290 — معیار جامع پذیرش](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)
- [Issue #52 — بازبینی مستقل امنیتی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)
- [Module migration inventory](architecture/MODULE_MIGRATION_INVENTORY.fa.md)


## بازبینی تکمیلی — 2026-12-16، SHA دقیق main

این بخش وضعیت قبلی را با داده‌های تازه GitHub جایگزین می‌کند:

- HEAD فعلیِ بررسی‌شده: `5f5dbdb2e357e2b0ddb33ee6495ec63b39f91c42`.
- در این SHA، CodeQL و Dependency Audit موفق‌اند؛ workflow تست‌ها در آخرین poll هنوز در حال اجرا بود و نتیجه نهایی آن‌ها قابل اعلام نبود.
- اجرای `.github/workflows/autonomous-codex-engineering.yml` با run ID `49730292749` در همان SHA شکست خورده، ولی endpoint مربوط به jobs فهرست خالی برگردانده است. از شواهد فعلی نمی‌توان علت را به خطای کد، خطای runner یا خطای workflow نسبت داد. این اجرا باید جداگانه بررسی شود و تا آن زمان یک مانع تشخیصی باز محسوب می‌شود.
- هشت PR باز همچنان وجود دارند: #914، #918، #919، #920، #921، #922، #923 و #925. همه به‌جای `main` به شاخه قدیمی `refactor/independent-module-layout` متصل‌اند.
- مقایسه تازه با `main`: #914 (38 ahead/128 behind)، #918 (40/126)، #919 (32/126)، #920 (29/126)، #921 (30/126)، #922 (84/126)، #923 (49/126)، #925 (67/365). هیچ‌کدام برای ادغام مستقیم آماده نیستند.
- بررسی مجدد PR #925 نشان داد diff آن فقط اصلاح URL نیست؛ تغییرات هم‌زمان در Host composition، مالکیت Learning/Storage، Research، Task Runtime، migration و تست‌های سراسری دارد. بنابراین cherry-pick یا merge کامل آن پرریسک است و باید تغییرات مستقل آن جداگانه بازسازی شوند.
- Issue #52 و #290 هنوز باز هستند. اسکن CodeQL موفق، جایگزین triage هشدارها و بازبینی مستقل امنیتی نیست؛ تست‌های repository نیز جایگزین آزمون روی میزبان واقعی، ارزیابی انسانی مدل و تمرین backup/restore/rollback نمی‌شوند.
- پایگاه‌داده کاربر از طریق دسترسی GitHub قابل مشاهده یا تغییر نیست. تغییرات دیتابیس خود پروژه باید در شاخه کاری و روی دیتابیس موقت/خالی تست شوند؛ هیچ دیتابیس محلی یا راه دور کاربر در این بازبینی تغییر نکرده است.

### کارهای تکمیل‌نشده با اولویت

1. دریافت نتیجه نهایی workflow تست‌ها روی SHA فوق؛ اگر شکست خورد، رفع همان خطا و اجرای مجدد تست‌های مربوطه روی SHA جدید.
2. تشخیص run بدون Job مربوط به Autonomous Engineering؛ تا روشن‌شدن علت، نباید آن را موفق یا بی‌اهمیت فرض کرد.
3. بازسازی مستقل تغییرات قابل استفاده PRهای #914 و #918–#923 روی شاخه‌های جدید مبتنی بر main؛ هر PR باید فقط یک مرز ماژولی را تغییر دهد و تست مستقل، قرارداد، Host composition و migrationهای مرتبط را اجرا کند.
4. طراحی مجدد بخش‌های معتبر PR #925 به چند تغییر کوچک: explicit API origin، Learning service/Task Runtime composition، Storage ownership و Research adapter؛ هر بخش با تست‌های مستقل و بدون جابه‌جایی ناخواسته مالکیت داده.
5. تکمیل پذیرش UI و دسترس‌پذیری، ارزیابی زنده مدل با digest ثابت و adjudication انسانی، تست بازیابی crash/restart و چندفرایندی، و تمرین واقعی backup/restore/rollback روی میزبان هدف.
6. بازبینی امنیتی مستقل و ثبت reviewer/findings/retest در Issue #52.
7. بستن تمام معیارهای پذیرش Issue #290 با شواهد قابل بازتولید؛ تا آن زمان پروژه کامل یا آماده انتشار اعلام نمی‌شود.


## بازبینی تکمیلی — پس از ادغام PR #953

- SHA مبنای این بازبینی: `a7fde525913ff3cb8c7662774ecc59ee19763b35`.
- PR #953 با عنوان «feat(sandbox): add optional standalone loopback service» با روش squash در `main` ادغام شد. Commit ادغام: `a7fde525913ff3cb8c7662774ecc59ee19763b35`.
- تمام ۷ workflow ثبت‌شده برای head PR #953 موفق بودند: Sandbox integration CI، Independent Module Tests، Module Isolation Audit، CodeQL، Dependency Audit، tests و browser-e2e.
- تغییرات PR #953: FastAPI/Pydantic از وابستگی‌های اجباری بسته Sandbox خارج شدند؛ extraهای `http`، `server` و `test` اضافه شدند؛ سرویس مستقل FastAPI، health endpoint، دستور `sandbox-server` و اجرای `python -m sandbox_runner` اضافه شدند؛ bind غیر-loopback و پورت نامعتبر رد می‌شود.
- مقدار `standalone=false` عمداً حفظ شده است؛ موفقیت CI PR، جایگزین clean-install خارج از checkout و پذیرش عملیاتی مستقل نیست.
- بازبینی پس از ادغام ناسازگاری `requirements.txt` را مشخص کرد. PR #954 این فایل را با extraهای اختیاری `pyproject.toml` همسان می‌کند، وابستگی‌های منسوخ OpenTelemetry و `httpx2` را حذف می‌کند و `httpx` استاندارد را برای TestClient می‌افزاید. همچنین تست بسته‌بندی اصلاح شده تا import هسته Sandbox بررسی کند که FastAPI به‌صورت ناخواسته بارگذاری نمی‌شود. نتیجه CI این PR باید پیش از ادغام بررسی شود.
- اجرای push workflowها روی SHA ادغام هنوز در این بازبینی نتیجه‌ای برنگرداند؛ نتیجه PR checks برای head قبلی موفق است و باید CI پس از merge نیز جداگانه بررسی شود.
- PRهای قدیمی #914، #918، #919، #920، #921، #922، #923 و #925 همچنان بر اساس شاخه قدیمی هستند و نباید مستقیم merge شوند. #953 این فهرست را به‌عنوان PR مستقل و مبتنی بر main تکمیل کرده و جایگزین merge مستقیم #918 نشده است؛ #918 همچنان باز و نیازمند انتقال انتخابی است.

### وضعیت دقیق Sandbox پس از PR #953

**انجام‌شده**
- بسته‌بندی core بدون وابستگی اجباری Python.
- extraهای HTTP، Server و Test در `pyproject.toml`.
- سرویس FastAPI مستقل و health endpoint.
- اجرای سرویس فقط روی loopback و اعتبارسنجی پورت.
- entrypoint ماژول و console script.
- تست‌های واحد برای host، port و route registration.
- CI هدفمند PR #953 با همه ۷ workflow موفق.

**باقی‌مانده**
1. تکمیل و تأیید CI مربوط به PR #954؛ به‌ویژه تست ایزوله Sandbox با بررسی عدم import شدن FastAPI هنگام import هسته.
2. تست نصب تمیز core بدون extra و نصب `[server]` و `[test]` در محیط‌های واقعاً جداگانه.
3. اجرای مستقل سرویس و تست health/route روی Linux و Windows.
4. بررسی عملکرد و امنیت API در اجرای واقعی، token configuration و عدم امکان bind عمومی.
5. تکمیل پذیرش Host consumer و Task Runtime contract.
6. فقط پس از تکمیل موارد بالا، ارزیابی مجدد `standalone=true`.

### وضعیت کلی باقی‌مانده
ادغام PR #953 فقط بخشی از مسیر استقلال Sandbox است و به معنی تکمیل پروژه نیست. اولویت‌های سایر ماژول‌ها، امنیت مستقل (#52)، پذیرش جامع محصول (#290)، UI/RTL، ارزیابی کیفیت یادگیری، recovery و backup/restore/rollback مطابق بخش‌های قبلی این سند همچنان باز هستند.


---

## بازبینی نهایی وضعیت مخزن — پس از ادغام PR #954

**مبنای این الحاقیه:** شاخه `main`، commit دقیق `1ffd2effc8b456ea0c94392f0ad00c34bbbaa573`، تاریخ 2026-12-16. این بخش بر وضعیت زنده GitHub پس از ادغام PR #954 اولویت دارد و snapshotهای قدیمی‌تر همین سند را برای وضعیت فعلی اصلاح می‌کند.

### 1. تغییرات تازه و شواهد CI

- PR #954 با عنوان `fix(sandbox): align requirements and refresh completion audit` با روش squash در `main` ادغام شد: [PR #954](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/954)، commit `1ffd2effc8b456ea0c94392f0ad00c34bbbaa573`.
- تغییرات: همسان‌سازی `app/modules/sandbox/requirements.txt` با optional extras بسته، جایگزینی `httpx2` با `httpx` و حذف وابستگی‌های نامرتبط، و تستی که تضمین می‌کند import هسته Sandbox به‌طور ناخواسته FastAPI را بارگذاری نمی‌کند.
- روی head دقیق PR یعنی `4b687936769d94ebb02d4d102caec86fe8d0cbdb`، تست Linux، تست کامل Windows، Windows storage regressions، CodeQL، Dependency Audit، Sandbox isolated، Legacy schema registry، Browser dashboard smoke، Module Isolation Audit، Sandbox integration و Independent Module Tests موفق شدند. jobهای Host composition که با دامنه این تغییر مستنداتی/بسته‌بندی مرتبط نبودند skipped شدند.
- Full project acceptance suite در PR skipped بود؛ این job شرطی است و تا زمانی که همه manifestها استقلال را اعلام و اثبات نکرده‌اند فعال نمی‌شود. skipped را نباید success پذیرش نهایی تعبیر کرد.
- پس از ادغام، CI روی commit دقیق `1ffd2effc8b456ea0c94392f0ad00c34bbbaa573` شروع شد. در زمان این ثبت، Full Linux، Full Windows، Windows storage regressions، Sandbox isolated، Legacy schema registry، CodeQL و Browser dashboard smoke هنوز در حال اجرا بودند؛ real-Docker Sandbox و Dependency Audit موفق شده بودند. نتیجه نهایی post-merge هنوز قابل اعلام نیست و باید با runهای زیر دوباره بررسی شود:
  - tests: [49735117304](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117304)
  - Independent Module Tests: [49735117432](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117432)
  - CodeQL: [49735117398](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117398)
  - Browser E2E/dashboard smoke: [49735117341](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117341)
  - Dependency Audit: [49735117376](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117376)
  - real-Docker Sandbox: [49735117422](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117422)
  - pip graph update: [49735124257](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735124257)

### 2. موجودی قطعی ماژول‌ها

بازخوانی هر ۱۷ فایل `app/modules/*/module.toml` روی همین `main` نشان داد **هر ۱۷ ماژول هنوز `standalone = false` دارند**. بنابراین هیچ‌کدام را نمی‌توان بر اساس manifest، ماژول مستقلِ پذیرفته‌شده اعلام کرد؛ تست isolated موجود فقط یک لایه از شواهد است.

| ماژول | قابلیت‌های اصلی موجود در مخزن | وضعیت و کار باقی‌مانده |
|---|---|---|
| `ai_learning` | مدیریت course/topic/lesson/run، مرورگر، ارزیابی و SQLite خصوصی | تست مستقل موجود؛ نصب/اجرای مستقل، چرخه داده و پذیرش مرورگر/Provider واقعی باز |
| `autonomous_engineering` | عامل مهندسی، Git/Codex، صف و checkpoint، کنترل و داشبورد، broker | تست مستقل و Host composition موجود؛ پذیرش واقعی Windows service/Runner، crash recovery و چند worker باز |
| `chat` | API گفتگو، تاریخچه، feedback و اتصال اختیاری به Learning/Research | پیاده‌سازی و تست موجود؛ E2E واقعی و پذیرش قرارداد مصرف‌کننده‌ها باز |
| `cloud_quota` | گردآوری read-only سهمیه OCI/Kaggle با consent و snapshot | parser/API و تست موجود؛ انتقال انتخابی PR #920 و آزمون provider failure/credential باز |
| `cloud_resources` | کشف و ارزیابی منابع، شواهد و برنامه انتخاب | کد، دیتابیس خصوصی و قراردادها موجود؛ انتقال انتخابی PR #919 و پذیرش providerها باز |
| `experience` | حافظه تجربه، retrieval، feedback، embedding و source revalidation | کد و تست موجود؛ پذیرش مستقل، consent، retention و integration واقعی باز |
| `knowledge` | منابع و قطعات دانش، FTS5، claim/evidence و factual review | کد و تست موجود؛ cutover کامل مالکیت داده، migration/restore و انتقال انتخابی PR #921 باز |
| `learning` | curriculum، lesson، ارزیابی، مرور و نگهداری دانش | کد و تست موجود؛ انتقال داده/مالکیت نهایی، worker lifecycle و PR #922 باز |
| `llm_runtime` | Ollama/OpenAI-compatible، chat/embedding، context/resource guard و telemetry | کد و تست موجود؛ آزمون provider واقعی، benchmark پایدار و پذیرش Host/امنیت باز |
| `platform_adapters` | کشف سیستم‌عامل، CPU/RAM/GPU، resource budget و CLI | کد و تست موجود؛ پذیرش روی میزبان‌های واقعی و تنوع سخت‌افزار باز |
| `programming` | قرارداد وظیفه برنامه‌نویسی، تاریخچه اجرا و اتصال LLM/Learning/Task Runtime | کد و تست موجود؛ پذیرش end-to-end با runtime و ابزار واقعی باز |
| `quality` | اعتبارسنجی dataset، diagnostics، benchmark، CLI و HTTP/JSON | کد و تست موجود؛ پذیرش مستقل/Host و اتصال به ارزیابی انسانی باز |
| `research` | کشف منبع HTTPS، DNS/IP pinning، کنترل SSRF و task/plan | تست مستقل و Host composition موجود؛ آزمون امنیت شبکه و پذیرش provider/میزبان واقعی باز |
| `sandbox` | اجرای محدود Docker، consent/audit، timeout و API loopback اختیاری | PR #953 و #954 در main؛ clean-install واقعی core/server، اجرای مستقل Linux/Windows و پذیرش امنیتی/runtime باز |
| `self_improvement` | proposal ledger، lifecycle کنترل تغییر، Git/Docker و audit | کد و تست موجود؛ اجرای کنترل‌شده، rollback واقعی و پذیرش end-to-end باز |
| `storage` | migration، fingerprint، backup/restore و integrity verification | کد و Windows regressions موجود؛ انتقال انتخابی PR #914 و تمرین restore واقعی باز |
| `task_runtime` | صف SQLite، worker، lease/fencing، checkpoint، API و CLI | تست و API موجود؛ deployment/lifecycle مستقل، recovery چندفرایندی و پذیرش عملیاتی باز |

### 3. وضعیت معماری کلان

**پیاده‌سازی‌شده در مخزن**
- Host مرکزی و ۱۷ بسته دامنه‌ای با manifest و تست‌های مستقل.
- Task Runtime با queue پایدار SQLite، worker، lease، checkpoint و fencing.
- چند قرارداد ارتباطی نسخه‌دار HTTP بین ماژول‌ها و APIهای loopback.
- LLM Runtime، Platform Adapters، Quality، Research، Storage و Sandbox.
- CI هدفمند Change-Based، تست‌های Linux/Windows، CodeQL، Dependency Audit و Browser E2E.
- UIهای موجود برای Chat، AI Learning و Autonomous Engineering.

**در حال تکمیل**
- تبدیل بسته‌های قابل نصب به سرویس‌های واقعاً مستقل، بدون وابستگی import-time به Host یا sibling module.
- تکمیل مالکیت داده و انتقال مرحله‌ای مسیرهای legacy به دیتابیس خصوصی هر ماژول.
- جداسازی کامل lifecycle و worker ownership از Host و پذیرش deployment مستقل Task Runtime.
- انتقال گزینشی کد مفید PRهای قدیمی به شاخه‌های تازه مبتنی بر main.
- تکمیل پذیرش عملیاتی Sandbox و Autonomous Engineering.

**قابلیت‌های محصولی که هنوز به‌صورت ماژول مستقل در این موجودی وجود ندارند**
- Math مستقل (جبر، هندسه، آمار، اثبات و محاسبات نمادین).
- Language/NLP مستقل (مدیریت چندزبان، ترجمه، تحلیل و تولید زبان به‌عنوان دامنه مستقل).
- Vision و Audio مستقل (ورودی/خروجی تصویر، گفتار و پردازش چندوجهی).
- لایه یکپارچه ارزیابی چندوجهی و human-in-the-loop با معیارهای قابل تکرار.
وجود قابلیت‌های پراکنده یا استفاده از Provider خارجی به معنی وجود این ماژول‌های مستقل نیست.

### 4. Pull Requestها و Issueهای باز

در snapshot فعلی GitHub، هشت PR باز وجود دارند و همگی به‌جای `main` به شاخه قدیمی `refactor/independent-module-layout` متصل‌اند؛ هیچ‌کدام را نباید مستقیم ادغام کرد:

| PR | دامنه | اقدام |
|---|---|---|
| [#914](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914) | Storage | بررسی diff و انتقال گزینشی به PR جدید مبتنی بر main |
| [#918](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918) | Sandbox | فقط مواردی که در #953/#954 پوشش داده نشده‌اند منتقل شوند |
| [#919](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919) | Cloud Resources | انتقال ماژول‌محور، تست contract و migration |
| [#920](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920) | Cloud Quota | انتقال read-only providerها و consent/failure tests |
| [#921](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921) | Knowledge | بررسی مالکیت داده و legacy cutover پیش از انتقال |
| [#922](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922) | Learning | انتقال service/worker با حفظ قرارداد و fencing |
| [#923](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923) | AI Learning | انتقال با تست مرورگر و دیتابیس مستقل |
| [#925](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/925) | Host/module integration | تجزیه به تغییرهای کوچک؛ merge/cherry-pick کامل ممنوع |

Issueهای باز و مهم:
- [#52 — بازبینی امنیتی مرز شبکه Ollama](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52): نیازمند reviewer مستقل، ثبت یافته‌ها و retest؛ CodeQL به‌تنهایی جایگزین آن نیست.
- [#290 — تکمیل gateهای پذیرش محصول و UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290): برنامه پذیرش محصول، UI دسترس‌پذیر و عملیات واقعی هنوز باز است.
- [#769 — بازپایه‌گذاری و اعتبارسنجی PRهای قدیمی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/769): پیگیری کارهای قدیمی؛ باید با وضعیت انتقال انتخابی PRها هماهنگ شود.

### 5. سیاست Change-Based Testing و وضعیت پذیرش

سیاست مستند در `docs/CI_TEST_SELECTION.fa.md` مسیرهای تغییر را به تست‌های مرتبط نگاشت می‌کند:
- یک ماژول: تست ایزوله همان ماژول و تست سریع مشترک؛ برای ماژول‌های Windows-sensitive، regressionهای Windows نیز اجرا می‌شوند.
- چند ماژول یا تغییر Host/API/bootstrap/root config: تست ماژول‌های متأثر، Host composition و Full Suite محافظه‌کارانه.
- schema/migration: تست migration، schema، restore/rollback و یکپارچگی مرتبط.
- امنیت/شبکه: CodeQL، Dependency Audit و تست‌های امنیتی/شبکه‌ای.
- فقط Markdown: تست‌های سنگین اجرا نمی‌شوند، اما اعتبارسنجی مستندات و کنترل‌های سریع باقی می‌مانند.
- push به main و نقاط پذیرش نهایی: Full Suite لینوکس و ویندوز.

**نکته پذیرش:** سند سیاست موجود است و انتخاب scope در CI اجرا شده؛ اما Full project acceptance در اجرای جاری به دلیل شرط manifestهای `standalone=true` skipped می‌شود. از آنجا که در main هر ۱۷ manifest هنوز false هستند، پذیرش مستقل تمام ماژول‌ها هنوز gate باز است. همچنین باید بعد از هر تغییر workflow، سناریوهای انتخاب scope (تک‌ماژول، چندماژول، Host، migration، security، docs و push به main) با تست workflow تأیید شوند.

### 6. دیتابیس و Migration

- ۱۷ ماژول دارای manifestهای SQLite/مالکیت داده یا قراردادهای دیتابیس هستند؛ برخی schema_version و migration table اختصاصی دارند.
- دیتابیس خالی اعلام‌شده توسط مالک، امکان طراحی migrationهای تازه را فراهم می‌کند، اما دسترسی عملیاتی به دیتابیس از GitHub ایجاد نمی‌شود.
- تغییرات Schema باید migration نسخه‌دار، تست از دیتابیس خالی، تست upgrade از آخرین schema، integrity/foreign-key check و آزمون backup/restore/rollback داشته باشند.
- تست‌ها باید روی دیتابیس موقت و مستقل اجرا شوند. هیچ دیتابیس خارجی/محلی کاربر در این بازبینی تغییر داده نشده است.

### 7. ترتیب اجرایی پیشنهادی برای تکمیل واقعی

1. تکمیل و بررسی نتایج post-merge CI روی SHA `1ffd2effc8b456ea0c94392f0ad00c34bbbaa573`؛ رفع هر failure و ثبت نتیجه دقیق.
2. بازبینی امنیتی #52 و اصلاح موارد قابل بازتولید با تست‌های امنیتی مرتبط.
3. بازسازی PR #914 (Storage) روی branch جدید از main؛ تست migration/backup/restore، Windows regressions و contractها؛ سپس ادغام در صورت سبز بودن.
4. انتقال موارد باقیمانده Sandbox از #918 فقط در صورت نبود همپوشانی با #953/#954.
5. انتقال Cloud Resources (#919) و Cloud Quota (#920) با تست مستقل و contract مشترک.
6. انتقال Knowledge (#921)، سپس Learning (#922) و AI Learning (#923) با بررسی مالکیت داده، migration و fencing.
7. شکستن #925 به PRهای کوچک Host/contract؛ هر PR فقط یک concern و تست وابستگی‌های مستقیم.
8. تکمیل lifecycle و deployment مستقل Task Runtime و آزمون crash/restart، چند worker، lease expiry و recovery.
9. بستن gateهای UI (#290): RTL، keyboard، screen reader، contrast، responsive، E2E و پذیرش انسانی روی میزبان هدف.
10. ارزیابی زنده LLM با مدل و digest ثابت، dataset نسخه‌دار، معیارهای فارسی/انگلیسی و adjudication انسانی.
11. طراحی و پیاده‌سازی ماژول‌های Math، Language/NLP، Vision و Audio فقط پس از تعریف قرارداد، مالکیت و معیار پذیرش مستقل.
12. اجرای Full Test Suite نهایی Linux/Windows، CodeQL، Dependency Audit، Browser E2E و Full project acceptance؛ سپس ثبت نسخه و release readiness.

**تصمیم فعلی:** پروژه در وضعیت توسعه و پذیرش میانی است، نه تکمیل‌شده و نه آماده انتشار. موارد mergeشده در main، قابلیت‌های موجود در کد، تست‌های CI، و پذیرش عملیاتی/محصولی در این سند جدا نگه داشته شده‌اند.


---

## بازبینی زنده تکمیلی — 2026-12-16

**مبنای این الحاقیه:** شاخه `main` با HEAD برابر `4f5f01c768c0568581ac7f249fe330161c1053d2`. این بخش، وضعیت PRها و CI را پس از ادغام #954 به‌روزرسانی می‌کند.

### وضعیت CI روی HEAD فعلی main

| بررسی | Run | نتیجه مشاهده‌شده |
|---|---:|---|
| انتخاب دامنه تست | [49735323518](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323518) | موفق |
| تست بسته Python | [49735323518](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323518) | موفق |
| Full Test Suite لینوکس | [49735323518](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323518) | موفق |
| Windows Storage regressions | [49735323518](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323518) | موفق |
| Full Test Suite ویندوز | [49735323518](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323518) | در آخرین بررسی هنوز در حال اجرا؛ نتیجه نهایی ثبت نشده |
| CodeQL | [49735323467](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323467) | موفق |
| Dependency Audit | [49735323672](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735323672) | موفق |
| Browser dashboard smoke | [49735117341](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49735117341) | موفق |

بنابراین کنترل‌های مشاهده‌شده به‌جز Full Test Suite ویندوز موفق‌اند؛ وضعیت Windows تا تکمیل همان run باز می‌ماند. Full project acceptance suite در اجرای جاری فعال نشده/شرط پذیرش آن برقرار نیست؛ موفقیت CI جاری به معنی پذیرش نهایی کل محصول نیست.

### بررسی جزئی PR #914 — Storage

- PR: [#914](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914)
- عنوان: `feat(storage): isolate portable storage primitives and standalone API`
- وضعیت: باز؛ base آن `refactor/independent-module-layout` است، نه `main`.
- Head: `9d8d813263cd8bf1a6709cb050e0cfe4e7bfad54`.
- دامنه: ۱۲۱ فایل، ۲۷۸۶ خط افزوده و ۱۳۵۸ خط حذف.
- فایل‌های تغییرکرده فقط به Storage محدود نیستند؛ تغییراتی در Host، دیتابیس، Learning، Knowledge، Task Runtime، Sandbox، Research، Self Improvement، تست‌های مشترک و migration ownership نیز وجود دارد.

در بازبینی patchهای کلیدی، این موارد مشاهده شد:
1. تغییر `app/db.py` مسیر اتصال Learning و ترتیب/مالکیت initialization دیتابیس‌ها را تغییر می‌دهد؛ این تغییر نیازمند بررسی سازگاری migration و تست composition است.
2. در `scripts/module_migration/audit.py` فهرست couplingهای Host به‌صورت یک‌جا خالی شده است. حذف فهرست دستی بدون اثبات مستقل تمام مسیرهای runtime، شاهد کافی برای رفع coupling نیست.
3. تغییر `file_ownership.json` و تعداد زیادی adapter و task در PR، نشان می‌دهد این PR عملاً یک تغییر چندماژولی است.
4. Storage تغییرات مفیدی مانند تست clean-install در Linux/Windows، بررسی import boundary، الزام manifest کامل چهار دیتابیس برای backup زمان‌بندی‌شده و پشتیبانی از schema fingerprintهای پذیرفته‌شده دارد؛ اما این patchها هنوز روی HEAD فعلی main تست نشده‌اند.

**تصمیم:** PR #914 نباید مستقیم merge یا به‌صورت کامل cherry-pick شود. قابلیت‌های مفید باید پس از بازبینی کامل هر فایل، به PRهای کوچک مبتنی بر main منتقل شوند. تغییرات دیتابیس و Learning باید از تغییرات بسته‌بندی Storage جدا باشند و migration/schema/backup/restore و قراردادهای متأثر را با Change-Based Testing پوشش دهند. تا انجام این کار، استقلال Storage پذیرفته‌شده نیست و `standalone=false` باقی می‌ماند.

### وضعیت زنده Pull Requestها و Issueها

در snapshot زنده GitHub، هشت PR بازند و همه به شاخه قدیمی `refactor/independent-module-layout` متصل‌اند:

| PR | دامنه | وضعیت فعلی |
|---|---|---|
| [#914](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914) | Storage | بررسی شد؛ انتقال گزینشی لازم |
| [#918](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918) | Sandbox | انتقال فقط موارد پوشش‌داده‌نشده در #953/#954 |
| [#919](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919) | Cloud Resources | انتقال گزینشی و تست provider/contract |
| [#920](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920) | Cloud Quota | انتقال گزینشی و تست consent/failure |
| [#921](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921) | Knowledge | انتقال پس از بررسی مالکیت داده و migration |
| [#922](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922) | Learning | انتقال با تست lifecycle، migration و fencing |
| [#923](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923) | AI Learning | انتقال با تست مستقل و browser/data lifecycle |
| [#925](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/925) | Host integration | تقسیم به تغییرات کوچک؛ انتقال کامل ممنوع |

Issueهای باز:
- [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52): بازبینی امنیتی مستقل مرز شبکه Ollama.
- [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290): gateهای پذیرش محصول، UI و دسترس‌پذیری.
- [#769](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/769): بازپایه‌گذاری و اعتبارسنجی کارهای PR قدیمی.

### فهرست وضعیت کارها

**انجام‌شده و ادغام‌شده در main**
- پیاده‌سازی انتخاب دامنه تست Change-Based در CI و نگاشت تغییرات به تست‌های مرتبط.
- Task Runtime پایه با queue پایدار، worker، lease/fencing، checkpoint و API/CLI.
- عملیات durable cleanup در Autonomous Engineering و تست‌های واحد/قراردادی آن.
- بسته‌بندی مستقل اولیه Sandbox، سرویس loopback و health endpoint در #953.
- اصلاح وابستگی‌ها و تست import/package Sandbox در #954.
- مستند وضعیت جامع ماژول‌ها، معماری، PRها، issueها و ترتیب کار.

**در حال انجام یا در انتظار پذیرش**
- Full Test Suite ویندوز روی HEAD فعلی main؛ نتیجه آن در آخرین poll هنوز نهایی نشده است.
- استقلال واقعی ۱۷ ماژول؛ تست‌های مستقل موجودند، اما تمام manifestها `standalone=false` هستند.
- انتقال گزینشی PRهای قدیمی به branchهای تازه مبتنی بر main.
- تکمیل مالکیت داده و انتقال مسیرهای legacy به ماژول‌های مالک.
- lifecycle و deployment مستقل Task Runtime و اثبات recovery در شرایط چند worker.
- پذیرش عملیاتی Sandbox و Autonomous Engineering روی محیط واقعی.
- پذیرش زنده providerهای LLM و ارزیابی کیفیت با مدل/dataset ثابت.

**باقی‌مانده**
- بازبینی امنیتی مستقل #52 و رفع یافته‌های قابل بازتولید.
- تکمیل gateهای UI در #290: RTL، keyboard، screen reader، contrast، responsive و E2E انسانی.
- migration/backup/restore و rollback عملی برای همه دیتابیس‌های ماژولی که مالکیتشان تغییر می‌کند.
- انتقال و پذیرش Storage، Cloud Resources، Cloud Quota، Knowledge، Learning و AI Learning.
- بازسازی Host integration به تغییرات کوچک با قراردادهای نسخه‌دار و حذف coupling واقعی.
- طراحی و پیاده‌سازی ماژول‌های مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در موجودی فعلی ۱۷ ماژول وجود ندارند.
- پذیرش نهایی Full Suite روی Linux و Windows، امنیت، browser E2E، full project acceptance و release readiness.

### قواعد اجرایی دیتابیس

خالی بودن دیتابیس محیط توسعه، تغییر schema را مجاز می‌کند؛ با این حال هر تغییر باید migration نسخه‌دار و قابل تکرار داشته باشد. حداقل تست هر تغییر دیتابیس:
1. ساخت دیتابیس از صفر و اجرای تمام migrationها.
2. اجرای migration از آخرین schema شناخته‌شده.
3. بررسی schema fingerprint، integrity و foreign keys.
4. تست قرارداد و یکپارچگی ماژول‌های مصرف‌کننده.
5. تست backup/restore و rollback یا recovery در صورت شکست.
6. اجرای همه موارد روی دیتابیس موقت؛ هیچ اتصال یا تغییری روی دیتابیس واقعی کاربر در این بازبینی انجام نشده است.

**جمع‌بندی:** توسعه و تست پروژه ادامه دارد. بخش‌هایی از زیرساخت و CI پیاده‌سازی و ادغام شده‌اند، اما استقلال عملیاتی ماژول‌ها، پذیرش محصول و آمادگی انتشار هنوز اثبات نشده است. هیچ PR قدیمی چندماژولی نباید بدون بازسازی و تست دقیق وارد main شود.


---

## بازبینی نهایی پس از ادغام اصلاحات Storage — 2026-12-16

**مبنای این بخش:** شاخه `main` پس از ادغام PR #956 با HEAD برابر `f5cf2a59d113117ddf67cba0636a7c0e19d50b30`.

### تغییرات ادغام‌شده

- [PR #955](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/955) — به‌روزرسانی مستندات زنده وضعیت پروژه؛ ادغام‌شده در commit `53cfd6a1f08923edca3033d275e24a3892d28a8a`.
- [PR #956](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/956) — اصلاح مرز وابستگی و قرارداد Backup در Storage؛ ادغام‌شده در commit `f5cf2a59d113117ddf67cba0636a7c0e19d50b30`.

PR #956 شامل این تغییرات بود:
1. یکسان‌سازی نام توزیع Python با manifest ماژول: `portable-storage-primitives`.
2. حذف وابستگی‌های اجباری و بلااستفاده از نصب هسته Storage؛ وابستگی‌های HTTP و تست فقط از extraهای اختیاری نصب می‌شوند.
3. تست نصب هسته بدون FastAPI، Pydantic، Uvicorn و OpenTelemetry و بدون import شدن Host.
4. اصلاح خطای واقعی Scheduler: پذیرش فقط manifest نسخه ۳ با چهار store دقیق `settings`، `learning`، `cloud_resources` و `task_runtime`. پیش از این Scheduler سه store می‌خواست، در حالی که Host چهار store تولید می‌کرد؛ بنابراین backup کامل ممکن بود اشتباهاً ناموفق گزارش شود.
5. اضافه شدن تست‌های regression برای manifest ناقص، قدیمی و malformed.
6. افزودن workflow مستقل Windows برای نصب تمیز، اجرای تست‌های Storage و بررسی import boundary.
7. ثبت workflow جدید در `scripts/module_migration/file_ownership.json` تا Audit هیچ فایل tracked بدون مالک نداشته باشد.

هیچ schema یا migration دیتابیسی در این PR تغییر نکرد؛ اصلاح مشکل به تغییر قرارداد manifest و تست‌های آن محدود بود.

### شواهد تست PR #956

| کنترل | Run | نتیجه |
|---|---:|---|
| Full Test Suite لینوکس | [49740289454](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289454) | ۲۵۶۶ موفق، ۱۷ skipped، ۸۳ deselected |
| Full Test Suite ویندوز | [49740289454](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289454) | ۲۵۷۶ موفق، ۷ skipped، ۸۳ deselected |
| Windows Storage regressions | [49740289454](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289454) | موفق |
| Storage clean-install و تست‌های مستقل Windows | [49740289166](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289166) | ۲۸ تست موفق؛ core clean-install smoke موفق |
| تست‌های مستقل ۱۷ ماژول و Host composition | [49740289162](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289162) | همه jobهای ماژول و Host موفق |
| Module Isolation Audit | [49740289181](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289181) | موفق |
| CodeQL | [49740289515](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289515) | موفق |
| Dependency Audit | [49740289157](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289157) | موفق |
| Browser dashboard smoke/E2E | [49740289153](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49740289153) | موفق |

خروجی Audit:
- `tracked_unassigned_count = 0`
- `module_boundary_violations = 0`
- `legacy_module_to_host_edges = 0`
- `database_contracts = 17`
- `database_contract_failures = 0`
- `audit_gate_passed = true`

در تست Linux، ۸۳ مورد به‌دلیل markerهای سراسری `browser_e2e` و `sandbox_integration` از اجرای pytest اصلی خارج شدند؛ Browser E2E جداگانه اجرا و موفق شد. تست‌های sandbox integration در این PR اجرا نشدند، چون تغییر Sandbox در دامنه PR نبود. تعداد skippedها نیز عمدتاً شامل تست‌های وابسته به Windows/PowerShell در اجرای Linux و برعکس است؛ skipped را موفقیت تست اجرانشده محسوب نمی‌کنیم.

**Full project acceptance suite همچنان skipped است**؛ چون شرط آن پذیرش استقلال عملیاتی همه ماژول‌هاست و هیچ‌یک از ۱۷ manifest هنوز `standalone = true` ندارد. موفقیت تست مستقل هر ماژول، به‌تنهایی اثبات استقلال عملیاتی کامل نیست.

### وضعیت CI و سیاست Change-Based Testing

منطق CI فعلی با سیاست درخواستی هم‌راستاست:
- تغییر محدود به یک ماژول: تست‌های همان ماژول و Host/قراردادهای مستقیم آن اجرا می‌شوند.
- تغییرات مشترک، Host، workflow، مالکیت فایل یا دامنه نامشخص: انتخاب محافظه‌کارانه دامنه گسترده‌تر و Full Suite لینوکس/ویندوز.
- تغییرات حساس به Windows: تست‌های Windows مربوط اجرا می‌شوند.
- push به main: Full Test Suite اجرا می‌شود.
- Full project acceptance پس از تکمیل شرط استقلال ماژول‌ها فعال خواهد شد.

در PR #956، تغییر workflow و inventory مالکیت فایل باعث شد CI تمام ۱۷ ماژول را انتخاب کند؛ تست‌های مستقل آن‌ها به‌صورت موازی اجرا شدند و همگی موفق شدند. این انتخاب محافظه‌کارانه بود و پوشش تست را کاهش نداد.

پس از ادغام PR #956، اجرای مجدد CI روی main آغاز شده است. وضعیت اولیه runها در زمان ثبت این الحاقیه:
- Tests: [49742619814](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619814) — queued
- Independent Module Tests: [49742619735](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619735) — queued
- CodeQL: [49742619745](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619745) — در حال اجرا
- Dependency Audit: [49742619771](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619771) — در حال اجرا
- Storage Windows Isolated: [49742619781](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619781) — در حال اجرا
- Browser E2E: [49742619777](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49742619777) — در حال اجرا

این وضعیت اولیه است و باید پس از پایان runها به‌روزرسانی شود.

### موجودی قطعی ماژول‌ها

۱۷ ماژول موجود در مخزن:
`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

مقدار `standalone` در هر ۱۷ فایل `module.toml` در HEAD بررسی‌شده `false` است. این ماژول‌ها تست مستقل دارند و در PR #956 همگی تست‌های انتخاب‌شده را گذراندند؛ اما استقلال عملیاتی، نصب/اجرا/recovery مستقل و پذیرش نهایی آن‌ها هنوز اثبات نشده است.

### فهرست به‌روزشده انجام‌شده، درحال انجام و باقی‌مانده

**انجام‌شده و ادغام‌شده در main**
- Sandbox packaging و سرویس loopback و health endpoint در #953.
- اصلاح وابستگی‌ها و import boundary مربوط به Sandbox در #954.
- مستندات زنده و موجودی کارها/PRها/Issueها در #955.
- حذف وابستگی اجباری بلااستفاده از Storage core.
- اصلاح قرارداد Backup Scheduler برای manifest نسخه ۳ و چهار store.
- تست‌های regression برای manifest ناقص و تست clean-install مستقل Storage روی Windows.
- تست‌های مستقل ۱۷ ماژول، Full Suite لینوکس و ویندوز، CodeQL، Dependency Audit، Browser E2E و Module Isolation Audit در PR #956.

**درحال انجام**
- اجرای مجدد CI روی main پس از ادغام #956.
- انتقال گزینشی قابلیت‌های PRهای قدیمی به branchهای تازه مبتنی بر main؛ هیچ‌یک از PRهای چندماژولی قدیمی نباید یکجا merge/cherry-pick شوند.
- تکمیل استقلال عملیاتی ۱۷ ماژول و اثبات نصب، اجرا، lifecycle، recovery و قراردادهای نسخه‌دار.
- تکمیل lifecycle و deployment مستقل Task Runtime و آزمون چند worker/recovery.
- پذیرش عملیاتی Storage و تمرین واقعی backup/restore/rollback روی محیط آزمایشی.
- پذیرش providerهای LLM/Cloud و سنجش کیفیت با مدل و dataset ثابت.

**باقی‌مانده**
1. بازبینی امنیتی مستقل مرز شبکه Ollama در [Issue #52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) و رفع یافته‌های قابل بازتولید.
2. تکمیل gateهای محصول و UI در [Issue #290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290): RTL، keyboard، screen reader، contrast، responsive، browser E2E و ارزیابی انسانی.
3. تعیین تکلیف PRهای قدیمی [#914](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914)، [#918](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918)، [#919](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919)، [#920](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920)، [#921](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921)، [#922](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922)، [#923](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923) و [#925](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/925) با انتقال موردی و تست‌شده.
4. تکمیل migration ownership برای Knowledge/Learning/AI Learning و هر store که مالکیتش جابه‌جا می‌شود؛ تست create-from-zero، upgrade، fingerprint، FK/integrity، backup/restore و rollback.
5. تست چندپردازه‌ای و crash recovery در Task Runtime و Host adapters.
6. پذیرش واقعی Cloud Resources و Cloud Quota در برابر providerهای واقعی، credential failure، quota exhaustion و consent.
7. تکمیل lifecycle داده و browser/data recovery در AI Learning و Knowledge.
8. ارزیابی واقعی LLM با providerهای فعال، مدل‌های pin‌شده، dataset ثابت و معیارهای کیفیت/هزینه/latency.
9. پذیرش عملیاتی Sandbox و Autonomous Engineering روی محیط هدف، شامل crash/restart و rollback.
10. طراحی و پیاده‌سازی ماژول‌های مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در موجودی فعلی ۱۷ ماژول وجود ندارند.
11. اجرای Full project acceptance suite پس از اثبات استقلال ماژول‌ها و سپس release readiness.
12. بررسی workflow مستقل Autonomous Engineering که روی push به main با نتیجه failure و بدون job ثبت‌شده ظاهر شده است؛ این runها جزو checkهای موفق PR #956 نبودند و علت workflow-level آن هنوز تعیین نشده است.

**محدودیت‌های بازبینی:** هیچ دیتابیس واقعی کاربر در این تغییرات دستکاری نشده است. در PR #956 تغییر schema لازم نبود. وضعیت branch protection از طریق دسترسی فعلی GitHub integration قابل خواندن نبود؛ فعال‌بودن required checks و protection باید توسط مالک مخزن از تنظیمات GitHub تأیید شود.

**نتیجه:** دو PR مستندات و اصلاح Storage در main ادغام شده‌اند و تست‌های PR #956 موفق‌اند. پروژه همچنان در مرحله توسعه/تست است و آماده انتشار نهایی اعلام نمی‌شود.


---

## الحاقیه دوم: پیشرفت ادغام ماژول‌ها و سیاست عدم اجرای Full Suite در میانه کار — 2026-12-16

**مبنای این الحاقیه:** `main` در commit `5c7995651c0f0598602cf693921134fd7e971382`.

### تغییرات جدید ادغام‌شده

| PR | تغییر | نتیجه |
|---|---|---|
| [#958](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/958) | اصلاح CI برای به تعویق انداختن Full Test Suite تا تکمیل ادغام ماژول‌ها | ادغام‌شده؛ commit `27175ba77e628959ab78cf207800ea9bf251413d` |
| [#959](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/959) | اصلاح بسته‌بندی Cloud Resources و mapping همه زیرپکیج‌ها؛ بررسی وجود API بدون بارگذاری FastAPI در نصب هسته | ادغام‌شده؛ commit `00a37523d001e01d587715b34a339a0b771686cb` |
| [#960](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/960) | انتقال وابستگی `httpx2` از extra اجرایی HTTP به extra تست Cloud Quota؛ حفظ وابستگی لازم TestClient | ادغام‌شده؛ commit `5c7995651c0f0598602cf693921134fd7e971382` |

در PR #960 اجرای اولیه تست‌ها شکست خورد، چون Starlette در نسخه فعلی پروژه صریحاً وجود بسته `httpx2` را برای TestClient لازم می‌داند. بر اساس همان خطای واقعی، وابستگی در extra تست و فایل requirements حفظ شد و فقط از extra اجرایی HTTP حذف شد. اجرای مجدد تست‌های Cloud Quota در Linux و Windows موفق شد. این تجربه نشان می‌دهد وابستگی‌ها باید بر اساس import و خروجی واقعی تست تعیین شوند، نه بر اساس نام بسته یا حدس.

### سیاست CI پس از PR #958

- در pushهای میانی و PRهای توسعه، Full Test Suite لینوکس و ویندوز اجرا نمی‌شود.
- تغییر تک‌ماژولی: تست‌های همان ماژول و Host/قراردادهای مستقیم آن اجرا می‌شوند.
- تغییرات مشترک، workflow، دیتابیس یا مسیرهای نامشخص: انتخاب محافظه‌کارانه همه ماژول‌های متأثر؛ برای تغییر workflowهای تست، ماتریس همه ۱۷ ماژول اجرا می‌شود.
- تست‌های Windows فقط برای مسیرهای حساس به Windows و تغییرات مرتبط اجرا می‌شوند.
- CodeQL، Dependency Audit، Module Isolation Audit و Browser E2E طبق triggerهای تعریف‌شده همچنان اجرا می‌شوند.
- Full project acceptance در workflow مستقل فقط وقتی اجرا می‌شود که شرط آمادگی استقلال تمام ماژول‌ها برقرار شده باشد. این شرط در وضعیت فعلی برقرار نیست.

**شاهد مستقیم:** در PR #958، تست‌های مستقل هر ۱۷ ماژول و Host compositionهای انتخاب‌شده موفق شدند؛ Full project acceptance به‌درستی skipped شد. در PRهای #959 و #960 نیز تست‌های کامل پروژه اجرا نشدند و تست‌های هدفمند ماژول‌های Cloud Resources و Cloud Quota موفق شدند.

### شواهد PRهای اخیر

- PR #958:
  - Tests و CodeQL و Dependency Audit موفق.
  - تست‌های مستقل ۱۷ ماژول موفق.
  - Full Test Suite ویندوز skipped؛ Full project acceptance skipped.
  - انتخاب CI برای تغییرات workflow با `full=false` و اجرای ماتریس ماژول‌ها تأیید شد.
- PR #959:
  - Cloud Resources isolated tests، Host schema registry tests، Module Isolation Audit، Browser E2E، CodeQL، Dependency Audit و تست‌های common موفق.
  - Full Linux/Windows suite اجرا نشد.
- PR #960:
  - Cloud Quota clean-install و تست‌های مستقل در Linux و Windows موفق.
  - Cloud Quota module matrix، Host schema registry، Module Isolation Audit، Browser E2E، CodeQL، Dependency Audit و تست‌های common موفق.
  - Full Linux/Windows suite اجرا نشد.

### وضعیت اجرای CI روی main جدید

پس از ادغام #960، runهای زیر در زمان ثبت این الحاقیه در حال اجرا بودند:
- Tests: [49745535653](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49745535653) — تست‌های common؛ Full Test Suite ویندوز skipped و Windows Storage regressions نیز skipped.
- Independent Module Tests: [49745535445](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49745535445).
- CodeQL: [49745535534](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49745535534).
- Dependency Audit: [49745535572](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49745535572).
- Browser E2E: [49745535471](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49745535471).

این runها باید پس از پایان بررسی شوند؛ وضعیت درحال اجرا، موفقیت تلقی نمی‌شود.

### وضعیت PRهای قدیمی و ادغام‌نشده

PRهای زیر هنوز به شاخه قدیمی `refactor/independent-module-layout` یا شاخه‌های وابسته متصل‌اند و به‌علت دامنه چندماژولی/تعارض با main نباید یکجا ادغام یا cherry-pick شوند:
- [#914 Storage](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914)
- [#918 Sandbox](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918)
- [#919 Cloud Resources](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919)
- [#920 Cloud Quota](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920)
- [#921 Knowledge](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921)
- [#922 Learning](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922)
- [#923 AI Learning](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923)
- [#925 Host Integration](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/925)

تغییرات مفید باید به PRهای کوچک و مبتنی بر main منتقل شوند. بخشی از قابلیت‌های Sandbox قبلاً با #953/#954 و اصلاحات جدید Cloud Resources/Cloud Quota با #959/#960 پوشش داده شده‌اند؛ باقی‌مانده هر PR قدیمی باید با مقایسه فایل‌به‌فایل تعیین تکلیف شود.

### فهرست باقی‌مانده‌ها با اولویت اجرایی

1. **Cloud Resources و Cloud Quota:** بازبینی consumerها و قراردادهای HTTP، خطاهای provider، consent و تست‌های مستقل باقی‌مانده؛ اصلاحات بسته‌بندی اخیر ادغام شده‌اند، اما این به معنی پذیرش عملیاتی کامل نیست.
2. **Storage:** بازبینی موردی PR #914؛ تکمیل تست backup/restore واقعی، migration ownership و recovery؛ بررسی همه storeهای تحت پوشش manifest.
3. **Knowledge، Learning و AI Learning:** انتقال تدریجی تغییرات PRهای #921 تا #923؛ تست migration از دیتابیس خالی، upgrade از schema قبلی، FK/integrity، checksum/fingerprint، rollback و حفظ داده.
4. **Task Runtime و Host:** تست lifecycle چند worker، lease expiry، retry، cancellation، crash recovery و مرزهای ارتباطی.
5. **LLM Runtime و providerها:** ارزیابی با providerهای واقعی، مدل‌های pin‌شده، dataset ثابت، معیارهای کیفیت/هزینه/latency و خطاهای قطع سرویس.
6. **Sandbox و Autonomous Engineering:** بررسی امنیت sandbox و مرز شبکه Ollama در [Issue #52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)، تست restart و rollback و runner واقعی.
7. **محصول و UI:** تکمیل gateهای [Issue #290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)، شامل RTL، دسترس‌پذیری، responsive و پذیرش انسانی.
8. **ماژول‌های غایب از inventory فعلی:** طراحی و پیاده‌سازی مستقل Math، Language/NLP، Vision و Audio؛ این‌ها در ۱۷ ماژول فعلی وجود ندارند.
9. **پذیرش نهایی:** فقط پس از ادغام و تثبیت همه ماژول‌ها، فعال‌کردن Full project acceptance، اجرای Full Test Suite کامل و ارزیابی release readiness.

### محدودیت و وضعیت نهایی

- هر ۱۷ ماژول تست‌های مستقل دارند، اما مقدار `standalone` همچنان `false` است؛ استقلال عملیاتی کامل تأیید نشده است.
- Full Test Suite عمداً در میانه ادغام اجرا نمی‌شود؛ این تعویق با اجرای ماتریس تست ماژول‌ها، تست قراردادها، کنترل‌های امنیتی و تست‌های Windows مرتبط جایگزین شده و پوشش هدفمند را حذف نمی‌کند.
- workflow با نام `autonomous-codex-engineering.yml` در pushهای branchهای غیر-main چند بار با conclusion برابر failure و بدون job ثبت‌شده ظاهر شده است. این failure از تست‌های PRهای کد جداست و علت آن هنوز ریشه‌یابی نشده؛ نباید آن را موفق یا بی‌اهمیت فرض کرد.
- پروژه هنوز آماده انتشار نهایی نیست.


---

## الحاقیه سوم: وضعیت پس از ادغام Storage — 2026-12-16

**این الحاقیه جدیدترین snapshot قابل اتکا است و موارد متناقض در الحاقیه‌های قبلی را به‌روزرسانی می‌کند.**

- HEAD مبنا: `5e9585fff0c799f53be9a6f1a2cf792efc34501b`.
- PR [#961](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/961) مستندات وضعیت و سیاست تعویق Full Suite در main ادغام شده است.
- PR [#962](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/962) با commit `5e9585fff0c799f53be9a6f1a2cf792efc34501b` ادغام شد. تست clean-install مربوط به Storage اکنون قرارداد backup چهار store شامل `settings`، `learning`، `cloud_resources` و `task_runtime` و manifest نسخه ۳ را بررسی می‌کند.

### شواهد exact-head برای PR #962

روی SHA دقیق `b5a8a67fb8d6c469041891a98295fbeaddef233e`:
- Storage isolated Linux: موفق.
- Storage isolated Windows: موفق.
- Independent Module Tests: موفق.
- Module Isolation Audit: موفق.
- Tests workflow: موفق.
- Browser E2E: موفق.
- CodeQL: موفق.
- Dependency Audit: موفق.
- Autonomous Engineering workflow: failure با فهرست خالی jobs؛ این مورد از تست‌های Storage مستقل است و هنوز علت آن اثبات نشده است.

هیچ Full Test Suite پروژه اجرا نشد.

### وضعیت CI روی main پس از ادغام #962

در لحظه ثبت این الحاقیه، workflowهای زیر روی SHA بالا در حال اجرا بودند و هنوز نتیجه نهایی نداشتند: Independent Module Tests، Dependency Audit، tests، CodeQL، Browser E2E و Storage Windows Isolated. بنابراین نتیجه exact-head مربوط به PR #962 موفق است، اما نتیجه اجرای مجدد روی main در این snapshot هنوز نهایی نیست. اجرای Autonomous Engineering روی main با failure و بدون job ثبت شده است.

### وضعیت استقلال ماژول‌ها

موجودی ۱۷ ماژول همچنان ثابت است:
`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

مقدار `standalone=false` در هر ۱۷ فایل `module.toml` روی main مجدداً خوانده شد. بنابراین هیچ‌یک هنوز به‌عنوان ماژول مستقلِ پذیرفته‌شده اعلام نمی‌شود؛ موفقیت تست‌های ایزوله یا clean-install به‌تنهایی معیار پذیرش عملیاتی نیست.

### بازبینی PRهای قدیمی

PRهای #914، #918، #919، #920، #921، #922، #923 و #925 هنوز باز و مبتنی بر شاخه قدیمی/واگرا هستند. فهرست فایل‌های تغییرکرده نشان می‌دهد این PRها صرفاً تغییر یک ماژول نیستند: تقریباً همه به‌طور هم‌زمان `app/db.py`، Host adapters، module/schema registry، Task Runtime، Storage migrations، ownership audit و تست‌های سراسری را تغییر می‌دهند. PRهای #921 و #922 نیز مجموعه بزرگی از فایل‌های مشترک یکسان دارند؛ #923 هم بخش بزرگی از همان سطح مشترک را تغییر می‌دهد.

**تصمیم مهندسی:** هیچ‌یک از این PRها نباید کامل merge یا cherry-pick شود. برای هرکدام باید تغییرات منحصربه‌فرد در فایل‌های مالک همان ماژول استخراج شود؛ تغییرات مشترک Host، DB، registry، migration و ownership باید در PRهای جداگانه با قرارداد روشن و تست همه مصرف‌کنندگان منتقل شوند. تا زمان این بررسی، وضعیت آن‌ها «در انتظار انتقال گزینشی»، نه «آماده ادغام» است. PR #918 بخشی از هدف بسته‌بندی Sandbox را با #953/#954 پوشش داده و PRهای #919/#920 بخشی از بسته‌بندی/وابستگی را با #959/#960 پوشش داده‌اند؛ این به معنی superseded کامل تمام diffهای آن‌ها نیست.

### فهرست قطعی کارها

**انجام‌شده و ادغام‌شده**
1. سیاست Change-Based Testing و به‌تعویق‌انداختن Full Suite در میانه ادغام (#951 و #958 و مستندات #961).
2. Sandbox: حذف وابستگی‌های اجباری نامرتبط، entrypoint و health API مستقل/اختیاری و اصلاح packaging (#953/#954).
3. Cloud Resources: اصلاح package-dir و clean-install coverage (#959).
4. Cloud Quota: تفکیک dependencyهای runtime و test، با حفظ وابستگی لازم TestClient (#960).
5. Storage: قرارداد backup چهار store و تست clean-install مطابق manifest v3 (#962).
6. اجرای موفق تست‌های هدفمند exact-head برای PRهای فوق طبق شواهد ثبت‌شده در این سند.

**در حال انجام / نیازمند تعیین تکلیف**
1. بررسی CI پس از merge روی main و پیگیری workflow Autonomous Engineering که failure بدون job ثبت می‌کند.
2. انتقال گزینشی قابلیت‌های باقی‌مانده PRهای #914 و #918–#923 و بازسازی تغییرات #925 روی شاخه‌های جدید از main.
3. تکمیل استقلال واقعی ماژول‌ها: بسته‌بندی، import boundary، مالکیت schema و داده، API قرارداددار، lifecycle، recovery، telemetry و پذیرش Linux/Windows.
4. تکمیل Host/Task Runtime: lease expiry، retry، cancellation، fencing، crash recovery، چند worker و shutdown.
5. تکمیل migration و schema contracts برای Knowledge/Learning/AI Learning؛ تست create-from-empty، upgrade، fingerprint/checksum، FK/integrity، backup/restore و rollback.
6. تکمیل provider failure/consent و آزمون providerهای واقعی Cloud و LLM با مدل و dataset ثابت و معیارهای کیفیت/هزینه/latency.
7. پذیرش عملیاتی Sandbox و Autonomous Engineering، از جمله مرز شبکه Ollama، runner، restart و rollback.

**باقی‌مانده محصول و معماری**
1. بازبینی امنیتی مستقل Ollama و رفع یافته‌ها — [Issue #52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52).
2. تکمیل معیارهای پذیرش محصول/UI — [Issue #290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290): RTL فارسی، accessibility، keyboard/screen reader، responsive، مرورگرها و ارزیابی انسانی.
3. طراحی/پیاده‌سازی دامنه‌های مستقل Math، Language/NLP، Vision و Audio؛ این‌ها در موجودی فعلی ۱۷ ماژول نیستند.
4. پذیرش واقعی روی میزبان هدف و بررسی تنظیمات، سرویس‌ها، runner، broker، backup/restore و اتصال providerها.
5. فقط پس از تکمیل ادغام همه ماژول‌ها: Full project acceptance، Full Test Suite لینوکس/ویندوز و release readiness.

### سیاست تست در ادامه

- تغییر یک ماژول: تست همان ماژول و وابستگی مستقیم.
- تغییر Host/قرارداد مشترک: تست تمام مصرف‌کنندگان و contract tests مربوط.
- تغییر DB: migration، schema compatibility، integrity، upgrade و rollback روی DB موقت.
- تغییر امنیتی: تست امنیتی مرتبط، CodeQL و Dependency Audit.
- Full Test Suite در میانه ادغام اجرا نمی‌شود. این محدودیت به معنی حذف تست‌های هدفمند نیست.

**نتیجه وضعیت:** پروژه فعالانه در حال توسعه و ادغام است؛ تعدادی اصلاحات زیرساختی با تست‌های هدفمند موفق وارد main شده‌اند، اما هنوز هیچ‌یک از ۱۷ ماژول معیار standalone را پاس نکرده و محصول آماده انتشار نهایی نیست.


---

## الحاقیه نهایی — 2026-12-16، پس از PR #985

آخرین تغییرات پس از الحاقیه PR #981 در سند مستقل [الحاقیه وضعیت پس از PR #985](PROJECT_COMPLETION_STATUS_ADDENDUM_2026-12-16_PR985.fa.md) ثبت شده‌اند. این الحاقیه وضعیت ۱۷ ماژول، کارهای انجام‌شده/درحال انجام/باقی‌مانده، هشت PR باز و واگرا، شواهد CI، سیاست Change-Based Testing و ترتیب اجرای بعدی را به‌روزرسانی می‌کند.

- PR #983: تکمیل انتخاب تست وابستگی‌های مستقیم؛ ادغام‌شده.
- PR #985: supervisor درون-process برای worker threadهای Task Runtime؛ ادغام‌شده. CI هدفمند شامل Independent Module Tests، Task Runtime Standalone، Module Isolation Audit، CodeQL، Dependency Audit، Browser E2E و Tests موفق شد.
- هر ۱۷ manifest همچنان `standalone = false` است؛ استقلال عملیاتی هیچ ماژولی هنوز تأیید نهایی نشده است.
- PRهای #914 و #918–#923 و #925 هنوز به شاخه قدیمی `refactor/independent-module-layout` متصل‌اند و باید گزینشی و بر پایه main جدید بازسازی شوند.
- Full Test Suite و Full Project Acceptance در میانه تفکیک اجرا نشده‌اند و تا ادغام همه ماژول‌ها در main به تعویق می‌مانند.


---

## آخرین وضعیت — پس از PR #988 (2026-12-16)

الحاقیهٔ اجرایی به‌روز در [گزارش تکمیلی پس از PRهای #986 تا #988](PROJECT_COMPLETION_STATUS_ADDENDUM_2026-12-16_PR985.fa.md)، بخش ۱۰ ثبت شده است.

- PR #986: مستندسازی وضعیت پروژه در main.
- PR #987: تست AST مرز Import برای Storage؛ ادغام‌شده.
- PR #988: clean-install مستقل Cloud Resources در Linux و Windows، تست‌های ماژول و core بدون optional dependencies؛ ادغام‌شده.
- تست‌های هدفمند، ماتریس مستقل ۱۷ ماژول، Host composition، Windows regressions، CodeQL، Dependency Audit، Module Isolation Audit و Dashboard Smoke برای PR #988 موفق شدند.
- Cloud Resources و Storage هنوز standalone = false هستند؛ سبز بودن تست‌های مستقل به‌تنهایی به معنی پذیرش عملیاتی نیست.
- هر ۱۷ ماژول هنوز standalone = false هستند. پذیرش مستقل همهٔ ماژول‌ها، مالکیت کامل schema/migration و lifecycle، تکمیل Host consumer contracts، امنیت و پذیرش UI همچنان باقی است.
- PRهای قدیمی #914 و #918–#923 و #925 هنوز بر پایهٔ شاخهٔ واگرا هستند و فقط باید به‌صورت گزینشی روی main جدید بازسازی شوند.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند و تا استقلال کامل همهٔ ماژول‌ها و ادغام آن‌ها در main اجرا نخواهند شد.



---

## آخرین وضعیت — پس از PRهای #989 و #990 (2026-12-16)

- PR #989 مستندات وضعیت پس از #988 را در main به‌روز کرد.
- PR #990 با commit `5fce6c5464c771f23e0b8e45f56cda9c869689dc` ادغام شد: تست regression برای اولویت origin صریح در `discover_task_handlers` و اجرای تست‌های Host startup و versioned HTTP integration در CI.
- شواهد exact-head PR #990: Tests، ماتریس Independent Module Tests برای هر ۱۷ ماژول، Module Isolation Audit، CodeQL و Dependency Audit همگی موفق.
- PR #925 به‌عنوان superseded بسته شد؛ اصلاح اصلی آن در main موجود بود و تست regression در #990 اضافه شد. این PR merged نیست و سایر تغییرات branch آن ادغام‌شده محسوب نمی‌شوند.
- در بررسی مجدد تمام ۱۷ manifest، مقدار `standalone = false` باقی است؛ بنابراین استقلال عملیاتی هیچ ماژولی تأیید نهایی نشده است.
- PRهای #914، #918، #919، #920، #921، #922 و #923 همچنان باز و مبتنی بر شاخه قدیمی هستند؛ فقط delta منحصربه‌فرد هر ماژول باید از main بازسازی شود.
- Issue #769 نیز باز است و کارهای امنیت URL، حفظ شواهد Learning، lease fencing، ACL/Runner، context و API inventory را پیگیری می‌کند.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند و تا استقلال کامل همه ماژول‌ها و ادغام آن‌ها در main اجرا نخواهند شد.

جزئیات کامل inventory، شواهد، و فهرست باقی‌مانده‌ها در [الحاقیه وضعیت پس از PR #990](PROJECT_COMPLETION_STATUS_ADDENDUM_2026-12-16_PR985.fa.md) ثبت شده است.


---

## آخرین وضعیت پروژه — 2026-12-19، پس از PR #1002

گزارش جزئیات و جدول ۱۷ ماژول در [الحاقیه وضعیت پس از PRهای #992 تا #1002](PROJECT_COMPLETION_STATUS_ADDENDUM_2026-12-16_PR985.fa.md#الحاقیه-۱۲-وضعیت-اجرایی-پس-از-prهای-992-تا-1002-2026-12-19) ثبت شده است.

- PRهای #992 تا #995، #997 و #1000 تا #1002 ادغام شده‌اند: Sandbox، Storage، Knowledge، Learning، AI Learning، Task Runtime، Cloud Quota و Experience دروازه‌های بسته‌بندی/clean-install یا تست‌های استقلالی خود را تقویت کرده‌اند.
- PR #1002 در 2026-12-19 با commit `2892b7b1fe8ad374a7ac36e4a1ec4fc0d39f079e` ادغام شد.
- در snapshot فعلی ۱۷ ماژول وجود دارد، اما همه ۱۷ manifest همچنان `standalone = false` هستند؛ بنابراین استقلال عملیاتی کامل هنوز تأیید نشده است.
- در زمان ثبت این وضعیت، PR بازی وجود نداشت.
- Full Test Suite و Full Project Acceptance در تغییرات اخیر اجرا نشده‌اند و تا استقلال کامل همه ماژول‌ها و ادغام آن‌ها در `main` deferred می‌مانند.
- کارهای باقی‌مانده شامل clean-install و مرزهای مستقل برای ماژول‌های باقی‌مانده، تکمیل Host contracts، migration/rollback، process-level Task Runtime، امنیت، UI و پذیرش عملیاتی است.

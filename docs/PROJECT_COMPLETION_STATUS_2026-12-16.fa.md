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

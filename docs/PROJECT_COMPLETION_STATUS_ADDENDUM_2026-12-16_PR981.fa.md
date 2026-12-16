# وضعیت جامع پروژه Personal AI Assistant — بازبینی پس از PR #981

تاریخ بازبینی: 2026-12-16  
شاخه مبنا: `main`  
SHA مبنا: `40576cd3f9b36bd0357c1f2c3dc4f70e5e08bfc4`

> این سند وضعیت واقعی کد و شواهد CI را از «استقلال ماژول»، «تکمیل قابلیت» و «پذیرش عملیاتی» جدا می‌کند. سبز بودن تست یک ماژول به معنی تکمیل کل پروژه نیست.

## 1. سیاست تست و محدودیت اجرایی

Full Test Suite و Full Project Acceptance تا زمانی که همه ماژول‌های موجود به معیار استقلال برسند و تغییرات آن‌ها در `main` ادغام شوند، اجرا نمی‌شوند.

| نوع تغییر | تست الزامی در همان مرحله |
|---|---|
| تغییر یک ماژول | تست ایزوله همان ماژول، clean-install و وابستگی‌های مستقیم |
| تغییر چند ماژول یا قرارداد مشترک | تست ماژول‌های متأثر، قراردادهای HTTP و Host composition |
| تغییر دیتابیس یا migration | fresh install، upgrade، checksum/fingerprint، integrity، FK، backup/restore و rollback مرتبط |
| تغییر امنیتی | تست امنیتی مسیر تغییر، CodeQL و Dependency Audit |
| تغییر CI یا انتخاب‌گر تست | تست انتخاب‌گر، مسیرهای انتخاب‌شده و ماتریس تست مستقل؛ بدون Full Suite |
| پذیرش نهایی پس از استقلال و ادغام همه ماژول‌ها | Full Test Suite لینوکس و ویندوز، سپس Full Project Acceptance |

تست‌های مستقل قابل اجرا به‌صورت موازی هستند. هیچ تستی حذف یا غیرفعال نمی‌شود؛ Full Suite فقط تا gate نهایی به تعویق افتاده است.

## 2. تغییر جدید ادغام‌شده در این بازبینی

### PR #981 — اصلاح مالکیت lifecycle در مستندات Task Runtime

- PR با موفقیت در `main` ادغام شد.
- Merge commit: `40576cd3f9b36bd0357c1f2c3dc4f70e5e08bfc4`.
- README و manifest مربوط به Task Runtime با انتقال lifecycleهای نگهداری به ماژول‌های مالک هماهنگ شدند.
- `remaining_host_maintenance_callbacks` اکنون خالی است.
- فایل مالکیت `scripts/module_migration/file_ownership.json` برای وضعیت‌نامه PR #979 اصلاح شد؛ Module Isolation Audit دیگر فایل ردیابی‌نشده گزارش نمی‌کند.
- CI روی head دقیق PR #981 با SHA `ced2a963df5a3a62950d4e56e3d94e477e3c6c0c` موفق شد:
  - Module Isolation Audit: موفق
  - Dependency Audit: موفق
  - Task Runtime Standalone: موفق
  - Independent Module Tests: موفق
  - Browser E2E: موفق
  - CodeQL Security Analysis: موفق
  - Tests (تست‌های انتخاب‌شده): موفق
- Full Test Suite اجرا نشد و job مربوط به Full Test Suite در این workflow اجرا نشده/skip ماند.

## 3. وضعیت کلان معماری

### انجام‌شده و موجود در main

- Host مرکزی مبتنی بر FastAPI و ۱۷ ماژول دامنه‌ای.
- انتخاب تست مبتنی بر دامنه تغییر (Change-Based Testing) در CI.
- Task Runtime دارای SQLite خصوصی، migration، صف پایدار، event history، lease/fencing، checkpoint، API نسخه‌دار و workerهای مبتنی بر endpointهای HTTP.
- launcher مستقل برای external worker در Task Runtime.
- انتقال lifecycle نگهداری دوره‌ای به مالکیت ماژول‌های Learning، Knowledge، AI Learning و Sandbox.
- قرارداد backup نسخه ۳ با چهار store و اعتبارسنجی manifest.
- تست‌های مستقل ماژول‌ها، بررسی مرز معماری، تست‌های Host composition، Browser E2E، CodeQL و Dependency Audit.
- lifecycle پاک‌سازی پایدار Autonomous Engineering از طریق Task Runtime در PR #952.
- اصلاحات بسته‌بندی/خروجی و Windows install برای Self Improvement، Quality و Task Runtime در PRهای ادغام‌شده قبلی.

### در حال انجام

- تفکیک واقعی ماژول‌های موجود از Host و حذف importهای transitional.
- تکمیل مالکیت داده و migration برای Learning، Knowledge، AI Learning و Self Improvement.
- تکمیل Task Runtime به‌عنوان فرایند مستقل؛ external worker launcher موجود است اما supervisor، health monitoring و restart policy تولیدی هنوز پذیرفته نشده‌اند.
- تثبیت قراردادهای بین‌ماژولی شامل authentication، timeout، retry، idempotency و error mapping.
- استخراج تغییرات مفید PRهای قدیمی و انتقال آن‌ها به PRهای محدود و تازه مبتنی بر main.
- تکمیل تست‌های failure/restart و پذیرش Linux/Windows برای هر ماژول.

### باقی‌مانده معماری

- هیچ‌یک از ۱۷ ماژول هنوز با معیارهای نهایی به‌عنوان مستقل پذیرفته نشده‌اند؛ تمام manifestها باید `standalone = false` بمانند.
- حذف وابستگی‌های مستقیم و transitional به Host و sibling modules.
- مالکیت مستقل تنظیمات، دیتابیس، migration، lifecycle و entrypoint برای هر ماژول.
- تکمیل orchestration core مستقل؛ در معماری فعلی Host همچنان composition root است.
- ماژول‌های Math، Language/NLP، Vision و Audio در موجودی فعلی ۱۷ ماژول وجود ندارند و باید جداگانه طراحی شوند؛ نباید آن‌ها را قابلیت تکمیل‌شده تلقی کرد.

## 4. وضعیت ۱۷ ماژول موجود

| ماژول | قابلیت موجود | کار باقی‌مانده |
|---|---|---|
| `ai_learning` | مدیریت دوره/درس، مرورگر، ذخیره‌سازی خصوصی و lifecycle بازیابی | clean-install کامل، استقلال Linux/Windows، قراردادهای integration و پذیرش مرورگر |
| `autonomous_engineering` | عامل مهندسی، Git/Codex، صف، checkpoint، کنترل و داشبورد | پذیرش Runner/Broker/Ollama/Codex واقعی و crash/restart؛ تشخیص workflowهای failure بدون job |
| `chat` | API گفتگو، تاریخچه، feedback و اتصال یادگیری | پذیرش end-to-end و قراردادهای مصرف‌کننده |
| `cloud_quota` | گردآوری read-only سهمیه و provider adapters | انتقال گزینشی کد معتبر، failure modes و پذیرش providerهای واقعی |
| `cloud_resources` | کشف/ارزیابی منابع و برنامه‌ریزی مبتنی بر شواهد | انتقال گزینشی، migration و پذیرش providerها |
| `experience` | حافظه تجربه، retrieval، feedback و ارزیابی منبع | consent، مالکیت داده و integration |
| `knowledge` | منابع و قطعات دانش، FTS5، ارزیابی ادعا و شواهد | تکمیل انتقال داده، migration و پذیرش مستقل |
| `learning` | curriculum، lesson، مرور و ارزیابی | migration/انتقال داده، reviewer contract و پذیرش مستقل |
| `llm_runtime` | adapter مدل، کنترل منابع/context و telemetry | آزمون provider واقعی و benchmark با model digest ثابت |
| `platform_adapters` | قابلیت سیستم، سخت‌افزار و diagnostics | اعتبارسنجی روی میزبان واقعی Linux/Windows |
| `programming` | قرارداد taskهای برنامه‌نویسی و اتصال runtime | پذیرش end-to-end ابزارها و runtime واقعی |
| `quality` | dataset، diagnostics، benchmark، API/CLI و worksheet داوری | پذیرش مستقل و داوری انسانی benchmark زنده |
| `research` | کشف منبع HTTPS، کنترل SSRF/DNS، برنامه‌ریزی و task | آزمون امنیت شبکه و پذیرش provider واقعی |
| `sandbox` | اجرای محدود، consent، timeout، audit و cleanup lifecycle | clean-install کامل، supervisor و crash/recovery عملیاتی |
| `self_improvement` | proposal ledger و lifecycle تغییرات کنترل‌شده | integration و پذیرش end-to-end |
| `storage` | migration، backup/restore، integrity و manifest چهار-store | restore واقعی، recovery و انتقال انتخابی تغییرات قدیمی |
| `task_runtime` | صف خصوصی، API، worker، external launcher، lease و checkpoint | supervisor، health/restart، recovery چندفرایندی و حذف bootstrap اجرایی باقیمانده از Host |

### معیار پذیرش مستقل هر ماژول

1. نصب تمیز خارج از checkout.
2. import و اجرای entrypoint بدون import از Host یا sibling module.
3. مالکیت روشن تنظیمات، دیتابیس، migration و lifecycle.
4. ارتباط بین‌ماژولی فقط از قرارداد نسخه‌دار با authentication، timeout و error mapping.
5. unit، integration، contract، failure/restart و packaging tests.
6. مستندات نصب، اجرا، ارتقا، backup و restore.
7. پذیرش Linux و Windows در دامنه سیستم‌عامل‌های پشتیبانی‌شده.

تا عبور از تمام معیارها، `standalone = false` باقی می‌ماند.

## 5. PRهای باز و تصمیم ادغام

PRهای زیر همچنان باز هستند و نباید به‌صورت مستقیم merge شوند؛ شاخه‌های آن‌ها از پایه قدیمی و واگرا منشعب شده‌اند:

| PR | موضوع | اقدام لازم |
|---|---|---|
| #914 | Storage independence | استخراج patchهای مختص Storage، بازبینی backup/restore و تست migration |
| #918 | Sandbox independence | مقایسه با قابلیت‌های ادغام‌شده؛ انتقال فقط تغییرات جدید و غیرتکراری |
| #919 | Cloud Resources independence | استخراج تغییرات مختص ماژول و تست provider/contract |
| #920 | Cloud Quota independence | استخراج تغییرات مختص ماژول و تست failure modes |
| #921 | Knowledge independence | انتقال کنترل‌شده، حل مالکیت schema و تست انتقال داده |
| #922 | Learning independence | انتقال کنترل‌شده، حل migration و تست حفظ داده |
| #923 | AI Learning independence | انتقال کنترل‌شده و بازآزمایی clean-install و lifecycle |
| #925 | Host/module handler integration | بررسی فقط تغییرات باقی‌مانده؛ از ادغام diff گسترده و مشترک خودداری شود |

هر PR جدید باید از main جاری ساخته شود و فقط یک دامنه مشخص را تغییر دهد. تغییرات Host، registry، migration، DB و چند ماژول در یک PR بزرگ ادغام نشوند.

## 6. دیتابیس و migration

- دیتابیس‌های ماژول‌ها باید مالکیت مستقل و مسیر تنظیم‌شده داشته باشند.
- برای هر schema change، migration نسخه‌دار، تست fresh install، upgrade از نسخه قبل، checksum/fingerprint، FK/integrity، backup/restore و rollback لازم است.
- انتقال legacy باید non-destructive باشد و برابری داده‌ها را اثبات کند.
- خالی بودن دیتابیس محیط توسعه، مجوز reset کردن دیتابیس‌های دیگر یا حذف guardهای migration نیست.
- در PR #981 هیچ کد اجرایی یا schema دیتابیس تغییر نکرد.

## 7. امنیت، کیفیت محصول و پذیرش عملیاتی

### باقی‌مانده امنیت
- Issue #52: بازبینی مستقل مرز شبکه Ollama، loopback، DNS، proxy، redirect، fetch عمومی، sandbox، task submission و افشای secrets.
- triage هشدارهای CodeQL؛ موفقیت اجرای CodeQL به معنی صفر بودن هشدارها نیست.
- بررسی علت workflowهای Autonomous Engineering که failure با صفر job ثبت‌شده گزارش می‌کنند.

### باقی‌مانده محصول
- Issue #290: پذیرش UI فارسی/RTL، دسترس‌پذیری، keyboard/screen reader، responsive و workflow parity.
- benchmark زنده فارسی/انگلیسی با model digest و تنظیمات ثابت، retrieval/provenance و human adjudication.
- پذیرش کیفیت پاسخ، منبع‌دهی، عدم جعل منبع و رفتار fail-closed.

### باقی‌مانده عملیات
- اجرای واقعی روی میزبان Linux/Windows.
- startup، load/soak، crash/restart، اجرای چند worker، lease expiry، cancellation، shutdown و بازیابی.
- backup/restore/rollback واقعی.
- بررسی Ollama، GitHub CLI، Runner، Broker، مجوزها و تنظیمات سیستم‌عامل.

## 8. ترتیب اجرای بعدی

1. تکمیل و پذیرش Task Runtime process lifecycle، supervisor و health/restart با تست‌های هدفمند.
2. حل schema ownership و migrationهای Learning، Knowledge و Self Improvement با تست‌های DB مرتبط.
3. انتقال گزینشی PRهای #914 و #918–#923 و #925؛ هر بار یک ماژول.
4. تکمیل clean-install، import boundary، API contract و failure/restart برای هر ماژول.
5. تکمیل گیت‌های امنیت، UI، benchmark انسانی و پذیرش target-host.
6. بررسی همه manifestها و تغییر `standalone` فقط برای ماژول‌هایی که تمام معیارها را اثبات کرده‌اند.
7. پس از ادغام تفکیک همه ماژول‌ها در main، اجرای Full Test Suite لینوکس/ویندوز و سپس Full Project Acceptance.

## 9. نتیجه بازبینی

PR #981 ادغام شده و بررسی‌های هدفمند همان تغییر موفق بوده‌اند. ساختار تست مبتنی بر دامنه تغییر حفظ شده است. با این حال، پروژه هنوز در مرحله تفکیک و پذیرش است: ۱۷ ماژول وجود دارد اما هیچ‌کدام هنوز طبق معیار نهایی standalone پذیرفته نشده‌اند؛ پذیرش عملیاتی، امنیت مستقل، UI و benchmark انسانی نیز باز هستند.

این گزارش وضعیت مخزن و شواهد GitHub را ثبت می‌کند؛ اجرای موفق روی رایانه یا سرویس‌های واقعی کاربر را اثبات نمی‌کند.

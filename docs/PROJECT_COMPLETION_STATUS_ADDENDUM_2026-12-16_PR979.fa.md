# وضعیت اجرایی پروژه Personal AI Assistant — 2026-12-16

> این snapshot پس از ادغام PR #979 تهیه شده است. وجود کد یا موفقیت تست مستقل به‌تنهایی به معنی استقلال عملیاتی یا تکمیل محصول نیست.

## مبنای بازبینی
- شاخه: `main`
- SHA: `a515ca31fe87c8ed49995879a5ce182eb6d3c366`
- PR #979 با عنوان `refactor(ai-learning): move recovery lifecycle into AI Learning` ادغام شد.
- Exact head تأییدشده PR: `5ddca500142ac37c82d24f0171c97844611fd138`
- ۱۷ ماژول دامنه‌ای در مخزن وجود دارد.
- هر ۱۷ فایل `module.toml` روی همین main مقدار `standalone = false` دارند.
- هیچ دیتابیس کاربر یا محیط عملیاتی متصل یا تغییر داده نشد.

## سیاست تست
Full Test Suite و Full Project Acceptance Suite تا تکمیل تفکیک تمام ماژول‌ها و ادغام آن‌ها در main اجرا نمی‌شوند.

| تغییر | تست مرحله فعلی |
|---|---|
| یک ماژول | تست ایزوله همان ماژول و وابستگی‌های مستقیم |
| چند ماژول یا Host composition | تست همه ماژول‌های متأثر، قراردادها و Host composition |
| DB/Migration | migration، schema، upgrade، integrity، backup/restore و rollback مرتبط |
| امنیت/شبکه | تست امنیتی مرتبط، CodeQL و Dependency Audit |
| CI و انتخاب‌گر تست | تست انتخاب‌گر و ماتریس مستقل ماژول‌ها؛ نه Full Suite |
| ادغام میانی main | فقط تست‌های هدفمند |
| پس از تفکیک و ادغام همه ماژول‌ها | Full Test Suite لینوکس/ویندوز و سپس Full Project Acceptance |

تست‌های مستقل قابل موازی‌سازی هستند. تستی حذف یا غیرفعال نمی‌شود؛ Full Suite فقط به gate نهایی منتقل شده است.

## انجام‌شده و ادغام‌شده
1. Change-Based Testing با انتخاب تست بر اساس مسیر تغییر، مالکیت ماژول، وابستگی مستقیم، Host composition و حساسیت Windows.
2. Sandbox: بسته‌بندی مستقل‌تر، وابستگی‌های اختیاری، API/entrypoint و lifecycle پاک‌سازی منابع terminal.
3. Cloud Resources و Cloud Quota: اصلاح package mapping و تفکیک وابستگی‌های runtime/test.
4. Storage: قرارداد backup نسخه ۳ با چهار store و اعتبارسنجی manifest/metadata.
5. Task Runtime: queue خصوصی، migration، event history، lease/fencing، checkpoint، API نسخه‌دار، worker و external worker launcher (PR #973).
6. Self Improvement: محدودسازی خروجی process و clean-install ویندوز (PR #971).
7. Quality: انتقال worksheet داوری انسانی و CLI قابل نصب به بسته Quality (PR #969).
8. Learning: انتقال lifecycle نگهداری دوره‌ای و بازیابی صف به مالکیت Learning (PR #977).
9. Knowledge: انتقال factual-knowledge maintenance و scheduler به مالکیت Knowledge (commit `82f3adf402024940a825c907710af971fba4e703`).
10. AI Learning: انتقال startup recovery، orphan recovery، watchdog دوره‌ای و start/stop مرورگر و worker به lifecycle ماژول (PR #979).
11. روی exact head PR #979، workflowهای Tests، Independent Module Tests، AI Learning Standalone، Module Isolation Audit، Browser E2E، CodeQL و Dependency Audit موفق بودند. Full Suite اجرا نشد.

## موجودی ۱۷ ماژول

| ماژول | قابلیت موجود | کار باقی‌مانده |
|---|---|---|
| `ai_learning` | بسته دامنه‌ای، مرورگر، API/UI، ذخیره‌سازی خصوصی و lifecycle بازیابی | clean-install و پذیرش مستقل Linux/Windows و قراردادهای integration |
| `autonomous_engineering` | عامل مهندسی، Git/Codex، صف/checkpoint و داشبورد | پذیرش واقعی Runner/Broker/Ollama/Codex و crash/restart |
| `chat` | API گفتگو، تاریخچه و feedback | پذیرش end-to-end و قراردادهای مصرف‌کننده |
| `cloud_quota` | جمع‌آوری read-only سهمیه و provider adapters | failure modes و پذیرش providerهای واقعی |
| `cloud_resources` | کشف/ارزیابی منابع و برنامه‌ریزی مبتنی بر شواهد | قراردادهای وابسته، migration و پذیرش provider |
| `experience` | حافظه تجربه، retrieval و feedback | consent، مالکیت داده و integration |
| `knowledge` | پایگاه دانش، منبع/ادعا، ارزیابی شواهد و lifecycle نگهداری | انتقال کامل داده/migration و پذیرش مستقل |
| `learning` | curriculum، درس، مرور، ارزیابی و lifecycle نگهداری | انتقال داده/migration، reviewer contract و پذیرش مستقل |
| `llm_runtime` | adapter مدل، کنترل منابع/context و telemetry | provider واقعی و benchmark با model digest ثابت |
| `platform_adapters` | قابلیت سیستم، سخت‌افزار و diagnostics | آزمون روی میزبان واقعی Linux/Windows |
| `programming` | قراردادهای task برنامه‌نویسی و runtime | پذیرش end-to-end ابزارها/runtime |
| `quality` | dataset، diagnostics، benchmark، API/CLI و worksheet داوری | پذیرش مستقل و داوری انسانی benchmark زنده |
| `research` | کشف منبع HTTPS، SSRF/DNS و task planning | آزمون امنیت شبکه و provider واقعی |
| `sandbox` | اجرای محدود، consent، timeout، audit و cleanup lifecycle | supervisor، clean-install و crash/recovery عملیاتی |
| `self_improvement` | proposal ledger و lifecycle تغییرات کنترل‌شده | integration و پذیرش end-to-end |
| `storage` | migration، backup/restore، integrity و manifest چهار-store | restore واقعی و recovery عملیاتی |
| `task_runtime` | queue خصوصی، API، worker، external launcher، lease و checkpoint | حذف bootstrap/lifecycle اجرایی باقیمانده از Host، supervisor و آزمون چندپردازه |

**معیار پذیرش:** هیچ‌یک از ۱۷ ماژول هنوز standalone پذیرفته نشده است. تغییر به `standalone=true` فقط پس از clean install خارج از checkout، import boundary، entrypoint مستقل، مالکیت DB/schema/lifecycle، قرارداد نسخه‌دار، failure/restart و پذیرش سیستم‌عامل‌های پشتیبانی‌شده مجاز است.

## در حال انجام
1. تکمیل استقلال AI Learning و حذف وابستگی‌های باقی‌مانده به Host/Learning.
2. تکمیل Task Runtime: انتقال مالکیت اجرای queue/worker و bootstrap از Host به فرایند مستقل، health check، supervisor و restart policy.
3. انتقال گزینشی قابلیت‌های معتبر PRهای قدیمی به شاخه‌های تازه از main.
4. تکمیل مالکیت داده و migration برای Knowledge، Learning، AI Learning و Self Improvement.
5. تثبیت قراردادهای HTTP بین ماژول‌ها، authentication، timeout، retry، idempotency و error mapping.
6. تست هدفمند Linux/Windows برای هر ماژول و consumerهای مستقیم آن.

## باقی‌مانده پروژه

### معماری
- پذیرش مستقل همه ۱۷ ماژول و تغییر manifest فقط با شواهد کامل.
- حذف importهای transitional و وابستگی مستقیم siblingها.
- process isolation و lifecycle مستقل برای Task Runtime و ماژول‌های دارای worker/scheduler.
- طراحی ماژول‌های مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در موجودی فعلی نیستند.
- طراحی/تثبیت orchestration core مستقل؛ Host فعلی composition root است.

### دیتابیس
- برای هر DB owner: fresh install، migration نسخه‌دار، upgrade، checksum/fingerprint، FK/integrity، backup/restore و rollback.
- انتقال داده legacy با حفظ داده و اثبات row equality؛ هیچ reset یا حذف داده واقعی بدون طرح و مجوز صریح انجام نشود.
- رفع اختلاف schema registry و انتقال مالکیت جدول‌های Self Improvement از schema قدیمی Learning.

### امنیت و محصول
- بازبینی امنیتی مستقل [Issue #52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52).
- UI فارسی/RTL، accessibility، keyboard/screen reader، responsive و workflow parity در [Issue #290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290).
- benchmark زنده فارسی/انگلیسی با model digest ثابت، retrieval/provenance و human adjudication.
- آزمون target-host برای startup، load/soak، crash/restart، چند worker، backup/restore و rollback در Linux/Windows.
- بررسی هشدارهای CodeQL و علت workflowهای Autonomous Engineering که failure با صفر job گزارش می‌کنند.
- قابلیت‌های علوم تخصصی و یادگیری چندوجهی هنوز به طراحی و پذیرش مستقل نیاز دارند.

## PRهای باز
| PR | موضوع | تصمیم |
|---|---|---|
| #925 | اصلاح origin برای handlerهای مستقل | branch قدیمی/واگرا؛ انتقال گزینشی patch |
| #923 | AI Learning independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |
| #922 | Learning independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |
| #921 | Knowledge independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |
| #920 | Cloud Quota independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |
| #919 | Cloud Resources independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |
| #918 | Sandbox independence | بخشی از دامنه جدیدتر پوشش داده شده؛ بررسی diff قبل از بستن/انتقال |
| #914 | Storage independence | branch قدیمی؛ انتقال گزینشی و بازآزمایی |

این PRها کامل ادغام نمی‌شوند؛ diff آن‌ها تغییرات مشترک Host/DB/registry/Task Runtime و تست‌های سراسری دارد و با main فعلی واگرا است. تغییرات اختصاصی هر ماژول باید استخراج و در PR محدود جدید از main منتقل شوند. PR #979 ادغام شده است.

## CI پس از merge PR #979
روی SHA `a515ca31fe87c8ed49995879a5ce182eb6d3c366` در آخرین poll:
- Dependency Audit: موفق.
- Independent Module Tests، Tests، CodeQL و Browser E2E: در حال اجرا.
- Autonomous Engineering workflow: failure با صفر job ثبت‌شده؛ علت هنوز تشخیص داده نشده است.
- Full Test Suite و Full Project Acceptance اجرا نشدند.

نتیجه سبز exact-head PR را نباید با نتیجه نهایی CI پس از merge اشتباه گرفت.

## ترتیب اجرایی بعدی
1. تکمیل lifecycle و مرز process در Task Runtime با حفظ backward compatibility و تست هدفمند.
2. رفع ناهماهنگی schema ownership و تکمیل migrationهای Knowledge/Learning/Self Improvement.
3. انتقال گزینشی patchهای PRهای #914 و #918–#923 و #925؛ هر PR فقط یک دامنه مشخص.
4. تکمیل clean-install، import boundary، API contract و failure/restart برای هر ماژول.
5. تکمیل گیت‌های امنیت، UI، benchmark انسانی و پذیرش target-host.
6. بازبینی manifestها؛ فقط ماژول‌های دارای شواهد کامل به `standalone=true` تغییر کنند.
7. پس از ادغام همه تفکیک‌ها در main و تأیید ۱۷ manifest، اجرای Full Test Suite لینوکس/ویندوز و سپس Full Project Acceptance.

**نتیجه:** پروژه فعالانه در حال تفکیک مرحله‌ای است؛ چند lifecycle و مرز بسته‌بندی به مالکیت ماژول‌ها منتقل شده و CI هدفمند فعال است، اما استقلال کامل ۱۷ ماژول، پذیرش عملیاتی و تکمیل محصول هنوز محقق نشده است.

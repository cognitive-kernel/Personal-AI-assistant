# الحاقیه وضعیت پروژه Personal AI Assistant — 2026-12-16

این الحاقیه وضعیت قبلی را با نتیجه ادغام PR #977 و بازبینی زنده مخزن به‌روزرسانی می‌کند. در تعارض با snapshotهای قدیمی‌تر، این سند و SHAهای ذکرشده مبنای وضعیت جدید هستند.

## مبنای گزارش

- شاخه: `main`
- SHA فعلی پس از ادغام: `0a8e2219fdc87667b47d32ff1ce30e4b1a481592`
- PR #977 با عنوان `refactor(learning): move periodic maintenance into Learning module` در 2026-12-16 ادغام شد.
- SHA دقیق بررسی‌شده در PR: `28a9559676e5c6d68fd94c35b322a8fab7f68844`
- لینک: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/977

## کار تکمیل‌شده در این نوبت

- زمان‌بندی دوره‌ای reconciliation صف Learning، پایش انتشار curriculum و بازیابی/ارسال دوره‌های مرورگر به مالکیت ماژول Learning منتقل شد.
- API عمومی چرخه عمر Learning اضافه شد: `start_maintenance`، `stop_maintenance` و `maintenance_running`.
- هر concern در چرخه نگهداری مستقل اجرا می‌شود؛ خطای یک concern مانع اجرای بقیه نمی‌شود و در چرخه بعدی retry خواهد شد.
- شروع و توقف scheduler در Host به API عمومی ماژول متصل شد.
- تست‌های lifecycle، idempotency، timeout، جلوگیری از scheduler هم‌پوشان، جداسازی خطاها و Host startup/shutdown اضافه شدند.
- در این PR هیچ تغییر Schema، Migration یا داده پایگاه‌داده‌ای انجام نشد.

## شواهد تست و کنترل کیفیت

روی exact head یعنی `28a9559676e5c6d68fd94c35b322a8fab7f68844`:
- تست‌های ایزوله هر ۱۷ ماژول موفق شدند.
- تست‌های ترکیبی Host composition و مسیرهای مستقیم مرتبط موفق شدند.
- تست اصلی انتخاب‌شده CI و Windows Storage regressions موفق شدند.
- CodeQL، Dependency Audit و تحلیل Python/JavaScript موفق شدند.
- Module Isolation Audit و Browser E2E نیز در همان exact head موفق ثبت شدند.
- Full Test Suite ویندوز و Full Project Acceptance Suite عمداً skipped ماندند؛ مطابق دستور پروژه، تا تفکیک کامل ماژول‌ها و ادغام آن‌ها در main نباید اجرا شوند.

پس از ادغام، CI مربوط به SHA اصلی `0a8e2219fdc87667b47d32ff1ce30e4b1a481592` مجدداً فعال شده است. در زمان ثبت این الحاقیه برخی jobها هنوز queued/in progress بودند؛ بنابراین نتیجه post-merge آن‌ها را سبز اعلام نمی‌کنیم. Full Test Suite همچنان skipped است.

## وضعیت ماژول‌ها

مخزن در این snapshot شامل ۱۷ ماژول دامنه‌ای است:

| ماژول | وضعیت موجود | کار باقی‌مانده |
|---|---|---|
| `ai_learning` | بسته ماژول، قابلیت یادگیری مرورگری و تست ایزوله موجود | جداسازی کامل از Host/Learning، مالکیت lifecycle و پذیرش مستقل |
| `autonomous_engineering` | عامل مهندسی، Git/Codex، صف/checkpoint و UI موجود؛ تست ایزوله و Host composition موفق | پذیرش واقعی Windows/Broker/Runner/Ollama/Codex، crash/restart و بازبینی workflowها |
| `chat` | API گفتگو، تاریخچه و feedback؛ تست ایزوله موفق | پذیرش end-to-end و قراردادهای مصرف‌کننده |
| `cloud_quota` | گردآوری read-only سهمیه؛ تست ایزوله موفق | تکمیل providerها و failure-modeها و پذیرش مستقل |
| `cloud_resources` | کشف و ارزیابی منابع؛ تست ایزوله موفق | تکمیل جداسازی provider و پذیرش عملیاتی |
| `experience` | حافظه تجربه و retrieval؛ تست ایزوله موفق | مالکیت کامل داده/consent و آزمون integration |
| `knowledge` | ذخیره و ارزیابی دانش؛ تست ایزوله موفق | مالکیت کامل داده و migration و پذیرش مستقل |
| `learning` | curriculum، ارزیابی و lifecycle نگهداری؛ تست ایزوله و Host composition موفق | انتقال factual-knowledge maintenance و تکمیل استقلال AI Learning و پذیرش clean-install |
| `llm_runtime` | اتصال مدل‌ها، محدودیت منابع/context و telemetry؛ تست ایزوله موفق | آزمون provider واقعی و پذیرش روی میزبان |
| `platform_adapters` | قابلیت‌های سیستم، سخت‌افزار و diagnostics؛ تست ایزوله موفق | اعتبارسنجی روی Linux/Windows واقعی |
| `programming` | قراردادهای وظایف برنامه‌نویسی و runtime؛ تست ایزوله موفق | پذیرش end-to-end ابزارها و runtime |
| `quality` | ابزارهای ارزیابی، dataset و diagnostics؛ تست ایزوله موفق | پذیرش مستقل و تثبیت قراردادها |
| `research` | کشف منابع و کنترل‌های HTTPS/SSRF؛ تست ایزوله موفق | بررسی امنیت شبکه و پذیرش provider واقعی |
| `sandbox` | اجرای محدود و cleanup lifecycle متعلق به ماژول؛ تست ایزوله موفق | clean-install، اجرای مستقل Linux/Windows و پذیرش عملیاتی |
| `self_improvement` | proposal ledger و چرخه تغییرات کنترل‌شده؛ تست ایزوله موفق | پذیرش integration و اجرای کنترل‌شده |
| `storage` | migration، backup/restore و integrity؛ تست ایزوله و Windows regressions موفق | آزمون restore واقعی و تکمیل جداسازی وابستگی‌ها |
| `task_runtime` | صف پایدار، worker، lease، checkpoint، fencing و API؛ تست ایزوله موفق | انتقال کامل bootstrap و lifecycle از Host به فرایند مستقل و آزمون چندفرایندی |

**نکته پذیرش:** موفقیت تست ایزوله CI به‌تنهایی به معنی مستقل‌بودن قابل نصب/اجرا نیست. مقدار `standalone = false` در manifest هر ماژول باید تا تکمیل clean-install، import/entrypoint مستقل، مالکیت داده و lifecycle، قراردادهای نسخه‌دار و پذیرش Linux/Windows حفظ شود.

## وضعیت کارهای مشترک و معماری

### انجام‌شده در مخزن
- Host مرکزی و ۱۷ بسته ماژول دامنه‌ای.
- CI مبتنی بر دامنه تغییرات و اجرای موازی تست‌های مستقل.
- تست‌های قرارداد و Host composition برای مسیرهای موجود.
- Task Runtime با queue پایدار، lease، checkpoint و fencing.
- Migration runnerهای نسخه‌دار و محافظت در برابر schema ناشناخته.
- کنترل‌های loopback/CORS، CodeQL و Dependency Audit.
- lifecycle cleanup در Sandbox و lifecycle نگهداری Learning در مالکیت ماژول.

### در حال انجام
- انتقال تدریجی مسئولیت‌های باقی‌مانده از Host به ماژول مالک.
- تفکیک AI Learning از Learning و Host.
- انتقال کامل Task Runtime به lifecycle/فرایند مستقل.
- بازبینی مرزهای ارتباطی و حذف handlerهای transitional و وابستگی مستقیم siblingها.
- بازسازی گزینشی PRهای قدیمی بر مبنای main فعلی.

### باقی‌مانده
- factual-knowledge maintenance هنوز از Host زمان‌بندی می‌شود.
- AI Learning orphan recovery هنوز از Host زمان‌بندی می‌شود.
- Host هنوز Task Runtime را initialize می‌کند، handlerها را کشف می‌کند و worker laneهای embedded را شروع/متوقف می‌کند؛ استقلال عملیاتی Task Runtime کامل نیست.
- هیچ‌یک از ۱۷ ماژول هنوز بر اساس معیارهای کامل clean-install و پذیرش عملیاتی به‌عنوان standalone پذیرفته نشده است.
- ماژول‌های مستقل اختصاصی ریاضیات، زبان/NLP، بینایی و صوت و هسته orchestration مستقل در ساختار فعلی ۱۷ ماژولی وجود ندارند.
- ارزیابی زنده مدل فارسی/انگلیسی با model digest ثابت و human adjudication، پذیرش UI/accessibility و RTL، و آزمون عملیاتی میزبان Windows/Linux باقی است.
- Full Test Suite نهایی فقط بعد از تفکیک کامل همه ماژول‌ها و ادغام آن‌ها در main، در نقطه کنترل نهایی اجرا خواهد شد.

## PRها و Issueهای باز

PRهای باز در آخرین فهرست بررسی‌شده:
- #925 — اتصال handlerهای مستقل به API origin؛ base آن شاخه قدیمی `refactor/independent-module-layout` است.
- #923 — استقلال AI Learning؛ Draft و متصل به base قدیمی.
- #922 — استقلال Learning؛ Draft و متصل به base قدیمی.
- #921 — استقلال Knowledge؛ Draft و متصل به base قدیمی.
- #920 — استقلال Cloud Quota؛ Draft و متصل به base قدیمی.
- #919 — استقلال Cloud Resources؛ Draft و متصل به base قدیمی.
- #918 — استقلال Sandbox؛ Draft و متصل به base قدیمی.
- #914 — استقلال Storage؛ Draft و متصل به base قدیمی.

هیچ‌یک از این PRها نباید مستقیم ادغام شوند. تغییرات مفید باید پس از بررسی diff و مقایسه با main فعلی به‌صورت گزینشی منتقل، بازآزمایی و مستند شوند.

- Issue #52 باز است: بازبینی امنیتی مستقل loopback/Ollama و سطوح امنیتی توسعه‌یافته هنوز انجام/ثبت نشده است.
- Issue #290 باز است: gate جامع پذیرش محصول، UI، کیفیت یادگیری، عملیات، امنیت و ارزیابی انسانی بسته نشده است.

## ترتیب اجرای بعدی

1. انتقال factual-knowledge maintenance به مالک واقعی آن و افزودن تست‌های owner/Host composition.
2. انتقال AI Learning orphan recovery به lifecycle خود AI Learning و حذف زمان‌بندی Host پس از تست قراردادها.
3. تکمیل استقلال Task Runtime و حذف bootstrap/worker lifecycle درون‌پردازه‌ای Host پس از اثبات مسیر جایگزین.
4. بررسی هر PR قدیمی و انتقال گزینشی patchهای معتبر به branchهای تازه از main.
5. تکمیل مالکیت داده و migration/backup/restore و clean-install برای هر ماژول، یک ماژول در هر PR.
6. تکمیل review امنیتی مستقل، UI/accessibility، benchmark انسانی مدل و پذیرش عملیاتی میزبان.
7. پس از ادغام تمام تفکیک‌ها در main، اجرای Full Test Suite نهایی و سپس Full Project Acceptance Suite در gate انتشار.

## مستندات مرتبط

- [وضعیت جامع پروژه](PROJECT_COMPLETION_STATUS_2026-12-16.fa.md)
- [فهرست مهاجرت و استقلال ماژول‌ها](architecture/MODULE_MIGRATION_INVENTORY.fa.md)
- [سیاست انتخاب تست مبتنی بر دامنه تغییرات](CI_TEST_SELECTION.fa.md)
- [PR #977 — انتقال lifecycle نگهداری Learning](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/977)
- [Issue #52 — بازبینی امنیتی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)
- [Issue #290 — پذیرش نهایی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)

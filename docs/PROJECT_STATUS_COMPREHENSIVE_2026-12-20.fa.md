# وضعیت جامع پروژه Personal-AI-assistant — ۲۰۲۶-۱۲-۲۰

## ۱. مبنای ممیزی و وضعیت کلی

- مخزن: [cognitive-kernel/Personal-AI-assistant](https://github.com/cognitive-kernel/Personal-AI-assistant)
- شاخه مبنا: `main`
- commit مبنای ممیزی فنی اولیه: `2aff5bc83ce1b8756993ddad2a5556decd54d4e5`.
- آخرین commit شاخه `main` در این بازبینی: `2bd83d58377ecb7f4899264585474b131a41b3af`.
- PR #1059، #1060 و #1061 ادغام شده‌اند؛ #1060 ویرایش مستندات و #1061 افزودن تست مرز احراز هویت Loopback در Storage بوده‌اند.
- تعداد ماژول‌های مستقل از نظر عملیاتی تأییدشده: **۰ از ۱۷**.
- وضعیت manifestها: هر ۱۷ فایل `app/modules/*/module.toml` مقدار `standalone = false` دارند.
- PRهای #1058، #1059، #1060 و #1061 ادغام شده‌اند. PR #1061 با merge commit `2bd83d58377ecb7f4899264585474b131a41b3af` تست‌های loopback را به Storage افزود. در زمان بازبینی هیچ PR بازی مشاهده نشد.
- Issueهای اصلی باز و مرتبط با پذیرش: [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) و [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290).

**نتیجه:** پروژه دارای ۱۷ بسته ماژولار، قراردادها، تست‌های مستقل و CI هدفمند است؛ اما استقلال عملیاتی هیچ‌یک از ۱۷ ماژول هنوز به‌طور کامل تأیید نشده است. موفقیت تست clean-install یا اجرای تست مستقل به‌تنهایی اثبات استقلال عملیاتی نیست. این سند ادعای تکمیل ۱۰۰٪ پروژه ندارد.

## ۲. تغییرات اخیر ادغام‌شده

| PR | وضعیت | تغییر و شواهد |
|---|---|---|
| #1053 | ادغام‌شده | اصلاح Platform Adapters برای رد دیتابیس دارای schema جدیدتر از نسخه پشتیبانی‌شده بسته؛ merge commit برابر `5936ec1a4f090de3984bc2cdf0b8cd44708865fc`. |
| #1055 | ادغام‌شده | تست deterministic برای قرارداد `max_restarts=0` در Task Runtime؛ backoff محدود و توقف مرتب بررسی می‌شود. همچنین مالکیت فایل سند قبلی در registry ثبت شد. Merge commit: `819e6959f507c62e26891704dd260478d75830b6`. |
| #1056 | ادغام‌شده | تست چندپردازشی با چهار process از نوع `spawn` که هم‌زمان چهار task متمایز را از صف SQLite مشترک claim می‌کنند؛ یکتایی task ID، lease epoch معتبر، خطای process و timeout بررسی می‌شوند. فقط تست اضافه شده و production code یا schema تغییر نکرده است. Merge commit: `8f2bf2dcf6820e330ff2d54855c2c0b2281f7d37`. |
| #1058 | ادغام‌شده | تست end-to-end بازیابی crash با Supervisor واقعی و دو فرایند سیستم‌عامل: claim و checkpoint پایدار، خروج ناگهانی worker اول، restart، reclaim پس از انقضای lease، تداوم checkpoint، افزایش lease epoch، ثبت evidence و shutdown/reap مرتب. فقط تست اضافه شده و production code یا schema تغییر نکرده است. Merge commit: `2aff5bc83ce1b8756993ddad2a5556decd54d4e5`. |
| #1060 | ادغام‌شده | اصلاح snapshot مستندات و تفکیک قابلیت‌های موجود Storage از پذیرش عملیاتی باقی‌مانده. Merge commit: `a72dd5e920fbac261f7b1ba7e95aa7b438287e64`. |
| #1061 | ادغام‌شده | افزودن تست مرز امنیتی Storage: پذیرش IPv4/IPv6 loopback و رد peerهای غیر loopback، hostname/non-IP و peer مفقود با HTTP 403. فقط تست تغییر کرد؛ کد اجرایی و Schema تغییر نکرد. Merge commit: `2bd83d58377ecb7f4899264585474b131a41b3af`. |

### CI مربوط به PR #1058

روی head دقیق `5d71bcda7052a6eeea04ccc6837aa271acc4a653`:

- Task Runtime clean-install و تست‌های مستقل در Linux و Windows: موفق.
- Task Runtime و وابستگی‌های مستقیم انتخاب‌شده از جمله Cloud Resources و Experience: موفق.
- Legacy schema registry Host orchestration: موفق؛ ماژول‌های Host composition که در این تغییر متأثر نبودند skipped شدند.
- Tests، Windows storage regressions، dashboard browser smoke، CodeQL، audit و pip-audit: موفق.
- تست مستقل Task Runtime، چهار ماژول/قرارداد انتخاب‌شده و تست crash recovery end-to-end: موفق.
- PR #1061: Storage isolated، clean-install Linux/Windows، Windows Storage regressions، CodeQL، audit و pip-audit موفق؛ تست‌های Full Test Suite و Full Project Acceptance skipped ماندند.
- Full Test Suite ویندوز و Full Project Acceptance: عمداً skipped.
- تمام checkهای PR #1058 روی head دقیق بالا پیش از ادغام به وضعیت نهایی success یا skipped مجاز رسیدند.

هیچ نتیجه‌ای از یک SHA قدیمی به SHA جدید تعمیم داده نشده است. Full Test Suite در این بازه اجرا نشده است.

## ۳. ماتریس وضعیت ۱۷ ماژول

وضعیت «در حال انجام» یعنی قابلیت‌ها و تست‌های قابل‌توجهی وجود دارند، اما gate استقلال عملیاتی هنوز بسته نشده است. «باقی‌مانده» در هر ردیف موانع اصلی شناخته‌شده است، نه فهرست تمام وظایف خرد.

| ماژول | وضعیت | انجام‌شده/موجود | موانع و کارهای باقی‌مانده |
|---|---|---|---|
| `ai_learning` | در حال انجام | بسته و API، SQLite خصوصی با migration نسخه‌دار، اعتبارسنجی منبع و تست‌های browser/learning موجود است. | Host و legacy-schema cutover، بازیابی browser/worker، پذیرش عملیاتی و بازبینی مستقل امنیتی #52. |
| `autonomous_engineering` | در حال انجام | route/API ماژولی، broker و state store، قفل cross-process، checkpoint و recovery adapters وجود دارند. | انتقال کامل orchestration و state/checkpoint lifecycle از Host، recovery واقعی روی میزبان هدف و رفع/تشخیص workflow مستقل صفر-job. |
| `chat` | در حال انجام | بسته مستقل، ذخیره‌سازی خصوصی و migrationهای checksummed و قراردادهای اختیاری دارد. | تکمیل مالکیت conversation schema، حذف وابستگی‌های باقی‌مانده به Host و اثبات cutover. |
| `cloud_quota` | در حال انجام | API و DB خصوصی، ثبت consent/audit، CLIهای اختیاری Kaggle/OCI و migrationهای نسخه‌دار دارد. | انتقال مصرف‌کنندگان Host، تکمیل پذیرش CLI روی میزبان هدف و بستن integration contracts. |
| `cloud_resources` | در حال انجام | DB خصوصی، migrationهای checksummed، API و قراردادهای HTTP با Task Runtime و ماژول‌های مرتبط دارد. | انتقال کامل Host consumers و اثبات قراردادهای بین‌ماژولی در اجرای مستقل. |
| `experience` | در حال انجام | داده/version/snapshot/rollback و consent در مالکیت ماژول؛ API و قراردادهای نسخه‌دار با Research، LLM Runtime و Task Runtime. | تکمیل جداسازی route/DB integration در Host و پذیرش کامل peer contracts و lifecycle. |
| `knowledge` | در حال انجام | retrieval، factual-source pipeline، claim/evidence lifecycle و schema/migration خصوصی موجود است. | تکمیل legacy data transfer/cutover، migration/rollback عملیاتی و مالکیت کامل task lifecycle. |
| `learning` | در حال انجام | DB خصوصی، curriculum، candidate review، budget، worker lease و قراردادهای نسخه‌دار دارد. | تکمیل legacy schema cutover، task ownership/fencing برای تمام handlerها و reviewer contract. |
| `llm_runtime` | در حال انجام | provider transport محدودشده، انتخاب context سخت‌افزاری، Ollama/OpenAI-compatible و usage telemetry موجود است. | تکمیل provider integration مستقل، compatibility adapterهای مصرف‌کنندگان و بازبینی امنیتی/پذیرش زنده. |
| `platform_adapters` | در حال انجام | adapterهای پلتفرم و تست‌های PowerShell/Linux/Windows؛ اصلاح fail-closed برای schema جدیدتر در #1053 ادغام شده است. | consumer compatibility، مالکیت/نیاز واقعی DB در lifecycle مستقل و پذیرش عملیاتی PowerShell روی Windows هدف. |
| `programming` | در حال انجام | task contract، اعتبارسنجی ورودی، history خصوصی و HTTP clientهای LLM Runtime و Task Runtime موجود است. | تکمیل استقلال ابزارها، قرارداد Sandbox و تست end-to-end در محیط واقعی. |
| `quality` | در حال انجام | dataset validation، benchmark runner، گزارش redacted، run history و worksheet داوری انسانی موجود است. | حذف Host consumer coupling، تکمیل integration/evaluation و اجرای داوری انسانی نسخه‌دار. |
| `research` | در حال انجام | API، DB/migration خصوصی، HTTP source transport و قراردادهای Knowledge/Experience/Task Runtime موجود است. | تکمیل peer/Host integration و بازبینی مستقل SSRF، DNS pinning، redirect، proxy و TLS؛ پذیرش Windows/multi-worker. |
| `sandbox` | در حال انجام | اجرای container محدود، consent/audit، HTTP endpoint، lease/checkpoint client و lifecycle cleanup وجود دارد. | پذیرش Docker واقعی، اثبات recovery و قراردادهای Task Runtime در اجرای عملیاتی. |
| `self_improvement` | در حال انجام | proposal ledger خصوصی، migration checksummed، Docker adapter و Sandbox consent HTTP client دارد. | جداسازی کامل UI/Host composition و پذیرش Docker/consent و چرخه proposal روی میزبان هدف. |
| `storage` | در حال انجام | migration تراکنشی و schema fingerprint؛ Backup چهار DB با manifest v3؛ خواندن قالب‌های قدیمی v1/v2؛ SHA-256، SQLite integrity و foreign-key checks؛ API محدود به loopback؛ Restore تأییدشده فقط در دایرکتوری staging؛ retention/prune با محدودیت نگهداری. | پذیرش عملیاتی روی میزبان هدف و دیتابیس‌های disposable؛ آزمون قطع فرایند/خرابی دیسک و بازیابی؛ بررسی backupهای هم‌زمان با write؛ آزمون retention و staging cleanup؛ طراحی و تمرین cutover/rollback خارج از API فعلی. Restore مستقیم روی DB زنده عمداً پیاده‌سازی نشده است. |
| `task_runtime` | در حال انجام | صف SQLite خصوصی، lease fencing، checkpoint، mutation lock، HTTP API، external worker و supervisor؛ تست restart policy، claim هم‌زمان چهار process و crash recovery با Supervisor واقعی و دو process سیستم‌عامل در PRهای #1055، #1056 و #1058 اضافه شده‌اند. | multi-worker soak طولانی‌مدت، پذیرش عملیاتی روی میزبان هدف، اثبات lifecycle مستقل از Host و بستن تمام integration gates؛ تست crash/restart خودکار Linux و Windows موفق است اما به‌تنهایی پذیرش عملیاتی کامل نیست. |

## ۴. دستاوردهای فنی سطح پروژه

موارد زیر در مخزن پیاده‌سازی یا در CI پوشش داده شده‌اند؛ این فهرست به معنی بسته‌شدن تمام gateهای پذیرش نیست:

1. ۱۷ ماژول دارای manifest و ساختار بسته‌بندی هستند.
2. برای ماژول‌های متعدد DB خصوصی، migration ledger، checksum/schema validation و fail-closed behavior توسعه یافته است.
3. قراردادهای HTTP نسخه‌دار و file-exchange برای ارتباط برخی ماژول‌ها پیاده‌سازی شده‌اند.
4. Task Runtime دارای صف پایدار، lease/fencing، checkpoint، mutation guard، external worker و supervisor است.
5. Storage دارای backup/restore engine و migration validation است؛ قرارداد فعلی Restore فقط خروجی را در staging منتشر می‌کند و دیتابیس زنده را تغییر نمی‌دهد.
6. مسیرهای Ollama/HTTP دارای محدودیت‌های شبکه/transport و تست‌های regression هستند؛ این موارد جایگزین بازبینی مستقل امنیتی نیستند.
7. تست‌های مستقل Linux/Windows، Browser E2E، CodeQL، Dependency Audit، Module Isolation Audit و Windows storage regressions در CI حفظ شده‌اند؛ PR #1058 پوشش crash recovery واقعی بین processها را نیز اضافه کرده است.
8. Change-Based CI برای انتخاب تست‌های متناسب با تغییر و وابستگی‌های مستقیم به کار می‌رود.
9. PRهای #1055، #1056 و #1058 پوشش Task Runtime را به‌ترتیب در restart policy، هم‌زمانی چندپردازشی و بازیابی crash با Supervisor واقعی افزایش داده‌اند.

## ۵. موانع و Issues باز

### Issue #52 — بازبینی مستقل امنیتی

باقی‌مانده: بازبینی مستقل مرز loopback-only Ollama و transportهای مرتبط. محدوده بازبینی باید حداقل شامل parsing URL، IPv4/IPv6 loopback، DNS rebinding، redirect/proxy، Origin/Host/Fetch Metadata، SSRF، TLS، byte/time limits، sandbox boundary و secret redaction باشد. نتیجه باید شامل reviewer مستقل، commit دقیق، یافته‌ها و retest باشد. CodeQL و تست‌های خودکار به‌تنهایی این gate را نمی‌بندند.

### Issue #290 — پذیرش کل پروژه و UI

باقی‌مانده: feature-to-test mapping، CI روی exact SHA، browser E2E، دسترس‌پذیری و RTL/LTR، benchmark مدل نسخه‌دار، ارزیابی زنده و داوری انسانی، target-host load/recovery، staging restore/rollback و release gate مستند. پذیرش واقعی Windows/Docker و عملیات میزبان باید جدا از تست CI ثبت شود.

### Autonomous Engineering workflow با صفر Job

در اجراهای قبلی workflow مستقل `.github/workflows/autonomous-codex-engineering.yml`، GitHub failure با صفر job گزارش کرده است. علت ریشه‌ای هنوز از شواهد قطعی نشده؛ بررسی باید بر مبنای metadata همان run، event/ref، workflow revision و job conditions انجام شود. تا زمان اثبات علت، این مورد یک مانع باز است و نباید به خطای مشخصی نسبت داده شود.

### GitHub branch protection

وضعیت enforce شدن Required Status Checks باید از تنظیمات مدیریتی مخزن دوباره راستی‌آزمایی شود. snapshotهای قبلی مقدار `main.protected=false` را گزارش کرده‌اند؛ در این سند ادعای تغییر یا فعال بودن protection مطرح نمی‌شود.

## ۶. سیاست قطعی Change-Based Testing

| نوع تغییر | حداقل تست الزامی |
|---|---|
| تغییر یک ماژول | تست‌های همان ماژول، clean-install و وابستگی‌های مستقیم آن |
| تغییر مشترک یا قرارداد | تست تمام مصرف‌کنندگان متأثر، contract tests و مرزهای integration |
| تغییر دیتابیس | migration از نسخه‌های پشتیبانی‌شده، schema compatibility/fingerprint، integrity، rollback و integration مرتبط |
| تغییر امنیتی | regression و تست‌های امنیتی همان مرز؛ CodeQL و Dependency Audit در scope مرتبط |
| تغییر UI/browser | Browser E2E مرتبط، مسیرهای خطا/بارگذاری و تست‌های accessibility/RTL/LTR مربوط |
| پذیرش نهایی | Full Test Suite و Full Project Acceptance فقط بعد از استقلال عملیاتی همه ۱۷ ماژول و ادغام آن‌ها در `main` |

- تست‌های مستقل ماژول‌ها در صورت مستقل بودن fixture و منابع می‌توانند موازی اجرا شوند.
- تست‌های مشترک باید وابستگی‌ها را صریحاً گسترش دهند؛ تستی به‌دلیل سرعت از scope حذف نمی‌شود.
- مسیرهای ناشناخته یا مشترک باید به‌صورت محافظه‌کارانه scope وسیع‌تری بگیرند.
- skipped شدن Full Suite تا قبل از تحقق شرط استقلال، سیاست آگاهانه است و نباید به‌عنوان موفقیت Full Suite گزارش شود.
- **تا زمانی که همه ۱۷ ماژول مستقل و تغییرات آن‌ها در main ادغام نشده‌اند، Full Test Suite اجرا نشود.**

## ۷. معیار پذیرش استقلال هر ماژول

برای تغییر وضعیت هر ماژول از `standalone=false` به `standalone=true`، همه موارد زیر باید با شواهد روی commit دقیق تأیید شوند:

1. نصب تمیز بسته خارج از checkout اصلی و بدون import از Host یا implementation ماژول دیگر.
2. اجرای API/CLI و lifecycle مستقل؛ startup، shutdown، cancellation، timeout و health.
3. مالکیت کامل schema، migration ledger، backup/restore/rollback و fail-closed schema validation.
4. ارتباط با سایر ماژول‌ها فقط از طریق HTTP، CLI/subprocess یا file exchange نسخه‌دار؛ بدون import مستقیم implementation.
5. مدیریت config، secrets، assets، dependencies و مسیرهای داده در مالکیت بسته.
6. recovery و concurrency چندپردازشی، lease/fencing و checkpoint در پلتفرم‌های پشتیبانی‌شده.
7. تست‌های مستقل و integration قراردادها در CI روی exact head و post-merge.
8. پذیرش عملیاتی میزبان هدف، در موارد نیازمند Windows/Docker/provider، با گزارش قابل بازتولید.
9. ثبت مالکیت فایل‌ها و نبود boundary violation در Module Isolation Audit.

تکمیل یک تست یا ادغام یک PR، به‌تنهایی برای تأیید استقلال ماژول کافی نیست.

## ۸. ترتیب اجرایی پیشنهادی برای بستن باقیمانده‌ها

1. **Task Runtime:** تست خودکار restart policy، claim هم‌زمان چندپردازشی و crash/restart با Supervisor واقعی در PRهای #1055، #1056 و #1058 ادغام شده‌اند. باقی‌مانده: soak طولانی‌مدت multi-worker، پذیرش عملیاتی روی میزبان هدف و بستن وابستگی‌های Host.
2. **Storage:** اجرای پذیرش عملیاتی backup و staging-restore روی چهار دیتابیس disposable، شامل concurrent writes، crash/failure injection، hash/integrity، retention و cleanup؛ سپس تدوین و تمرین cutover/rollback جداگانه. API فعلی قابلیت restore مستقیم به دیتابیس زنده ندارد.
3. **Host cutover:** برای هر ماژول، فهرست consumerها، schemaهای legacy، lifecycle callbacks و importهای مستقیم را استخراج و انتقال را به PRهای کوچک تقسیم کنید.
4. **قراردادها:** هر peer call را به قرارداد نسخه‌دار HTTP/CLI/file exchange تبدیل کنید و تست consumer/provider را هم‌زمان اضافه کنید.
5. **امنیت:** Issue #52 را به reviewer مستقل بسپارید و تمام یافته‌ها را با regression و retest ببندید.
6. **UI و کیفیت AI:** gateهای Issue #290 را با شواهد browser، accessibility، benchmark و human adjudication تکمیل کنید.
7. **پذیرش نهایی:** فقط بعد از تأیید استقلال هر ۱۷ ماژول و ادغام تغییرات در main، Full Test Suite و Full Project Acceptance را اجرا کنید.

## ۹. منابع داخلی برای جزئیات بیشتر

- [PROJECT_STATUS.md](PROJECT_STATUS.md)
- [PROJECT_STATUS_2026-12-19.fa.md](PROJECT_STATUS_2026-12-19.fa.md)
- [PROJECT_STATUS_ADDENDUM_2026-12-20_PR1053.fa.md](PROJECT_STATUS_ADDENDUM_2026-12-20_PR1053.fa.md)
- [ROADMAP_ACCEPTANCE.md](ROADMAP_ACCEPTANCE.md)
- [ACCEPTANCE_SCORECARD.md](ACCEPTANCE_SCORECARD.md)
- [ARCHITECTURE.md](ARCHITECTURE.md)
- [Issue #52 — Security review](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)
- [Issue #290 — Project acceptance](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)

---
آخرین بازبینی: ۲۰۲۶-۱۲-۲۰. آخرین main بررسی‌شده `2bd83d58377ecb7f4899264585474b131a41b3af` است. PRهای #1058، #1059، #1060 و #1061 ادغام شده‌اند. استقلال عملیاتی همچنان ۰ از ۱۷ است و پذیرش عملیاتی Storage و سایر ماژول‌ها باز است. هر تغییر وضعیت باید با commit، PR، تست exact-SHA و شواهد پذیرش جدید ثبت شود.


## به‌روزرسانی نهایی وضعیت — ۲۰۲۶-۱۲-۲۱

این بخش آخرین وضعیت اجرایی را ثبت می‌کند و snapshotهای قدیمی‌تر همین سند را supersede می‌کند.

- آخرین main: `78eb5d25442f9a0191e73704325bd2fb669bbf70`.
- استقلال عملیاتی: **۱۷/۱۷**؛ تمام manifestها در main برابر `standalone=true` هستند.
- ماژول‌های پذیرفته‌شده: ai_learning، autonomous_engineering، chat، cloud_quota، cloud_resources، experience، knowledge، learning، llm_runtime، platform_adapters، programming، quality، research، sandbox، self_improvement، storage و task_runtime.
- PRهای نهایی این مرحله: #1099 (AI Learning)، #1100 (Learning)، #1104 (Research)، #1105 (Autonomous Engineering)؛ همگی در main ادغام شده‌اند.
- تست‌های مستقل و Host integration مرتبط هر ۱۷ ماژول قبل از ادغام موفق شدند. Full Test Suite فقط پس از ۱۷/۱۷ فعال شد و در زمان این ثبت هنوز در حال اجراست.

### وضعیت باقی‌مانده سراسری

| وضعیت | مورد |
|---|---|
| در حال انجام | Full Project Acceptance Suite و بررسی نتیجه نهایی CI روی main |
| باقی‌مانده | Issue #52: بازبینی امنیتی مستقل مرز شبکه Ollama |
| باقی‌مانده | Issue #290: UI/accessibility، RTL/LTR، benchmark و human adjudication |
| باقی‌مانده | رفع هرگونه regression که Full Test Suite نهایی گزارش کند |

هدف استقلال و ادغام هر ۱۷ ماژول تکمیل شده است؛ این موضوع به‌معنای بسته‌شدن تمام gateهای امنیتی و کیفیت محصول نیست.



## نتیجه نهایی Full Project Acceptance — ۲۰۲۶-۱۲-۲۱

- مبنای کد main: `7991e095015219bc4c8e604992b27be6dbd897af`.
- تمام ۱۷ ماژول مستقل و ادغام‌شده‌اند؛ هر ۱۷ manifest برابر `standalone=true` است.
- Full Project Acceptance Suite روی Linux موفق شد: **۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected** در ۲۶۳٫۸۸ ثانیه.
- Learning artifact verification، Markdown links برای ۱۷۸ فایل، import-cycle boundary، lexical retrieval benchmark و fail-closed claim-to-test coverage benchmark موفق شدند.
- Full Test Suite کامل ویندوز skipped باقی ماند؛ تست‌های هدفمند ویندوز برای ماژول‌ها و قراردادهای مستقیم اجرا شدند.
- خطاهای اولیه ۱۲ تست قدیمی با PR #1107 و #1108 اصلاح شدند: تست‌های factual از Knowledge-owned schema استفاده می‌کنند و test HTTP adapter شکل nested task ownership را مطابق contract v1 می‌فرستد.

### موارد باقی‌مانده سراسری

- Issue #52: بازبینی امنیتی مستقل Ollama network boundary.
- Issue #290: UI/accessibility/RTL/LTR/benchmark/human adjudication.
- اجرای Full Test Suite کامل در Windows در workflow فعلی انجام نشده است.

این موارد از معیار استقلال ۱۷ ماژول جدا هستند.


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

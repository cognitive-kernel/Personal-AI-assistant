# ممیزی اجرایی پروژه Personal-AI-assistant — ۲۰۲۶-۱۲-۲۰

## مبنای ممیزی

- مخزن: [cognitive-kernel/Personal-AI-assistant](https://github.com/cognitive-kernel/Personal-AI-assistant)
- شاخه: `main`
- آخرین commit کد شاخه `main` در به‌روزرسانی ۲۰۲۶-۱۲-۲۱: `7991e095015219bc4c8e604992b27be6dbd897af` (ادغام PR #1108).
- commit مبنای ممیزی فنی و تست‌های PR #1064: `337eb8c98325bfb93c34bf13ef1faf50661594e8`
- درخت Git: ۱٬۹۸۱ ورودی؛ شامل ۱۷ بسته ماژولار و workflowهای CI در `.github/workflows`.
- PR باز: صفر (پس از ادغام PR #1065).
- Issueهای باز اصلی: [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) و [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290).
- استقلال عملیاتی تأییدشده و ادغام‌شده در main: **۱۷ از ۱۷**.
- از ۱۷ فایل manifest، تعداد ۱۷ مورد `standalone = true` و صفر مورد `standalone = false` هستند.

این سند snapshot ممیزی را به آخرین main متصل می‌کند. جزئیات معماری و موانع هر ماژول در [گزارش جامع پروژه](PROJECT_STATUS_COMPREHENSIVE_2026-12-20.fa.md)، [نقشه وابستگی‌ها](../Module%20separation%20documentation/MODULE_DEPENDENCY_MAP.md) و [چک‌لیست استقلال](../Module%20separation%20documentation/MODULE_INDEPENDENCE_MASTER_CHECKLIST.md) نگهداری می‌شوند.

## تفکیک وضعیت

- **انجام‌شده:** قابلیت یا تغییر مشخص در کد main ادغام شده و شواهد تست مربوط به همان تغییر ثبت شده است.
- **در حال انجام:** پیاده‌سازی و تست‌های قابل‌توجه وجود دارد، اما حداقل یک معیار استقلال یا پذیرش باز است.
- **باقی‌مانده:** کار یا مدرک لازم برای بستن معیار پذیرش هنوز تکمیل نشده است.
- **توجه:** هیچ‌یک از ۱۷ ماژول صرفاً به‌خاطر داشتن package، API، migration یا تست مستقل، مستقل عملیاتی محسوب نمی‌شود.

## آخرین تغییرات ادغام‌شده

| PR | وضعیت و نتیجه |
|---|---|
| #1053 | اصلاح Platform Adapters برای رد schema جدیدتر از نسخه پشتیبانی‌شده |
| #1055 | تست قرارداد restart policy در Task Runtime، از جمله `max_restarts=0` |
| #1056 | تست claim هم‌زمان task توسط چهار process از نوع spawn |
| #1058 | تست crash recovery با Supervisor واقعی و دو process سیستم‌عامل |
| #1060 | اصلاح snapshot مستندات Storage و تفکیک قابلیت از پذیرش عملیاتی |
| #1061 | تست مرز loopback authentication در Storage؛ پذیرش IPv4/IPv6 loopback و رد peer غیرمجاز |
| #1062 | به‌روزرسانی مستندات وضعیت پس از تغییرات Storage |
| #1063 | افزودن ممیزی اجرایی و فهرست وضعیت/کارهای باقی‌مانده پروژه |
| #1064 | افزودن تست soak چندپردازه‌ای Task Runtime؛ شش worker مستقل، ۴۸ وظیفه و بررسی تکمیل بدون تکرار؛ اصلاح ثبت مالکیت سند ممیزی |
| #1065 | به‌روزرسانی همین سند پس از ادغام #1063 و #1064؛ ثبت شواهد تست soak و تفکیک نتایج CI از استقلال عملیاتی |
| #1091 | پذیرش مستقل Chat پس از تست‌های clean-install و مصرف‌کنندگان Host؛ ادغام در main |
| #1096 | تکمیل Knowledge: انتقال و بازنشست legacy factual tables از Learning، اعتبارسنجی row-count، backup و retry؛ ادغام در main |
| #1099 | پذیرش مستقل AI Learning و Host consumers در Linux/Windows؛ ادغام در main |
| #1100 | پذیرش مستقل Learning و Host composition/legacy schema integration؛ ادغام در main |
| #1104 | پذیرش مستقل Research، تست‌های Host/peer/security در Linux/Windows؛ ادغام در main |
| #1105 | پذیرش مستقل Autonomous Engineering، تست‌های Host lifecycle/broker/recovery در Linux/Windows؛ ادغام در main |

تغییرات #1055، #1056، #1058 و #1061 عمدتاً پوشش تست را گسترش داده‌اند؛ آن‌ها به‌تنهایی موانع استقلال عملیاتی را رفع نکرده‌اند.

## ماتریس ۱۷ ماژول

| ماژول | وضعیت | موارد موجود در main | کارهای اصلی باقی‌مانده |
|---|---|---|---|
| ai_learning | در حال انجام | API، بسته، SQLite خصوصی، migration و اعتبارسنجی منبع | Host/legacy schema cutover، browser/worker recovery، پذیرش عملیاتی و بررسی امنیت |
| autonomous_engineering | در حال انجام | route/API ماژولی، broker، state store، قفل بین‌پردازه‌ای و checkpoint | انتقال کامل orchestration و lifecycle از Host، recovery میزبان واقعی و بررسی workflow صفر-job |
| chat | انجام‌شده | بسته مستقل، storage خصوصی، migration checksummed و تست مصرف‌کنندگان Host؛ PR #1091 ادغام شده و `standalone=true` | نگهداری و توسعه معمول؛ پذیرش استقلال انجام شده است |
| cloud_quota | در حال انجام | API، DB خصوصی، consent/audit و CLIهای اختیاری | انتقال Host consumers، پذیرش CLI و قراردادهای integration |
| cloud_resources | در حال انجام | DB خصوصی، migration و قراردادهای HTTP | انتقال Host consumers و اثبات peer contracts |
| experience | در حال انجام | version/snapshot/rollback، consent و قراردادهای نسخه‌دار | جداسازی route/DB در Host و پذیرش peer/lifecycle |
| knowledge | انجام‌شده | schema خصوصی، انتقال factual data، row-count validation، backup قابل rollback و حذف legacy factual tables پس از انتقال؛ PR #1096 ادغام شده و `standalone=true` | نگهداری و توسعه معمول؛ پذیرش استقلال انجام شده است |
| learning | در حال انجام | DB خصوصی، curriculum، review، budget، lease و قراردادها | legacy schema cutover، fencing تمام handlerها و reviewer contract |
| llm_runtime | در حال انجام | provider transport محدودشده، Ollama/OpenAI-compatible و telemetry | provider integration مستقل، compatibility adapters و بررسی امنیت/پذیرش زنده |
| platform_adapters | در حال انجام | adapterهای پلتفرم و تست Linux/Windows/PowerShell؛ fail-closed schema fix | consumer compatibility و پذیرش واقعی Windows |
| programming | در حال انجام | task contract، validation، history خصوصی و HTTP clientها | استقلال ابزارها، Sandbox contract و E2E محیط واقعی |
| quality | در حال انجام | dataset validation، benchmark، گزارش redacted و داوری انسانی | حذف Host coupling، integration و human evaluation نسخه‌دار |
| research | در حال انجام | API، DB/migration خصوصی، source transport و peer contracts | Host integration و بازبینی SSRF/DNS/redirect/proxy/TLS |
| sandbox | در حال انجام | اجرای container محدود، consent/audit، lease/checkpoint و cleanup | پذیرش Docker واقعی و recovery عملیاتی |
| self_improvement | در حال انجام | proposal ledger، migration، Docker adapter و Sandbox consent client | جداسازی UI/Host و پذیرش Docker/consent |
| storage | در حال انجام | migration/fingerprint، backup چهار DB، hash/integrity، loopback API و restore staging | تست عملیاتی روی DBهای disposable، concurrent-write/failure injection، retention/cleanup و تمرین cutover/rollback |
| task_runtime | در حال انجام | SQLite queue، lease/fencing، checkpoint، API، external worker و supervisor؛ تست restart/concurrency/crash recovery | پذیرش میزبان هدف، lifecycle مستقل از Host و بستن integration gates؛ تست شش worker/۴۸ وظیفه در CI روی Windows و Linux ادغام شده است |

**نتیجه ماتریس در آخرین بررسی:** ۱۳ ماژول مستقل و ادغام‌شده؛ چهار ماژول باقی‌مانده: `ai_learning`، `autonomous_engineering`، `learning` و `research`.

## وضعیت تست و CI

Workflow اصلی `.github/workflows/tests.yml` دامنه تست را از diff انتخاب می‌کند و مقدار `full` را تا پذیرش استقلال همه ماژول‌ها false نگه می‌دارد. Workflow مستقل ماژول‌ها نیز وضعیت manifestها را بررسی می‌کند و Full Acceptance را فقط پس از push به main و آماده بودن تمام manifestها مجاز می‌داند.

سیاست الزامی:

1. تغییر یک ماژول: تست همان ماژول، clean-install و وابستگی‌های مستقیم.
2. تغییر مشترک/قرارداد: تست مصرف‌کنندگان متأثر و contract/integration tests.
3. تغییر دیتابیس: migration، schema compatibility/fingerprint، integrity، rollback و integration مرتبط.
4. تغییر امنیتی: regression امنیتی مرز مربوط، به‌همراه CodeQL/Dependency Audit در scope مرتبط.
5. تغییر UI: Browser E2E و تست accessibility/RTL/LTR مرتبط.
6. تست‌های مستقل فقط در صورت استقلال fixture و منابع موازی شوند.
7. مسیر ناشناخته یا مشترک باید scope محافظه‌کارانه‌تری بگیرد.
8. **Full Test Suite و Full Project Acceptance تا زمانی که هر ۱۷ ماژول معیار استقلال عملیاتی را پاس نکرده و تغییرات آن‌ها در main ادغام نشده‌اند، اجرا نشوند.**

Skip شدن Full Suite باید صریحاً skipped گزارش شود، نه passed. هیچ تستی از scope لازم صرفاً برای سریع‌تر شدن حذف نشود.

## کارهای باقی‌مانده در سطح پروژه

### P0 — موانع استقلال و مرزهای معماری
- تکمیل Host cutover و حذف import/callback مستقیم بین implementation ماژول‌ها.
- انتقال کامل route، repository، task lifecycle، config، secrets، assets و dependencies به ماژول مالک.
- تثبیت قراردادهای نسخه‌دار HTTP، CLI/subprocess یا file exchange.
- مالکیت کامل schema و migration ledger در هر ماژول؛ ایجاد تازه، ارتقای ترتیبی، rollback و fail-closed.
- ثبت dependency/consumer map و شواهد clean-install خارج از checkout اصلی برای هر ماژول.

### P1 — پذیرش عملیاتی
- Windows target-host و PowerShell واقعی.
- multi-process/multi-worker soak، crash/restart، lease/fencing و checkpoint recovery.
- Docker/Sandbox acceptance.
- Storage backup/restore staging، concurrent writes، failure injection، retention و cleanup؛ سپس تمرین cutover/rollback.
- بررسی workflow مستقل Autonomous Engineering که در اجراهای قبلی صفر job داشته؛ علت هنوز قطعی نیست.

### P1 — امنیت و کیفیت محصول
- Issue #52: بازبینی مستقل loopback/Ollama، DNS rebinding، redirect/proxy، Origin/Host، SSRF، TLS، sandbox و secret redaction؛ ثبت reviewer، commit، یافته‌ها و retest.
- Issue #290: feature-to-test mapping، Browser E2E، accessibility/keyboard/screen reader/contrast، RTL/LTR، benchmark مدل نسخه‌دار، live-model evaluation و human adjudication.
- راستی‌آزمایی branch protection و Required Status Checks از تنظیمات مدیریتی GitHub؛ وضعیت فعال بودن آن‌ها از snapshot کد قابل استنتاج نیست.

### P2 — پذیرش نهایی
- فقط پس از پاس شدن checklist استقلال هر ۱۷ ماژول و ادغام همه تغییرات در main، Full Test Suite و Full Project Acceptance اجرا شود.
- سپس post-merge evidence روی exact main SHA ثبت و release gate بررسی شود.

## معیار بستن هر ماژول

برای تغییر `standalone=false` به `standalone=true` تمام موارد زیر باید روی exact commit اثبات شوند:

- clean install خارج از checkout و بدون import از Host یا implementation ماژول دیگر؛
- اجرای مستقل API/CLI و lifecycle شامل startup، shutdown، cancellation، timeout و health؛
- مالکیت persistence، migration، integrity، backup/restore و rollback؛
- ارتباط بین ماژول‌ها فقط از طریق قراردادهای نسخه‌دار؛
- config، secrets، assets و dependencies متعلق به بسته؛
- concurrency/recovery چندپردازه‌ای روی پلتفرم‌های پشتیبانی‌شده؛
- تست مستقل و contract/integration در CI روی exact head و post-merge؛
- پذیرش عملیاتی Windows/Docker/provider در صورت نیاز؛
- نبود boundary violation و ثبت مالکیت فایل‌ها.

## قاعده گزارش پیشرفت

در گزارش‌های بعدی، پیشرفت فقط با شواهد قابل بازبینی تغییر می‌کند: PR ادغام‌شده، commit، تست exact-SHA، وضعیت manifest و مدرک پذیرش. تعداد تست‌های موفق یا تعداد PRها به‌تنهایی درصد تکمیل پروژه را تعیین نمی‌کند.

---
آخرین بازبینی این سند: ۲۰۲۶-۱۲-۲۰؛ commit مبنای فنی: `337eb8c98325bfb93c34bf13ef1faf50661594e8`؛ آخرین main هنگام بازبینی: `ad8704e7709d34f990e0982ef5be8626580cff44`.

## الحاقیه پس از ادغام PR #1064

- PR #1063 (مستند ممیزی اجرایی) و PR #1064 در `main` ادغام شده‌اند.
- تست جدید `app/modules/task_runtime/tests/test_process_soak.py` شش پردازه مستقل `spawn` را روی یک SQLite queue اجرا می‌کند؛ ۴۸ وظیفه باید دقیقاً یک‌بار claim و تکمیل شوند. تست مستقل Task Runtime روی Windows و Linux موفق شد.
- در exact head مربوط به PR #1064، Module Isolation Audit موفق بود: صفر فایل بدون مالک، صفر import edge بین ماژول‌ها، صفر legacy module-to-host edge و صفر boundary violation؛ این نتیجه صرفاً ممیزی ایستا است و به‌تنهایی استقلال عملیاتی را اثبات نمی‌کند.
- تمام ۱۷ تست ماژول مستقل و ۵ تست Host Composition در workflow مربوط موفق شدند. تست‌های Windows Storage Regression، CodeQL، Browser E2E، Dependency Audit و تست‌های هدفمند workflow اصلی نیز موفق شدند.
- Full Test Suite ویندوز و Full Project Acceptance عمداً `skipped` ماندند؛ هیچ اجرای کامل پروژه انجام نشده است.
- وضعیت استقلال عملیاتی بدون تغییر است: صفر از ۱۷ ماژول؛ هر ۱۷ manifest همچنان `standalone = false` هستند.
- PR #1065 نیز با موفقیت در `main` ادغام شد؛ merge commit برابر `ad8704e7709d34f990e0982ef5be8626580cff44` است. در زمان این snapshot هیچ PR بازی وجود ندارد.
- Issueهای اصلی باز: #52 (بازبینی مستقل امنیتی) و #290 (پذیرش محصول/UI/عملیاتی/کیفیت مدل).

### شواهد و لینک‌ها
- PR #1063: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1063
- PR #1064: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1064
- Commit فنی PR #1064: https://github.com/cognitive-kernel/Personal-AI-assistant/commit/337eb8c98325bfb93c34bf13ef1faf50661594e8
- Commit ادغام PR #1065 و آخرین main هنگام snapshot: https://github.com/cognitive-kernel/Personal-AI-assistant/commit/ad8704e7709d34f990e0982ef5be8626580cff44
- Workflow هدفمند: https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50629400854

یادآوری: سبز بودن تست‌های ایزوله و ممیزی مرزها جایگزین پذیرش عملیاتی، بازبینی مستقل امنیتی، ارزیابی انسانی مدل و اثبات استقلال end-to-end نیست.


## الحاقیه وضعیت جاری — ۲۰۲۶-۱۲-۲۱

این الحاقیه وضعیت snapshot تاریخی بالا را به‌روزرسانی می‌کند؛ مقادیر تاریخی آن حذف نشده‌اند.

### وضعیت مخزن و PRها
- آخرین commit شاخه `main` پس از ادغام PR #1068: `a08edb6c2da940f14935a850a1b7bbe21bd078d2`.
- PR #1066 با موفقیت ادغام شد: اصلاح مستند ممیزی و ثبت تمایز SHA مبنای فنی و SHA شاخه main.
- PR #1067 با موفقیت ادغام شد: افزودن تست `test_backup_snapshots_only_committed_wal_state_while_writer_transaction_is_open` برای اطمینان از اینکه Backup در زمان باز بودن تراکنش نویسنده، فقط داده commit‌شده WAL را snapshot می‌کند.
- بررسی‌های مرتبط PR #1067 شامل Storage isolated، clean-install و تست‌های مستقل Linux/Windows، Windows Storage Regression، CodeQL، dashboard smoke، audit و pip-audit همگی موفق شدند.
- بررسی‌های Full Test Suite و Full Project Acceptance عمداً skipped ماندند؛ هیچ‌کدام اجرا نشده‌اند.
- PR #1068 (به‌روزرسانی همین سند) با موفقیت ادغام شد؛ merge commit برابر `a08edb6c2da940f14935a850a1b7bbe21bd078d2` است. در زمان ثبت این اصلاح، PR بازی وجود ندارد.
- GitHub شاخه `main` را با `protected=false` گزارش می‌کند؛ خواندن endpoint جزئیات branch protection برای اتصال فعلی مجاز نیست. بنابراین فعال بودن Required Status Checks تأیید نشده و باید توسط مدیر مخزن تنظیم شود.
- Issueهای باز مرتبط با پذیرش همچنان #52 و #290 هستند.

### وضعیت استقلال
- استقلال عملیاتی تأییدشده: **۰ از ۱۷**.
- هر ۱۷ manifest همچنان `standalone = false` است.
- PR #1067 فقط شواهد تست Storage را گسترش داده و به‌تنهایی استقلال عملیاتی Storage را اثبات نمی‌کند.
- هیچ ماژولی صرفاً به‌دلیل سبز بودن تست‌های ایزوله یا clean-install، مستقل اعلام نمی‌شود.

### تفکیک کارها پس از این به‌روزرسانی
**انجام‌شده و ادغام‌شده**
- ممیزی اجرایی و ماتریس ۱۷ ماژول (#1063 تا #1065).
- تست soak شش worker/۴۸ task برای Task Runtime (#1064).
- تست snapshot سازگار WAL هنگام تراکنش باز در Storage (#1067).
- اصلاح snapshot SHA و فهرست PRهای ادغام‌شده (#1066).
- Change-Based CI و اجرای تست‌های هدفمند مطابق scope تغییر؛ Full Suite همچنان تا تحقق دروازه نهایی اجرا نمی‌شود.

**در حال انجام**
- هر ۱۷ ماژول: بسته‌ها، APIها، migrationها و تست‌های مستقل وجود دارند، اما معیار استقلال عملیاتی کامل نشده است.
- Storage: تست WAL اضافه شده؛ پذیرش عملیاتی backup/restore، failure injection، retention/cleanup و cutover/rollback همچنان باز است.
- Task Runtime: تست‌های restart، concurrency، crash recovery و soak ادغام شده‌اند؛ پذیرش میزبان هدف، lifecycle عملیاتی Windows و end-to-end تمام task typeها همچنان باز است.

**باقی‌مانده**
- تکمیل Host cutover و حذف couplingهای باقی‌مانده برای تمام ماژول‌ها.
- اثبات clean-install، اجرا، lifecycle، persistence و ارتباط نسخه‌دار مستقل برای هر ماژول.
- تکمیل consumer/contract integration و پذیرش Windows/Docker/provider متناسب با هر ماژول.
- بررسی مستقل امنیتی Issue #52؛ این gate به reviewer مستقل و retest مستند نیاز دارد.
- تکمیل پذیرش UI، دسترس‌پذیری، RTL/LTR، benchmark و ارزیابی انسانی Issue #290.
- بررسی ریشه‌ای workflow Autonomous Engineering که قبلاً با صفر job گزارش شده است.
- پس از استقلال و ادغام همه ۱۷ ماژول: اجرای Full Test Suite و Full Project Acceptance روی main و ثبت شواهد exact-SHA.

### سیاست تست
تا زمانی که تمام ۱۷ ماژول معیار استقلال را پاس نکرده و تغییراتشان در `main` ادغام نشده‌اند، Full Test Suite و Full Project Acceptance اجرا نشوند. برای هر PR فقط تست ماژول/وابستگی‌های مستقیم یا قراردادهای واقعاً متأثر اجرا شود؛ تغییرات DB و امنیتی باید تست‌های تخصصی خود را داشته باشند. وضعیت `skipped` هرگز به‌عنوان `passed` گزارش نشود.


---

## الحاقیه وضعیت جاری — پس از ادغام PR #1072

مبنای وضعیت: `main` در commit `b5aa078dbd94b903215276cf97336ad1cec2794b` (۲۰۲۶-۱۲-۲۱).

### تغییرات جدید ادغام‌شده
- PR #1070: اصلاح ۸ مستند ماژول/معماری برای حذف وضعیت‌های منسوخ درباره schema registry، fingerprintها و legacy cutover؛ Full Project Suite به‌درستی deferred ثبت شد. تغییر مستنداتی بود و schema یا داده‌ای را تغییر نداد.
- PR #1071: گسترش تست قرارداد HTTP در Task Runtime؛ انتقال checkpoint و worker identity، سیاست retry برای HTTP 404/429/503، رد دائمی HTTP 400 و fail-closed برای JSON نامعتبر، contract version اشتباه و envelope با نوع نادرست. کد تولیدی و schema دیتابیس تغییر نکرد.
- PR #1072: محدود کردن triggerهای Browser E2E به Host/API/route/assets/templates/UI و تست‌های مرورگر؛ تغییرات صرفاً داخلی ماژول دیگر باعث اجرای نامرتبط Browser E2E نمی‌شوند. تست‌های ماژولی و workflowهای مالک آن‌ها همچنان فعال‌اند. PR با موفقیت ادغام شد.

### شواهد CI و سیاست اجرا
- در PR #1072، Browser E2E، CodeQL، Dependency Audit، dashboard smoke و تست‌های عمومی مرتبط موفق شدند؛ Full Test Suite عمداً skipped ماند.
- در PR #1071، تست‌های مستقل Task Runtime روی Linux و Windows و تست مصرف‌کنندگان مستقیم Cloud Resources و Experience و Host schema registry موفق شدند؛ Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E نیز موفق شدند.
- استقلال عملیاتی همچنان **۰ از ۱۷** است؛ تمام manifestها `standalone = false` باقی می‌مانند.
- هیچ تغییر دیتابیس یا داده‌ای در PRهای #1070 تا #1072 انجام نشد.
- هیچ Full Test Suite یا Full Project Acceptance اجرا نشده است؛ اجرای آن‌ها تا استقلال و ادغام همه ۱۷ ماژول ممنوع/معوق باقی می‌ماند.

### وضعیت کارها
**انجام‌شده و ادغام‌شده:** اصلاح مستندات stale در #1070؛ تست‌های قرارداد HTTP در Task Runtime در #1071؛ اصلاح scope اجرای Browser E2E در #1072.

**در حال انجام:** تفکیک و پذیرش مستقل ۱۷ ماژول؛ توسعه و تست‌های مستقل موجود است اما معیار عملیاتی نهایی برای هیچ ماژولی تأیید نشده است.

**باقی‌مانده:** Host cutover و حذف couplingها؛ مالکیت کامل schema/migration و lifecycle؛ پذیرش واقعی Windows/Docker/provider؛ بازیابی چندworker و failure injection؛ بررسی مستقل امنیتی #52؛ پذیرش محصول و ارزیابی انسانی #290؛ بررسی علت workflow صفر-job در Autonomous Engineering؛ سپس Full Test Suite و Full Project Acceptance فقط در gate نهایی.



## به‌روزرسانی اجرایی — ۲۰۲۶-۱۲-۲۱

این بخش وضعیت قبلی ۰/۱۷ را supersede می‌کند:

- در main ادغام‌شده: Platform Adapters (#1075)، Cloud Quota (#1076)، Cloud Resources (#1077)، Quality (#1078)، Experience (#1079)؛ مجموع ۵/۱۷.
- در حال انجام: Sandbox (#1080)؛ تست‌های Host و clean-install Linux/Windows موفق، پذیرش Real Docker روی SHA جاری در حال اجرا.
- باقی‌مانده: ۱۱ ماژول دیگر؛ اولویت با استقلال عملیاتی و ادغام مرحله‌ای است.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند و تا استقلال/ادغام ۱۷/۱۷ اجرا نمی‌شوند.
- Autonomous Engineering workflow با failure و jobs خالی همچنان مورد باز است؛ علت قطعی هنوز مشخص نشده است.


## به‌روزرسانی اجرایی — ۲۰۲۶-۱۲-۲۱

این بخش وضعیت snapshot قبلی را supersede می‌کند:

- در main ادغام‌شده: Platform Adapters (#1075)، Cloud Quota (#1076)، Cloud Resources (#1077)، Quality (#1078)، Experience (#1079)، Sandbox (#1080)؛ مجموع ۶/۱۷.
- در حال انجام: Task Runtime (#1081)؛ Host lifecycle، external mode، direct consumer contracts، cross-process recovery و تست‌های Linux/Windows موفق؛ در انتظار merge.
- باقی‌مانده: ۱۰ ماژول دیگر؛ اولویت با استقلال عملیاتی و ادغام مرحله‌ای است.
- Independent Module Tests برای ۱۷ ماژول موفق است؛ این مورد Full Test Suite نیست.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند و تا استقلال/ادغام ۱۷/۱۷ اجرا نمی‌شوند.
- Autonomous Engineering workflow با failure و jobs خالی همچنان مورد باز است؛ علت قطعی هنوز مشخص نشده است.


## به‌روزرسانی اجرایی — ۲۰۲۶-۱۲-۲۱

این بخش وضعیت snapshot قبلی را supersede می‌کند:

- در main ادغام‌شده: Platform Adapters (#1075)، Cloud Quota (#1076)، Cloud Resources (#1077)، Quality (#1078)، Experience (#1079)، Sandbox (#1080)، Task Runtime (#1081)؛ مجموع ۷/۱۷.
- در حال انجام: Programming (#1083)؛ clean-install Linux/Windows، Host task handler، route registration، LLM Runtime HTTP و قراردادهای Task Runtime/Learning موفق؛ در انتظار merge.
- باقی‌مانده: ۹ ماژول دیگر؛ اولویت با استقلال عملیاتی و ادغام مرحله‌ای است.
- Independent Module Tests برای ۱۷ ماژول موفق است؛ این مورد Full Test Suite نیست.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند و تا استقلال/ادغام ۱۷/۱۷ اجرا نمی‌شوند.
- Autonomous Engineering workflow با failure و jobs خالی همچنان مورد باز است؛ علت قطعی هنوز مشخص نشده است.

---

## ممیزی اجرایی به‌روز — ۲۰۲۶-۱۲-۲۱، پس از پذیرش Programming

این بخش وضعیت تمام snapshotهای قدیمی‌تر همین سند را برای وضعیت جاری supersede می‌کند. مبنا: شاخه `main` در commit `3a2de81b3154ef0a4ede46218661d78f0cf2deef`.

### وضعیت ۱۷ ماژول بر اساس manifestهای فعلی main

**ماژول‌هایی که `standalone = true` دارند (۹ از ۱۷):**
- `cloud_quota`
- `cloud_resources`
- `experience`
- `llm_runtime`
- `platform_adapters`
- `programming`
- `quality`
- `sandbox`
- `task_runtime`

**ماژول‌هایی که هنوز `standalone = false` هستند (۸ از ۱۷):**
- `ai_learning`
- `autonomous_engineering`
- `chat`
- `knowledge`
- `learning`
- `research`
- `self_improvement`
- `storage`

تغییر وضعیت manifest فقط پس از تکمیل تمام معیارهای پذیرش همان ماژول مجاز است. این فهرست وضعیت manifest را گزارش می‌کند و جایگزین شواهد تست exact-SHA یا پذیرش عملیاتی میزبان نیست.

### شواهد ممیزی ایستا روی SHA جاری main

Artifact مربوط به Module Isolation Audit برای commit بالا این مقادیر را ثبت کرده است:
- ۱٬۸۱۰ مسیر tracked و ۱٬۴۵۳ فایل source بررسی‌شده.
- ۷٬۵۱۴ یال import، ۱۲۰ فراخوانی dynamic import و ۶۲۸ محل path-sensitive شناسایی‌شده.
- صفر cross-module import edge، صفر legacy module-to-host edge و صفر boundary violation.
- صفر database contract failure، صفر ownership manifest error و صفر dynamic-import boundary violation.
- سه dynamic import بررسی‌شده در دو package؛ هیچ مورد تأییدنشده‌ای خارج از allowlist وجود ندارد.
- تنها مانع audit gate در این اجرا یک مسیر مستندات بدون مالک بود: `Module separation documentation/PROGRAMMING_MODULE_COMPLETION.md`.

این مورد در شاخه `fix/module-audit-ownership-20261221` به‌عنوان مستندات سطح مخزن و با مالکیت `host` ثبت شد؛ فایل مستندات خارج از بسته اجرایی Programming قرار دارد و نباید به‌عنوان فایل متعلق به بسته مستقل آن شمرده شود. اجرای مجدد Module Isolation Audit روی head شاخه لازم است؛ تا سبز شدن آن، audit gate را موفق اعلام نکنید.

### وضعیت CI در main

- Workflow اصلی `tests.yml` مقدار `full=false` را تا پذیرش همه ماژول‌ها حفظ می‌کند. اجرای اخیر فقط تست‌های عمومی هدفمند، قراردادها و بررسی‌های محدود را اجرا می‌کند.
- Full Test Suite ویندوز در اجرای اخیر `skipped` شده است؛ Full Test Suite اجرا نشده است.
- Module Isolation Audit در مرحله تولید inventory به علت همان مسیر بدون مالک شکست خورد؛ تست قواعد audit و تست schema متعلق به Learning موفق شدند.
- Independent Module Tests و Task Runtime standalone برای SHA جاری در حال اجرا بودند؛ نتیجه نهایی آن‌ها باید از همان SHA خوانده شود.
- Autonomous Engineering workflow با event از نوع push، failure و صفر job گزارش شده است. علت ریشه‌ای هنوز از metadata قابل اثبات نیست و نباید حدس زده شود.

### تفکیک کارهای انجام‌شده، در حال انجام و باقی‌مانده

**انجام‌شده و در main ادغام‌شده**
- ۹ ماژول با manifest مستقل: فهرست بالا.
- پیاده‌سازی ساختار بسته، API/CLI، migration و قراردادهای بین‌ماژولی برای ماژول‌های پذیرفته‌شده، مطابق سوابق پذیرش هر ماژول.
- Change-Based CI در workflow اصلی؛ اجرای Full Test Suite تا تحقق شرط ۱۷/۱۷ deferred می‌ماند.
- ممیزی ایستای وابستگی‌ها روی SHA جاری؛ تمام معیارهای گزارش‌شده به‌جز مالکیت یک فایل مستندات بدون خطا بودند.

**در حال انجام**
- `ai_learning`: Host و legacy-schema cutover، browser/worker recovery و پذیرش امنیتی/عملیاتی.
- `autonomous_engineering`: انتقال کامل orchestration و lifecycle از Host، recovery واقعی و تشخیص workflow صفر-job.
- `chat`: تکمیل مالکیت conversation schema و حذف Host coupling.
- `knowledge`: legacy data cutover، legacy factual-table cutover، cleanup migration و rollback verification.
- `learning`: legacy schema cutover، fencing تمام handlerها و reviewer contract.
- `research`: تکمیل Host/peer integration و بازبینی SSRF، DNS، redirect، proxy و TLS.
- `self_improvement`: جداسازی UI/Host و پذیرش Docker/consent.
- `storage`: پذیرش عملیاتی backup/restore روی DBهای disposable، failure injection، retention/cleanup و cutover/rollback.

**باقی‌مانده در سطح پروژه**
1. بستن معیارهای استقلال هشت ماژول باقیمانده و ادغام تغییرات هرکدام در `main`.
2. اجرای مجدد Module Isolation Audit پس از اصلاح ownership manifest و رفع هر مانع واقعی بعدی.
3. بررسی مستقل امنیتی Issue #52 و ثبت reviewer، یافته‌ها و retest.
4. تکمیل پذیرش UI، دسترس‌پذیری، RTL/LTR، benchmark و human adjudication در Issue #290.
5. تشخیص علت Autonomous Engineering workflow با failure و صفر job بر اساس شواهد واقعی.
6. بررسی Required Status Checks و branch protection از تنظیمات مدیریتی GitHub.
7. اجرای Full Test Suite و Full Project Acceptance فقط پس از استقلال و ادغام هر ۱۷ ماژول.

### قاعده گزارش پیشرفت

در این snapshot پیشرفت استقلال ماژول‌ها **۹/۱۷** بر اساس manifestهای main است؛ نه تعداد PRها، نه تعداد تست‌ها و نه تعداد گزارش‌ها. ماژول جدید فقط وقتی به شمارنده اضافه می‌شود که manifest، تست‌های مستقل و قراردادهای وابسته، clean-install و پذیرش عملیاتی موردنیاز آن روی commit دقیق موفق باشند و تغییر در `main` ادغام شده باشد. Full Test Suite تا رسیدن به ۱۷/۱۷ اجرا نشود.



## وضعیت اجرایی به‌روز — پس از ادغام Self Improvement / ۲۰۲۶-۱۲-۲۱

مبنای این وضعیت: `main` در commit `da14898e6bfebfe651868c116d83dc35c70fbef2`. این بخش بر تمام snapshotهای قدیمی‌تر همین سند اولویت دارد.

### شمارش واقعی ماژول‌ها

هر ۱۷ فایل `app/modules/*/module.toml` مستقیماً از `main` خوانده شد:

**۱۰/۱۷ با `standalone = true`:**
`cloud_quota`، `cloud_resources`، `experience`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `sandbox`، `self_improvement`، `task_runtime`.

**۷/۱۷ با `standalone = false` و استقلال تأییدنشده:**
`ai_learning`، `autonomous_engineering`، `chat`، `knowledge`، `learning`، `research`، `storage`.

تغییر manifest به‌تنهایی معیار پذیرش نیست؛ برای هر ماژول باید clean-install، تست‌های مستقل، قراردادهای مستقیم، Host integration و پذیرش عملیاتی متناسب با قابلیت‌هایش روی commit دقیق ثبت شود.

### انجام‌شده و ادغام‌شده

- PR #1086، پذیرش Self Improvement، در main ادغام شد؛ commit اصلی فعلی همین سند است.
- Self Improvement: Linux و Windows clean-copy install، تست‌های مالکیتی، Host proposal routes، GitHub review lifecycle، legacy schema migration و قراردادهای Sandbox consent/Docker در CI مربوط به PR موفق شدند.
- در push مربوط به main: Self Improvement Standalone، Task Runtime Standalone، Independent Module Tests، Module Isolation Audit، Dependency Audit، CodeQL و workflow اصلی tests موفق گزارش شدند.
- Full Test Suite عمداً اجرا نشده است.

### در حال انجام / استقلال تأییدنشده

| ماژول | کارهای باز اصلی |
|---|---|
| `ai_learning` | Host و legacy-schema cutover، بازیابی browser/worker، تست‌های امنیتی و پذیرش عملیاتی |
| `autonomous_engineering` | انتقال orchestration و lifecycle از Host، recovery واقعی و تشخیص workflow خودکار |
| `chat` | تکمیل مالکیت conversation schema و حذف Host coupling |
| `knowledge` | legacy data cutover، legacy factual-table cutover، cleanup migration و rollback verification |
| `learning` | legacy schema cutover، fencing تمام handlerها و reviewer contract |
| `research` | تکمیل Host/peer integration و بازبینی SSRF، DNS، redirect، proxy و TLS |
| `storage` | تست عملیاتی backup/restore روی DBهای disposable، failure injection، retention/cleanup و تمرین cutover/rollback |

### مانع اجرایی شناسایی‌شده

Workflow با نام `.github/workflows/autonomous-codex-engineering.yml` پس از push به main با conclusion برابر `failure` ثبت شده است. دو اجرای مشاهده‌شده برای commit جاری، در API فهرست job خالی برگرداندند؛ بنابراین هنوز هیچ خطای مرحله‌ای یا علت ریشه‌ای قابل استناد نیست. این مورد باز می‌ماند و نباید با حدس اصلاح شود. گام بعدی: بررسی check-suite و metadata رویداد/تعریف workflow و سپس اجرای دستی کنترل‌شده فقط پس از اثبات علت.

### وضعیت Change-Based Testing

- تست‌های مستقل ماژول‌ها و تست‌های هدفمند PR #1086 موفق بودند.
- تست‌های مشترک، ممیزی مرزها، Dependency Audit و CodeQL در تغییرات مربوط اجرا شدند.
- Full Test Suite و Full Project Acceptance همچنان deferred هستند؛ تا استقلال و ادغام هر ۱۷ ماژول نباید اجرا شوند.
- نتیجه `skipped` به‌هیچ‌وجه `passed` محسوب نمی‌شود.

### گام‌های بعدی

1. بررسی ریشه‌ای workflow Autonomous Engineering که failure با صفر job گزارش کرده است.
2. انتخاب ماژول بعدی بر اساس dependency graph و Host consumerهای واقعی؛ پیاده‌سازی موانع در کد، نه صرفاً تغییر manifest.
3. اجرای تست‌های دقیقاً متناسب با diff و وابستگی‌های مستقیم؛ تست‌های DB و امنیتی در صورت تغییر آن حوزه.
4. ادغام هر ماژول پس از سبز شدن کنترل‌های لازم و به‌روزرسانی شمارنده از روی manifestهای main.
5. اجرای Full Test Suite فقط پس از رسیدن به ۱۷/۱۷ و ادغام همه ماژول‌ها.


---

## وضعیت اجرایی پس از پذیرش مستقل Chat — ۲۰۲۶-۱۲-۲۱

مبنای وضعیت: `main` در commit `10ae8e02f9615965a58dff4cec9765d7d4110c47`.

- [x] PR #1091 با موفقیت ادغام شد؛ Chat پس از تست‌های clean-install و isolated روی Linux/Windows و تست مصرف‌کنندگان Host و قراردادهای migration مستقل پذیرفته شد.
- [x] `app/modules/chat/module.toml` در main برابر `standalone = true` است.
- [x] تعداد ماژول‌های مستقل و ادغام‌شده: **۱۲/۱۷**.
- [ ] پنج ماژول باقی‌مانده: `ai_learning`، `autonomous_engineering`، `knowledge`، `learning` و `research`.
- [ ] Full Test Suite و Full Project Acceptance تا استقلال و ادغام هر ۱۷ ماژول اجرا نمی‌شوند.

### موانع باقیمانده
- `ai_learning`: تکمیل Host و legacy-schema cutover، browser/worker recovery و پذیرش امنیتی/عملیاتی.
- `autonomous_engineering`: انتقال orchestration/lifecycle از Host، recovery واقعی و تعیین علت workflow failure با صفر job.
- `knowledge`: تکمیل legacy data cutover، مالکیت task و migration/rollback مستقل.
- `learning`: legacy schema cutover، fencing تمام handlerها و reviewer contract.
- `research`: تکمیل Host/peer integration و بازبینی SSRF، DNS، redirect، proxy و TLS.

### گیت‌های سطح پروژه
- Issue #52: بازبینی امنیتی مستقل.
- Issue #290: پذیرش UI، دسترس‌پذیری، RTL/LTR، benchmark و human adjudication.
- تست هر PR بر اساس دامنه تغییر و وابستگی‌های مستقیم؛ تست DB و امنیت در صورت تغییر همان حوزه.


---

## پیشرفت Knowledge — PR #1094 / ۲۰۲۶-۱۲-۲۱

- [x] نوشتن factual claim از Learning از طریق HTTP نسخه‌دار انجام می‌شود و شناسه task، worker، lease epoch، task type و payload به Knowledge منتقل می‌شود.
- [x] Knowledge مالک تراکنش نوشتن است؛ Task Runtime lease را پیش و پس از mutation بررسی می‌کند و در صورت از دست رفتن lease، تراکنش Knowledge rollback می‌شود.
- [x] transaction محلی Learning دیگر به‌عنوان guard تراکنش جداگانه Knowledge استفاده نمی‌شود.
- [x] تست‌های Knowledge و Learning clean-install روی Linux/Windows، تست‌های API و Host composition/migration، Module Isolation Audit، dashboard smoke، Dependency Audit و CodeQL موفق شدند.
- [x] PR #1094 در main ادغام شد؛ merge SHA: `5819bf13ff2d13e47942002447f94cf5935015fb`.
- [ ] Knowledge هنوز `standalone = false` است؛ legacy factual tables در Learning برای rollback باقی‌اند و باید cutover/cleanup migration نسخه‌دار با حفظ rollback و تطبیق داده‌ها تکمیل شود.
- [ ] شمار مستقل‌ها بدون تغییر: **۱۲/۱۷**. پنج ماژول باقیمانده: ai_learning، autonomous_engineering، knowledge، learning و research.
- [ ] Full Test Suite و Full Project Acceptance همچنان تا ۱۷/۱۷ اجرا نمی‌شوند.


## به‌روزرسانی اجرایی — ۲۰۲۶-۱۲-۲۱، پس از PR #1096

- مبنای main: `806455313c315a802eec1a32788edd71664a921f`.
- PR #1091، پذیرش Chat، ادغام شد: `10ae8e02f9615965a58dff4cec9765d7d4110c47`.
- PR #1096، پذیرش Knowledge و انتقال/پاک‌سازی legacy factual schema، ادغام شد: `806455313c315a802eec1a32788edd71664a921f`.
- شمارش مستقیم manifestها: **۱۳/۱۷ مستقل و ادغام‌شده**.
- چهار ماژول باقی‌مانده: `ai_learning`، `autonomous_engineering`، `learning` و `research`.
- تست‌های هدفمند Knowledge، مصرف‌کنندگان مستقیم، migration/rollback، Module Isolation Audit، Dependency Audit، CodeQL، Windows storage regressions و dashboard smoke موفق شدند.
- Full Test Suite و Full Project Acceptance اجرا نشدند؛ طبق سیاست تا ۱۷/۱۷ deferred می‌مانند.
- گام بعدی: تکمیل واقعی ماژول بعدی بر اساس موانع اجرایی و dependency graph، نه صرفاً تغییر manifest.


## وضعیت نهایی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۲۱

**۱۷/۱۷ ماژول مستقل و در main ادغام شده‌اند.** آخرین main: `78eb5d25442f9a0191e73704325bd2fb669bbf70`.

| وضعیت | ماژول‌ها |
|---|---|
| انجام‌شده و ادغام‌شده | ai_learning، autonomous_engineering، chat، cloud_quota، cloud_resources، experience، knowledge، learning، llm_runtime، platform_adapters، programming، quality، research، sandbox، self_improvement، storage، task_runtime |
| انجام‌شده | Full Project Acceptance Suite روی آخرین main؛ ۲۵۶۷ تست موفق |
| باقی‌مانده در هدف استقلال ماژول‌ها | هیچ‌کدام |

- [x] AI Learning — PR #1099، Linux/Windows isolated + Host consumers.
- [x] Learning — PR #1100، Linux/Windows isolated + Host composition + legacy schema registry.
- [x] Research — PR #1104، Linux/Windows isolated + Host/task/security consumers.
- [x] Autonomous Engineering — PR #1105، Linux/Windows isolated + Host lifecycle, broker, recovery and runner integration.
- [x] Full Project Acceptance Suite پس از تکمیل ۱۷/۱۷ اجرا و موفق شد: ۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected؛ مدت ۲۶۳٫۸۸ ثانیه.
- [x] تولید artifactهای Learning، بررسی ۱۷۸ فایل Markdown، کنترل import-cycle، benchmark بازیابی واژگانی و benchmark پوشش claim-to-test موفق شدند.
- [x] تست کامل Linux موفق؛ Full Test Suite ویندوز طبق سیاست workflow اجرا نشد و تست‌های هدفمند Windows برای هر ۱۷ ماژول/مصرف‌کننده اجرا شدند.

## کارهای سراسری خارج از معیار استقلال ۱۷ ماژول

- Issue #52 باز است: بازبینی امنیتی مستقل مرز شبکه Ollama و ثبت نتیجه reviewer.
- Issue #290 باز است: تکمیل پذیرش UI، دسترس‌پذیری، RTL/LTR، benchmark و human adjudication.
- این دو مورد مانع شمارش ۱۷/۱۷ استقلال ماژول‌ها نیستند، اما برای پذیرش نهایی محصول باید بسته شوند.



## نتیجه نهایی پذیرش — ۲۰۲۶-۱۲-۲۱

- آخرین main کد: `7991e095015219bc4c8e604992b27be6dbd897af`.
- استقلال عملیاتی: **۱۷/۱۷**؛ تمام manifestها در main برابر `standalone=true`.
- Full Project Acceptance Suite: **موفق** — ۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected، زمان ۲۶۳٫۸۸ ثانیه.
- artifact verification، Markdown link check (۱۷۸ فایل)، import-cycle boundary، lexical retrieval benchmark و fail-closed claim-to-test coverage benchmark همگی موفق شدند.
- تست‌های هدفمند Linux/Windows برای ماژول‌ها و مصرف‌کنندگان مستقیم موفق‌اند؛ Full Test Suite ویندوز به‌صورت کامل اجرا نشد و در CI skipped است.
- PR #1107، اصلاح test fixtureهای قدیمی Knowledge و قرارداد HTTP Learning→Knowledge؛ ادغام شد.
- PR #1108، افزودن CI هدفمند Linux/Windows برای قراردادهای Knowledge/Learning و ثبت ownership فایل workflow؛ ادغام شد.

## باقی‌مانده‌های سراسری محصول

| وضعیت | مورد |
|---|---|
| باقی‌مانده | Issue #52: بازبینی امنیتی مستقل مرز شبکه Ollama |
| باقی‌مانده | Issue #290: UI/accessibility، RTL/LTR، benchmark و human adjudication |
| باقی‌مانده | Full Test Suite ویندوز به‌صورت کامل اجرا نشده؛ تست‌های هدفمند ویندوز موفق‌اند |

**نتیجه:** هدف اصلی استقلال و ادغام همه ۱۷ ماژول و Full Project Acceptance در Linux تکمیل شده است. موارد باقی‌مانده، gateهای سراسری محصول و اجرای کامل suite در Windows هستند، نه استقلال ماژول‌ها.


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

# الحاقیه وضعیت پروژه — 2026-12-19، پس از PR #1048

## مبنای این گزارش

- شاخه: `main`
- commit مبنا پس از ادغام PR #1048: `648fa10c42d073f71a2b5e065fb6143b5dc96680`
- مخزن شامل ۱۷ ماژول اصلی با فایل `module.toml` است.
- هر ۱۷ فایل manifest در این commit مقدار `standalone = false` دارند؛ بنابراین استقلال عملیاتی تأییدشده: **۰ از ۱۷**.
- وجود تست standalone، نصب مستقل یا workflow مستقل به‌تنهایی اثبات استقلال عملیاتی نیست.
- Full Test Suite و Full Project Acceptance تا استقلال عملیاتی همه ماژول‌ها و ادغام تغییرات مربوطه در `main` ممنوع/به‌تعویق‌افتاده باقی می‌مانند.

## تغییرات تکمیل‌شده و ادغام‌شده

| PR | دامنه | وضعیت |
|---|---|---|
| #1034 | اعتبارسنجی fail-closed دفتر مهاجرت Storage | ادغام‌شده |
| #1035 | محدودسازی endpointهای Ollama به loopback در HTTP/HTTPS | ادغام‌شده |
| #1036 | تست کشف PowerShell و capability probe در Linux/Windows | ادغام‌شده |
| #1037 | حفظ محیط تزریق‌شده خالی در Platform Adapters | ادغام‌شده |
| #1038 | سخت‌سازی Host authority و مرز امنیتی API در Cloud Quota | ادغام‌شده |
| #1039–#1043 | regressionهای timeout، خطای startup و preflight در OCI/Kaggle/Cloud Quota | ادغام‌شده |
| #1044 | اعتبارسنجی ledger و schema اختصاصی Research، تشخیص drift و rollback | ادغام‌شده |
| #1045 | اعتبارسنجی ledger و schema اختصاصی Cloud Quota، تشخیص drift و rollback | ادغام‌شده |
| #1046 | اعتبارسنجی ساختار ledger اختصاصی Cloud Resources | ادغام‌شده |
| #1047 | اعتبارسنجی ساختار ledger اختصاصی Platform Adapters | ادغام‌شده |
| #1048 | اعتبارسنجی DDL دقیق ledger اختصاصی Programming و رد ستون/index/trigger غیرمنتظره | ادغام‌شده؛ merge commit: `648fa10c42d073f71a2b5e065fb6143b5dc96680` |

### شواهد تست PR #1048

تمام کنترل‌های هدفمند زیر روی head دقیق PR موفق شدند:

- Programming clean-install و تست‌های مالکیتی روی Linux و Windows.
- Programming isolated module tests.
- تست یکپارچگی مستقیم Programming با قرارداد/Host مربوط به legacy schema registry.
- Module Isolation Audit.
- Dependency Audit.
- CodeQL Security Analysis.
- Browser E2E dashboard smoke.
- workflow تست با انتخاب دامنه تغییر؛ تست‌های مرتبط اجرا شدند و jobهای نامرتبط skipped ماندند.

در workflow تست PR #1048:
- تست‌های هدفمند API، Ollama، checkpoint/concurrency، inventory قرارداد API، artifactهای Learning، لینک‌های Markdown، import-cycle guard و benchmarkهای مرتبط اجرا شدند.
- Host startup/versioned HTTP integration در این PR به‌علت انتخاب scope اجرا نشد.
- Full Test Suite ویندوز و Full Project Acceptance اجرا نشدند و skipped باقی ماندند.

بازبینی خودکار Codex به‌دلیل اتمام سهمیه سرویس تکمیل نشد؛ این وضعیت نه failure کد محسوب می‌شود و نه تأیید بازبینی مستقل. هیچ review ثبت‌شده‌ای برای PR #1048 وجود نداشت.

## وضعیت ۱۷ ماژول

| ماژول | وضعیت | موارد باقی‌مانده اصلی |
|---|---|---|
| `ai_learning` | در حال انجام | Host/legacy schema cutover، بازیابی browser/worker، بازبینی امنیتی مستقل مرتبط با #52 |
| `autonomous_engineering` | در حال انجام | استقلال orchestration، مالکیت state/checkpoint و چرخه recovery |
| `chat` | در حال انجام | انتقال مالکیت conversation schema و حذف وابستگی‌های Host |
| `cloud_quota` | در حال انجام | cutover مصرف‌کنندگان Host، قراردادها و پذیرش کامل provider CLI |
| `cloud_resources` | در حال انجام | تکمیل قراردادهای HTTP و cutover مصرف‌کنندگان Host |
| `experience` | در حال انجام | قراردادهای Sandbox/Task Runtime و جداسازی route/DB integration |
| `knowledge` | در حال انجام | انتقال داده، migration/rollback و مالکیت task |
| `learning` | در حال انجام | رفع موانع Legacy Schema، task ownership و قرارداد reviewer |
| `llm_runtime` | در حال انجام | تکمیل provider integration، compatibility adapter و امنیت |
| `platform_adapters` | در حال انجام | consumer compatibility و پذیرش عملی PowerShell روی Windows |
| `programming` | در حال انجام | استقلال ابزارها و تکمیل قراردادهای Sandbox؛ اعتبارسنجی ledger در #1048 ادغام شد |
| `quality` | در حال انجام | Host consumer، evaluation و integration |
| `research` | در حال انجام | Host/peer integration و بازبینی SSRF/DNS/redirect/TLS |
| `sandbox` | در حال انجام | Task Runtime lease/checkpoint و پذیرش واقعی Docker |
| `self_improvement` | در حال انجام | جداسازی UI/Host composition و پذیرش Docker consent |
| `storage` | در حال انجام | تمرین عملیاتی Backup/Restore/Rollback |
| `task_runtime` | در حال انجام | پذیرش واقعی Windows، multi-worker و قراردادهای end-to-end |

**توجه:** وضعیت «در حال انجام» به معنای نبود قابلیت پیاده‌سازی‌شده نیست؛ به این معناست که تمام معیارهای استقلال عملیاتی و پذیرش آن ماژول هنوز اثبات نشده‌اند.

## کارهای باقی‌مانده سطح پروژه

1. **استقلال واقعی ۱۷ ماژول:** برای هر ماژول مالکیت مستقل کد، تنظیمات، داده/schema/migration، چرخه عمر، پیکربندی، نصب، اجرا، shutdown، cancellation، timeout و recovery اثبات شود.
2. **مالکیت دیتابیس:** migrationهای مستقل، schema fingerprint، history/ledger خصوصی، انتقال داده قابل‌بررسی، rollback و آزمون روی دیتابیس موقت تکمیل شوند؛ هیچ دیتابیس واقعی/کاربر بدون طرح و مجوز صریح تغییر نکند.
3. **قراردادهای بین‌ماژولی:** وابستگی مستقیم به implementation ماژول دیگر حذف و قراردادهای نسخه‌دار، قابل‌آزمون و قابل‌جایگزینی تثبیت شوند؛ Host فقط composition root باشد.
4. **Host cutover:** تمام مصرف‌کنندگان قدیمی به API/contractهای جدید منتقل و مسیرهای legacy پس از اثبات عدم مصرف حذف شوند.
5. **پایداری عملیاتی:** crash/restart، چندپردازه/چندworker، lease/fencing، صف و checkpoint روی میزبان واقعی Windows پذیرفته شوند.
6. **بازیابی داده:** Backup/Restore/Rollback در محیط staging با گزارش قابل تکرار تمرین شود.
7. **امنیت:** Issue #52 باز است؛ بازبینی مستقل باید URL/DNS/IPv4/IPv6، redirect/proxy، Origin/Host، SSRF، TLS، sandbox، secret redaction و مرزهای شبکه را بررسی کند. CodeQL به‌تنهایی جایگزین این بازبینی نیست.
8. **امنیت CI:** branch protection و Required Status Checks فعال و راستی‌آزمایی شوند؛ آخرین وضعیت ثبت‌شده در snapshot قبلی `main.protected=false` است و نیازمند بررسی/اقدام مدیریتی GitHub است.
9. **UI و دسترس‌پذیری:** پذیرش دستی RTL/LTR، صفحه‌کلید، focus، کنتراست، Screen Reader، responsive و تمام حالت‌های loading/error/empty/destructive تکمیل شود.
10. **کیفیت AI:** benchmark نسخه‌دار با digest ثابت مدل، تنظیمات و شواهد retrieval اجرا و توسط انسان داوری شود؛ خروجی زبانی/کیفی با benchmark واژگانی اثبات نمی‌شود.
11. **پذیرش نهایی:** معیارهای Issue #290 با شواهد exact commit تکمیل شوند. تا آن زمان پروژه ۱۰۰٪ کامل اعلام نشود.

## سیاست قطعی تست و CI

| نوع تغییر | تست الزامی |
|---|---|
| یک ماژول | تست همان ماژول، clean-install/package و وابستگی‌های مستقیم |
| قرارداد یا کد مشترک | تست مصرف‌کنندگان متأثر و قراردادهای ارتباطی |
| دیتابیس/schema/migration | migration، schema compatibility، data transfer، rollback و integration مرتبط |
| امنیت | تست امنیتی و regression همان مرز؛ CodeQL/Dependency Audit در صورت انتخاب workflow |
| UI/browser | تست‌های browser مرتبط با مسیر تغییر |
| ادغام نهایی/انتشار | Full Test Suite و Full Project Acceptance فقط پس از اثبات استقلال همه ۱۷ ماژول |

- تست‌های مستقل مجازند موازی اجرا شوند.
- مسیرهای ناشناخته یا تغییر مشترک باید دامنه تست را محافظه‌کارانه گسترش دهند، نه اینکه بی‌دلیل Full Suite را در هر PR اجرا کنند.
- تست پوششی یا کنترل کیفیت حذف/تضعیف نمی‌شود؛ فقط زمان اجرای تست‌ها بر اساس دامنه تغییر انتخاب می‌شود.
- Full Test Suite و Full Project Acceptance تا استقلال عملیاتی هر ۱۷ ماژول و ادغام تغییرات مربوطه در `main` اجرا نمی‌شوند.
- نتیجه CI روی PR با CI پس از merge یکسان نیست؛ وضعیت post-merge باید برای همان SHA جداگانه ثبت شود.

## مراجع پیگیری

- [Issue #52 — بازبینی امنیتی مستقل](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)
- [Issue #290 — معیارهای پذیرش کل پروژه و UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)
- [PR #1048 — اعتبارسنجی Migration Ledger در Programming](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1048)
- [سیاست انتخاب تست CI](CI_TEST_SELECTION.fa.md)
- [مستند استقلال ماژول‌ها](architecture/MODULE_ISOLATION.md)
- [موجودی Migration ماژول‌ها](architecture/MODULE_MIGRATION_INVENTORY.fa.md)

---

## به‌روزرسانی پس از ادغام PR #1050

**Commit شاخهٔ main:** `5bbcf62d551ff8acf2b5611f1110b4170bb9ec4e`

### کارهای تکمیل‌شده در این تغییر

- آداپتور سازگاری Research در Host اکنون فقط شناسهٔ task، شناسهٔ worker و lease epoch را به API عمومی Research منتقل می‌کند.
- وابستگی مستقیم آداپتور به `app.chat_history`، `app.chat_research` و `app.ollama` حذف شد.
- اجرای task، کنترل مالکیت lease، checkpoint، فراخوانی مدل و ذخیرهٔ پاسخ از طریق APIها و clientهای تحت مالکیت Research انجام می‌شود.
- نگاشت خطاهای اعتبارسنجی، lease منقضی/لغوشده، عدم دسترسی به Chat یا Task Runtime و خطای مدل به قرارداد خطای worker اضافه و تست شد.
- تست‌های جلوگیری از پاسخ یا ذخیره‌سازی با lease قدیمی در سطح Research و Host اضافه شدند.
- مسیر مستند وضعیت پروژه به مالکیت Host در manifest ممیزی فایل‌ها اضافه شد؛ در نتیجه ممیزی فایل‌های بدون مالک رفع شد.

### شواهد تست PR #1050

| کنترل | نتیجه |
|---|---|
| تست مستقل ۱۷ ماژول و Host compositionهای مرتبط | موفق |
| Research Standalone در Linux و Windows | موفق |
| Chat Standalone در Linux و Windows | موفق |
| تست‌های عمومی و قراردادهای مرتبط | موفق |
| Windows storage/process regressions | موفق |
| Browser E2E | موفق |
| CodeQL | موفق |
| Dependency Audit | موفق |
| Module Isolation Audit | موفق |

ممیزی جداسازی در این commit گزارش کرد: ۱۸۰۴ فایل tracked، صفر فایل بدون مالک، صفر خطای parse، صفر نقض مرز ماژول، ۱۷ قرارداد پایگاه داده و صفر شکست قرارداد دیتابیس.

### وضعیت باقیماندهٔ Research

- وابستگی‌های peer و یکپارچگی‌های بیرونی هنوز باید مستقل و با قراردادهای نسخه‌دار پذیرفته شوند.
- بازبینی امنیتی مستقل SSRF، DNS rebinding، redirect و TLS در Issue #52 باقی است.
- پذیرش عملیاتی Windows، چند worker و بازیابی end-to-end همچنان لازم است.
- manifest ماژول Research همچنان `standalone = false` است؛ این تغییر به‌تنهایی استقلال عملیاتی آن را تأیید نمی‌کند.

### وضعیت پذیرش کل پروژه

- هر ۱۷ manifest همچنان `standalone = false` هستند.
- Full Test Suite و Full Project Acceptance عمداً اجرا نشدند و در CI با وضعیت Skip باقی ماندند.
- اجرای تست‌های مستقل همهٔ ماژول‌ها جایگزین پذیرش عملیاتی استقلال آن‌ها نیست.
- اجرای پس از ادغام روی `main` جداگانه در حال انجام است؛ نتایج نهایی آن باید قبل از اعلام موفقیت پس از ادغام ثبت شوند.



---

## بازبینی مجدد وضعیت — ۲۰۲۶-۱۲-۲۰

### مبنای دقیق

- شاخه: `main`
- commit بررسی‌شده: `33be3cfe97d71098af7c7de36294d3349f292596`
- PR #1050 (جداسازی آداپتور Research از Host) ادغام شده است.
- PR #1051 (به‌روزرسانی مستند وضعیت) ادغام شده است.
- PR #1048 نیز ادغام شده است؛ merge commit آن `648fa10c42d073f71a2b5e065fb6143b5dc96680` است.
- در زمان این بازبینی هیچ PR بازی در مخزن گزارش نشد.

### کنترل مستقل manifestها

هر ۱۷ فایل `app/modules/*/module.toml` مستقیماً از همین commit خوانده شد. مقدار `standalone = false` برای هر ۱۷ ماژول تأیید شد؛ بنابراین تعداد ماژول‌های دارای استقلال عملیاتی تأییدشده همچنان **۰ از ۱۷** است. این مقدار نباید برای نمایش پیشرفت، بدون شواهد پذیرش تغییر کند.

### وضعیت CI پس از ادغام روی همین commit

| Workflow | نتیجه |
|---|---|
| Task Runtime Standalone | موفق |
| Dependency Audit | موفق |
| Tests / Change-Based selection | موفق |
| CodeQL Security Analysis | موفق |
| Autonomous Codex Engineering | ناموفق؛ GitHub برای این اجرا هیچ jobی ایجاد نکرده است |

در workflow تست، Full Test Suite ویندوز و Full Project Acceptance اجرا نشدند. این تصمیم مطابق سیاست پذیرش پروژه است و تا اثبات استقلال عملیاتی تمام ۱۷ ماژول ادامه دارد. شکست Autonomous Codex Engineering در این اجرا به‌تنهایی علت ریشه‌ای را مشخص نمی‌کند؛ چون هیچ jobی ایجاد نشده، نباید آن را به خطای کد، runner یا تنظیم خاصی نسبت داد. بررسی علت آن جداگانه باقی است.

### وضعیت Change-Based Testing

سیاست انتخاب تست در `.github/workflows/tests.yml` تغییرات را بر اساس مسیرهای تغییر‌یافته شناسایی و دامنه تست را برای ماژول‌های متأثر و وابستگی‌های مستقیم گسترش می‌دهد. اجرای Full Test Suite در این workflow عمداً غیرفعال نگه داشته شده است. این سیاست باید پوشش تست هدفمند را حفظ کند و برای تغییرات مشترک، دیتابیس، امنیت و UI کنترل‌های مرتبط را اجرا کند؛ هیچ تستی نباید صرفاً برای سبز شدن CI حذف یا تضعیف شود.

### جمع‌بندی اجرایی

- وضعیت کد: توسعه و سخت‌سازی ماژول‌ها ادامه دارد؛ موفقیت تست‌های مستقل به‌عنوان تکمیل استقلال عملیاتی ثبت نمی‌شود.
- وضعیت مستندات: این الحاقیه اکنون وضعیت PRهای #1048، #1050 و #1051 و شواهد CI روی commit مبنا را ثبت می‌کند.
- موارد مسدودکننده کلیدی: پذیرش عملیاتی Windows و چندپردازه، recovery واقعی، مالکیت و سازگاری migrationها، قراردادهای نسخه‌دار و cutover مصرف‌کنندگان Host، بازبینی امنیتی مستقل Issue #52، و دروازه‌های پذیرش Issue #290.
- محدودیت اجرا: در این بازبینی فقط خواندن مخزن و ثبت مستندات انجام شد؛ هیچ Full Test Suite اجرا نشد و هیچ ادعایی درباره پذیرش عملیاتی محلی/میزبان هدف مطرح نمی‌شود.

# وضعیت پروژه — بازبینی ۲۰۲۶-۱۲-۲۰ پس از PR #1053

## مبنای بازبینی

- مخزن: `cognitive-kernel/Personal-AI-assistant`
- شاخه: `main`
- commit مبنا: `5936ec1a4f090de3984bc2cdf0b8cd44708865fc`
- درخت مخزن: ۱٬۸۰۴ فایل tracked؛ درخت Git در زمان بازبینی کامل بود و truncated نبود.
- PR باز: صفر؛ PR #1053 ادغام شده است.
- Issueهای باز اصلی: #52 (بازبینی امنیتی مستقل) و #290 (پذیرش نهایی و UI).
- استقلال عملیاتی: ۰ از ۱۷؛ هر ۱۷ manifest در این commit مقدار `standalone = false` دارند.
- Full Test Suite و Full Project Acceptance عمداً اجرا نشده‌اند و تا استقلال کامل همه ماژول‌ها و ادغام آن‌ها در main اجرا نخواهند شد.

## تغییر تکمیل‌شده در این بازه

### PR #1053 — Platform Adapters

- عنوان: `fix(platform-adapters): reject databases newer than the package schema`
- PR: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1053
- Head بررسی‌شده: `5769565bf96aee50419c3cfe3feed995ae7903cc`
- Merge commit: `5936ec1a4f090de3984bc2cdf0b8cd44708865fc`
- اصلاح: وقتی بسته هیچ migrationای تعریف نکرده است، schema پشتیبانی‌شده نسخه صفر تلقی می‌شود؛ دیتابیسی که migration اعمال‌شده جدیدتر دارد رد می‌شود.
- Regression test: `test_platform_adapters_rejects_applied_schema_when_package_has_no_migrations`
- Exact-head PR checks: ۲۲ کنترل؛ ۱۴ موفق، ۸ مورد عمداً skipped، بدون failure یا pending. Windows storage regressions نیز با موفقیت تمام شد.
- Full Test Suite و Full Project Acceptance به‌صورت skipped باقی ماندند.

## CI پس از ادغام

در زمان ثبت این snapshot، کنترل‌های post-merge روی SHA بالا هنوز در حال اجرا بودند؛ نتیجه نهایی آن‌ها نباید از وضعیت PR استنتاج شود.

- ۲۰ check-run مشاهده شد: ۱۰ موفق، ۷ skipped، ۴ در حال اجرا و صفر failure.
- کنترل‌های در حال اجرا:
  - `windows-storage-regressions` — fault injection مالکیت checkpoint/recovery روی Windows در حال اجرا بود.
  - `Analyze Python and JavaScript` — CodeQL در حال اجرا بود.
  - `Task Runtime clean install and isolated tests (Windows)` — در حال اجرا بود.
  - `dashboard-smoke` — آزمون مرورگر واقعی در حال اجرا بود.
- Platform Adapters clean-install و isolated tests روی Linux و Windows موفق شدند.
- Task Runtime clean-install و isolated tests روی Linux و Windows موفق شدند.
- تست‌های مستقل Platform Adapters و Legacy schema registry Host orchestration موفق شدند.
- Full Test Suite ویندوز و Full Project Acceptance عمداً skipped شدند.

## وضعیت ماژول‌ها

تمام ۱۷ ماژول هنوز در حال توسعه و فاقد تأیید استقلال عملیاتی هستند. تست بسته مستقل یا clean-install به‌تنهایی استقلال را اثبات نمی‌کند.

| ماژول | وضعیت | موارد باقی‌مانده اصلی |
|---|---|---|
| ai_learning | در حال انجام | Host/legacy schema cutover، browser/worker recovery، بازبینی امنیتی مستقل #52 |
| autonomous_engineering | در حال انجام | استقلال orchestration، مالکیت state/checkpoint و recovery واقعی |
| chat | در حال انجام | مالکیت conversation schema و حذف Host dependencies |
| cloud_quota | در حال انجام | Host consumer cutover، قراردادها و پذیرش کامل provider CLI |
| cloud_resources | در حال انجام | قراردادهای HTTP و Host consumer cutover |
| experience | در حال انجام | قراردادهای Sandbox/Task Runtime و جداسازی route/DB integration |
| knowledge | در حال انجام | انتقال داده، migration/rollback و مالکیت task |
| learning | در حال انجام | legacy schema، task ownership و reviewer contract |
| llm_runtime | در حال انجام | provider integration، compatibility adapter و امنیت |
| platform_adapters | در حال انجام | consumer compatibility و پذیرش عملیاتی Windows/PowerShell؛ اصلاح رد schema آینده در #1053 ادغام شد |
| programming | در حال انجام | استقلال ابزارها و تکمیل قراردادهای Sandbox |
| quality | در حال انجام | Host consumer، evaluation و integration |
| research | در حال انجام | peer integration و بازبینی SSRF/DNS/redirect/TLS |
| sandbox | در حال انجام | Task Runtime lease/checkpoint و پذیرش واقعی Docker |
| self_improvement | در حال انجام | جداسازی UI/Host composition و Docker consent acceptance |
| storage | در حال انجام | تمرین عملی Backup/Restore/Rollback |
| task_runtime | در حال انجام | Windows، multi-worker و end-to-end operational acceptance |

## کارهای انجام‌شده و ادغام‌شده در سابقه اخیر

- Migration ledger و schema validation برای Storage، Research، Cloud Quota، Cloud Resources، Platform Adapters و Programming سخت‌سازی شده‌اند؛ اصلاح Programming در #1048 و اصلاح Platform Adapters در #1053 ادغام شده‌اند.
- Ollama loopback boundary و redirect/proxy/response-size guardها پیاده‌سازی شده‌اند؛ بازبینی مستقل همچنان لازم است.
- تست‌های Windows/PowerShell، broker، checkpoint، process ownership و SQLite migration/restore موجودند و در CI هدفمند اجرا می‌شوند.
- Host adapter مربوط به Research از import مستقیم legacy chat/ollama مسیرها جدا شده و به APIهای عمومی Research منتقل شده است.
- Change-Based CI دامنه تست را از مسیرهای تغییرکرده و وابستگی‌های مستقیم انتخاب می‌کند؛ برای مسیرهای مشترک یا ناشناخته scope محافظه‌کارانه‌تر است.
- تست‌های مستقل ماژول‌ها و Host compositionهای مرتبط می‌توانند موازی اجرا شوند.
- تست‌های CodeQL، Dependency Audit، Browser E2E و Windows regressions در workflowهای جداگانه حفظ شده‌اند.

## کارهای باقی‌مانده سطح پروژه

1. **استقلال عملیاتی ۱۷ ماژول:** حذف runtime coupling بین ماژول‌ها و Host؛ انتقال مالکیت کد، تنظیمات، UI، dependencies، lifecycle، shutdown، cancellation، timeout و recovery به بسته مالک.
2. **مالکیت دیتابیس:** تکمیل migration runner و ledger خصوصی هر ماژول، schema fingerprint، ایجاد تازه، ارتقای ترتیبی، rollback تراکنشی و fail-closed برای schema ناشناخته. دیتابیس‌های توسعه‌ای خالی‌اند و در صورت نیاز می‌توان آن‌ها را در محدوده data directory مستندشده بازسازی کرد؛ مسیرهای خارج از محدوده پروژه حذف نشوند.
3. **قراردادهای نسخه‌دار:** ارتباط بین ماژول‌ها فقط از طریق HTTP، CLI/subprocess یا file exchange نسخه‌دار؛ حذف import مستقیم implementation ماژول دیگر.
4. **Host cutover:** Host فقط composition root باشد؛ handlerها، repositoryها، DB sessionها و task lifecycle در ماژول مالک اجرا شوند.
5. **پذیرش عملیاتی:** Windows واقعی، multi-process/multi-worker، lease/fencing، crash/restart، checkpoint recovery و Docker acceptance.
6. **بازیابی داده:** اجرای staging Backup/Restore/Rollback با شواهد قابل تکرار.
7. **امنیت:** Issue #52 باز است؛ بازبینی مستقل باید loopback/DNS/IPv4/IPv6، redirect/proxy، Origin/Host، SSRF، TLS، sandbox، secret redaction و مرزهای شبکه را بررسی و reviewer/commit/findings/retest را ثبت کند.
8. **امنیت GitHub:** Branch protection و Required Status Checks باید توسط مدیر مخزن فعال و سپس راستی‌آزمایی شوند. snapshot قبلی وضعیت `main.protected=false` را گزارش کرده بود؛ این مقدار در این بازبینی از API مدیریتی مجدداً تأیید نشده است.
9. **UI و دسترس‌پذیری:** پذیرش دستی RTL/LTR، responsive، keyboard/focus، contrast و Screen Reader؛ Browser E2E برای جریان‌های اصلی و حالت‌های loading/error/empty/destructive.
10. **کیفیت AI:** benchmark نسخه‌دار با digest مدل و تنظیمات ثابت، retrieval/provenance evidence و داوری انسانی فارسی/انگلیسی.
11. **پذیرش نهایی:** تکمیل تمام gateهای Issue #290 و ثبت شواهد exact-SHA در roadmap/scorecard.

## شکست مستقل Autonomous Engineering

- Workflow: `.github/workflows/autonomous-codex-engineering.yml`
- Run پس از ادغام #1053: https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50605389076
- SHA: `5936ec1a4f090de3984bc2cdf0b8cd44708865fc`
- GitHub نتیجه `failure` و تعداد jobها را صفر گزارش کرد.
- اجرای قبلی روی PR #1053 نیز با صفر job شکست خورده بود.
- علت ریشه‌ای از اطلاعات قابل مشاهده تعیین نشده است؛ نباید آن را به خطای کد، runner یا تنظیم خاصی نسبت داد.
- بررسی علت این workflow باقی است. هیچ workflow/security setting در این تغییر مستنداتی دستکاری نشده است.

## سیاست تست

| تغییر | تست الزامی |
|---|---|
| یک ماژول | تست همان ماژول، clean-install و وابستگی‌های مستقیم |
| کد/قرارداد مشترک | تست مصرف‌کنندگان متأثر و قراردادهای ارتباطی |
| دیتابیس | migration، schema compatibility، integrity، rollback و integration مرتبط |
| امنیت | تست‌های امنیتی و regression همان مرز، CodeQL و dependency audit در scope مربوط |
| UI/browser | browser E2E مرتبط، accessibility و RTL/LTR |
| پذیرش نهایی | Full Test Suite و Full Project Acceptance فقط پس از استقلال عملیاتی تمام ۱۷ ماژول و ادغام آن‌ها در main |

تست پوششی یا کنترل کیفیت نباید حذف یا تضعیف شود. Full Test Suite تا رسیدن به شرط استقلال کامل ۱۷ ماژول اجرا نخواهد شد.

## معیار اعلام تکمیل

هیچ ماژولی تا زمانی که clean install، اجرای مستقل بدون Host/peer implementation، مالکیت کامل DB/migrations، قراردادهای ارتباطی، recovery عملیاتی و تست‌های پذیرش آن با شواهد exact commit تأیید نشده‌اند، `standalone=true` نمی‌شود. پروژه نیز تا بسته شدن Issue #52 و #290 و تکمیل پذیرش‌های انسانی/میزبان، ۱۰۰٪ کامل اعلام نخواهد شد.

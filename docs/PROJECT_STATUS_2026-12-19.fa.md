# وضعیت جامع پروژه Personal-AI-assistant — 2026-12-19

**مبنای بررسی:** شاخه `main`، commit `8e552c7673672b9725a0818d85ff9bba5d4d553b` (ادغام PR #1023).
**وضعیت کلی:** پروژه در مرحله تکمیل استقلال عملیاتی ماژول‌ها و پذیرش نهایی است؛ آماده اعلام تکمیل یا انتشار نهایی نیست.

این سند snapshot جاری است. برای تاریخچه جزئی تغییرات به [Engineering Log](ENGINEERING_LOG.md)، [Roadmap Acceptance](ROADMAP_ACCEPTANCE.md) و [چک‌لیست استقلال ۱۷ ماژول](../Module%20separation%20documentation/MODULE_INDEPENDENCE_MASTER_CHECKLIST.md) مراجعه شود. در صورت تعارض snapshotهای قدیمی، وضعیت این سند و شواهد commit/CI جاری ملاک‌اند.

## 1. وضعیت GitHub و آخرین تغییر

- PR #1023 مستندات وضعیت جاری و backlog را پس از موفقیت تست‌های documentation-only، Markdown/link validation، import-cycle guard و Change-Based scope test در main ادغام کرد.
- exact-head PR #1023: `8a65eba401d36b1c194ee4b6dd211cf71a85c1b5`؛ merge commit: `8e552c7673672b9725a0818d85ff9bba5d4d553b`.
- Full Test Suite عمداً skipped ماند؛ هیچ ادعای اجرای آن وجود ندارد.

- آخرین commit اصلی: `8e552c7673672b9725a0818d85ff9bba5d4d553b`.
- PR #1022 و PR مستندسازی #1023 ادغام شده‌اند؛ در زمان بازبینی جاری PR باز دیگری وجود ندارد.
- Issueهای باز:
  - [#290 — برنامه پذیرش کل پروژه و UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)
  - [#52 — بازبینی امنیتی مستقل](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52)
  - [#769 — بازاعتبارسنجی کارهای PRهای قدیمی](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/769)
- Issue #769 حاوی snapshot قدیمی 2026-11-17 است؛ جدول PRهای آن نباید بدون مقایسه با main فعلی به‌عنوان backlog قطعی اجرا شود. هر مورد باید با diff فعلی و قابلیت‌های ادغام‌شده تطبیق داده شود.
- `main.protected=false` است و Required Status Checks در سطح GitHub enforce نمی‌شوند؛ فعال‌سازی Branch Protection نیازمند دسترسی مدیریتی repository است.

## 2. کارهای انجام‌شده و دارای شواهد

| حوزه | وضعیت انجام‌شده | مرز شواهد |
|---|---|---|
| تفکیک بسته‌ها | ۱۷ ماژول دارای manifest و بسته‌بندی مستقل هستند؛ ۱۷/۱۷ clean-install اختصاصی Linux و Windows ثبت شده است. | استقلال عملیاتی نهایی هنوز تأیید نشده است. |
| مالکیت Schema | هر ۱۷ manifest دارای `schema_version` صریح است؛ نسخه‌ها در چک‌لیست اصلی ثبت شده‌اند. | مالکیت migration، انتقال داده، rollback و Host cutover برای همه ماژول‌ها هنوز کامل نیست. |
| Legacy Learning schema registry | تست Host orchestration مستقل در PR #1020 موفق؛ ۳۰ تست schema registry موفق. | پذیرش repository-level؛ بررسی کپی دیتابیس عملیاتی فقط در صورت نیاز و با backup جداگانه. |
| CI مبتنی بر دامنه تغییر | workflow تست، تغییر مسیرها را طبقه‌بندی می‌کند؛ full suite در PRها غیرفعال است؛ تست‌های ماژولی/قراردادی و Windows حساس به تغییر انتخاب می‌شوند. | باید در تغییرات آینده مراقب پوشش dependency graph و مسیرهای ناشناخته بود؛ انتخاب محافظه‌کارانه نباید به کاهش تست منجر شود. |
| Task Runtime process supervisor | PR #1022 ادغام شد؛ worker خارجی opt-in، health/readiness، loopback-only probe، عدم استفاده از proxy، رد redirect، restart budget/backoff و shutdown/reap اضافه شدند. | پذیرش واقعی روی Windows هدف، multi-worker crash/restart و recovery lease/checkpoint در شرایط واقعی هنوز باز است؛ Host اکنون فقط embedded یا external mode را compose می‌کند و handlerهای in-process و maintenance callbackهای باقیمانده در manifest خالی‌اند. |
| UI و Browser E2E | Dashboard و مسیرهای اصلی UI، RTL/responsive، کنترل‌های عملیاتی و تست‌های Chromium در repository موجودند. | تست مرورگر جایگزین بازبینی دستی صفحه‌خوان، کنتراست، صفحه‌کلید و پذیرش مالک روی میزبان واقعی نیست. |
| امنیت شبکه و ورودی | کنترل‌های loopback/Host، Origin/Fetch Metadata، HTTPS/public-IP pinning، محدودیت پاسخ، timeout، proxy isolation و CodeQL در مسیرهای مربوط پیاده‌سازی و CI شده‌اند. | Issue #52 تا بازبینی مستقل و ثبت findings/disposition/retest باز می‌ماند؛ CodeQL سبز به معنی zero findings نیست. |
| Task durability و recovery | قراردادهای task، lease/fencing، محدودیت payload/checkpoint/result و چندین regression در main وجود دارند. | crash/restart چندفرایندی، بازیابی واقعی روی میزبان هدف و soak هنوز نیازمند evidence هستند. |
| Backup/restore | تست‌های integrity و snapshot در CI وجود دارند. | تمرین واقعی staging restore و rollback توسط اپراتور هنوز تأیید نشده است. |

### شواهد CI مربوط به PR #1022

تمام checkهای لازم برای دامنه تغییر در exact head `d1017e520cd5a9182251296055b035b5a80ea608` موفق شدند:
- ۱۷ تست مستقل ماژول و Host Compositionهای انتخاب‌شده: موفق.
- Task Runtime clean install/tests روی Linux و Windows: موفق.
- Windows storage regressions و تست اصلی انتخاب‌شده: موفق.
- Browser E2E، Dependency Audit، Module Isolation Audit و CodeQL: موفق.
- Full test suite و Full project acceptance عمداً `skipped` بودند؛ اجرا نشدند.

PR #1022 هیچ migration یا تغییر schema نداشت. تست‌های فرایند از processهای موقت و مسیرهای موقت SQLite استفاده کردند.

## 3. وضعیت استقلال ۱۷ ماژول

هر ۱۷ فایل `app/modules/*/module.toml` در main بررسی شده‌اند. همه `standalone = false` هستند. این تصمیم عمدی است و تا پاس‌شدن تمام معیارهای استقلال نباید تغییر کند.

| ماژول | وضعیت | موارد باقی‌مانده برای استقلال عملیاتی |
|---|---|---|
| `ai_learning` | در حال انجام | legacy schema و Host composition؛ قرارداد شبکه Ollama؛ recovery مرورگر/worker؛ اثبات مالکیت داده و cutover |
| `autonomous_engineering` | در حال انجام | انتقال orchestration و state/checkpoint lifecycle به ports مستقل؛ اثبات اجرای end-to-end و recovery بدون coupling به Host |
| `chat` | در حال انجام | انتقال legacy conversation schema و audit به migration متعلق به ماژول؛ Host consumer cutover |
| `cloud_quota` | در حال انجام | CLI در حالت active/unavailable/timeout؛ Host consumer؛ migration rollback؛ امنیت loopback |
| `cloud_resources` | در حال انجام | peer HTTP contracts؛ Host consumers؛ migration compatibility و rollback |
| `experience` | در حال انجام | peer contracts؛ Sandbox/Docker integration؛ Host route و DB integration |
| `knowledge` | در حال انجام | انتقال/rollback factual data؛ Host task ownership؛ امنیت شبکه source-index |
| `learning` | در حال انجام | Host legacy cutover؛ task ownership؛ Sandbox/Task Runtime ports؛ reviewer HTTP contract |
| `llm_runtime` | در حال انجام | Host compatibility adapters؛ legacy migration surface؛ provider integration و security |
| `platform_adapters` | در حال انجام | consumer compatibility؛ اعتبارسنجی واقعی PowerShell در Windows |
| `programming` | در حال انجام | قراردادهای Host/LLM Runtime/Task Runtime؛ اثبات مرز عدم اجرای کد |
| `quality` | در حال انجام | Host consumer؛ CLI/evaluation compatibility؛ اتصال و پذیرش integration gateها |
| `research` | در حال انجام | Host/peer integration؛ بازبینی SSRF/DNS/redirect/TLS و provenance |
| `sandbox` | در حال انجام | Task Runtime lease/checkpoint contract؛ consent migration؛ Docker operational acceptance |
| `self_improvement` | در حال انجام | Host UI composition؛ Sandbox consent؛ پذیرش عملیاتی Docker |
| `storage` | در حال انجام | consumer backup/restore؛ migration integration؛ بازیابی و rollback بین مصرف‌کنندگان |
| `task_runtime` | در حال انجام | supervisor در PR #1022 اضافه شد؛ هنوز multi-worker crash/restart، بازیابی lease/checkpoint در شرایط واقعی و پذیرش میزبان واقعی لازم است؛ manifest اعلام می‌کند task family in-process و Host maintenance callback باقیمانده‌ای وجود ندارد. |

**قاعده مشترک پذیرش:** برای هر ماژول باید lifecycle مستقل، shutdown/cancellation/timeout، failure injection و recovery، API نسخه‌دار و error contract، جداسازی config/secrets، health/logging/telemetry مستقل، مالکیت persistence/migration/backup/restore/rollback، نبود Host/sibling import و cycle، Host cutover برگشت‌پذیر، security review و مستندات نصب/اجرا/upgrade/recovery اثبات شوند.

## 4. کارهای در حال انجام در سطح پروژه

1. **استقلال ماژول‌ها:** تبدیل clean-install evidence به استقلال واقعی و انتقال مسئولیت‌های Host به ports/contracts.
2. **معماری و API:** تکمیل inventory قراردادهای API، خطاها، validation، logging/redaction و مالکیت داده.
3. **UI:** تکمیل parity گردش‌کارها و بازبینی دستی accessibility، RTL/LTR، کنتراست و صفحه‌کلید.
4. **Resilience:** تست crash/restart، multi-worker، lease/checkpoint، bounded resource و recovery روی Windows واقعی.
5. **CI:** حفظ Change-Based Testing و به‌روزرسانی dependency map؛ اجرای تست‌های مرتبط برای هر تغییر و جلوگیری از اجرای زودهنگام Full Suite.
6. **مستندات:** تطبیق Issue #769 با main فعلی و حذف snapshotهای منسوخ از مسیر تصمیم‌گیری.

## 5. کارهای باقی‌مانده و پذیرش بیرونی

| اولویت | کار | شرط بسته‌شدن |
|---|---|---|
| P0 | استقلال عملیاتی هر ۱۷ ماژول | تمام معیارهای checklist با evidence و Host cutover پاس شوند؛ manifest فقط پس از اثبات به true تغییر کند. |
| P0 | Issue #52 بازبینی امنیتی مستقل | reviewer مستقل، commit دقیق، هویت reviewer، findings/severity، disposition و retest ثبت شود. |
| P0 | Target-host Windows acceptance | نصب/اجرا با هویت و مجوز واقعی، Runner/Broker، Ollama/Codex، process recovery و workflowهای مجاز روی میزبان هدف ثبت شود. |
| P1 | Backup/restore/rollback عملیاتی | staging disposable restore، integrity، rollback و recovery rehearsal با گزارش اپراتور موفق شود. |
| P1 | Live model evaluation | مدل و digest ثابت، تنظیمات و dataset نسخه‌دار، retrieval/source evidence و گزارش اجرای واقعی ثبت شود. |
| P1 | Human adjudication | ارزیابی انسانی فارسی/انگلیسی برای صحت، منبع، عدم قطعیت، زبان و مقاومت prompt injection تکمیل شود. |
| P1 | Accessibility دستی | صفحه‌کلید کامل، focus، screen reader، contrast و RTL/LTR روی UI رندرشده بررسی و ثبت شود. |
| P1 | Issue #769 | هر PR قدیمی با main فعلی مقایسه؛ کار تکراری/منسوخ حذف و فقط gap واقعی با branch و PR تازه منتقل شود. |
| P2 | Branch protection | Required checks برای main توسط repository admin فعال شوند. |
| نهایی | Full Test Suite و Full Project Acceptance | فقط پس از تکمیل استقلال همه ماژول‌ها و ادغام همه تغییرات آن‌ها در main اجرا شوند. |

## 6. سیاست Change-Based Testing

سیاست فعلی workflow در `.github/workflows/tests.yml`:
- تغییر یک ماژول: تست ایزوله همان ماژول و dependencyهای مستقیم انتخاب‌شده توسط dependency scope.
- تغییر مشترک، workflow، فایل‌های پایه یا تغییر نامشخص: ماتریس ماژول‌های متأثر و قراردادهای Host/peer؛ اگر دامنه مشترک است همه ماژول‌ها انتخاب می‌شوند.
- تغییر DB/schema: migration، schema compatibility، integrity، rollback و integration مرتبط.
- تغییر امنیتی: regressionهای امنیتی مربوط، CodeQL و تست قراردادهای شبکه/ورودی مرتبط.
- تغییر Windows-sensitive: تست‌های Windows و storage regressionهای مرتبط.
- تغییر مستندات صرف: کنترل‌های مخزن و لینک‌ها؛ بدون اجرای Full Suite.
- Full Suite در PRها تا زمان تحقق دروازه نهایی خاموش می‌ماند. این سیاست پوشش تست را حذف نمی‌کند؛ فقط اجرای تست را به دامنه تغییر محدود می‌کند.
- تست‌های مستقل ماژول‌ها در CI قابل اجرا به‌صورت موازی هستند.

در PR #1022 فایل مشترک workflow تغییر کرد؛ به همین دلیل ماتریس هر ۱۷ ماژول و Host Compositionهای مرتبط انتخاب شد و موفق بود. دو job مربوط به Full Suite/Full Project Acceptance در آن اجرا `skipped` شدند.

## 7. دروازه نهایی انتشار

- [ ] استقلال عملیاتی ۱۷/۱۷ ماژول اثبات شده و در main ادغام شده است.
- [ ] همه manifestها فقط بر اساس evidence معتبر به `standalone=true` تغییر کرده‌اند.
- [ ] قراردادها و migrationهای بین ماژول‌ها سازگارند؛ cycle و import غیرمجاز وجود ندارد.
- [ ] Issue #52 با بازبینی مستقل و remediationهای لازم بسته شده است.
- [ ] target-host، crash/recovery، soak و backup/restore/rollback پذیرفته شده‌اند.
- [ ] UI parity و accessibility دستی تأیید شده است.
- [ ] live-model benchmark و human adjudication تکمیل شده‌اند.
- [ ] Required CI checks روی exact final SHA موفق‌اند.
- [ ] سپس Full Test Suite و Full Project Acceptance روی همان نقطه کنترل اجرا و نتیجه مستند می‌شود.
- [ ] فقط بعد از عبور از تمام دروازه‌ها تصمیم انتشار گرفته می‌شود.

**تصمیم فعلی:** پروژه کامل یا آماده انتشار اعلام نمی‌شود. Full Test Suite تا تحقق شرط کاربر اجرا نخواهد شد. هیچ نتیجه CI قدیمی به commit جدید تعمیم داده نمی‌شود.

# وضعیت جاری پروژه — بازبینی 2026-12-19

> این بخش snapshot فعلی است؛ جزئیات قدیمی‌تر در تاریخچه پایین سند نگهداری شده‌اند.

**مبنای کد جاری:** `main` در commit `1120aebd6f90eb9952a04c16e860e3cfb84d4b58` (ادغام PR #1047).

**وضعیت استقلال:** **۰ از ۱۷ ماژول** از نظر عملیاتی تأیید شده‌اند. هر ۱۷ فایل `module.toml` هنوز `standalone=false` دارند. تست بسته مستقل و clean-install به‌تنهایی معیار استقلال عملیاتی کامل نیستند.

تا تکمیل استقلال عملیاتی همه ۱۷ ماژول و ادغام تغییراتشان در `main`، Full Test Suite و Full Project Acceptance اجرا نمی‌شوند.

## آخرین تغییرات ادغام‌شده

| PR | تغییر | نتیجه |
|---|---|---|
| #1034 | اعتبارسنجی fail-closed Migration Ledger در Storage | ادغام‌شده |
| #1035 | محدودکردن Ollama به endpointهای loopback در HTTP/HTTPS | ادغام‌شده |
| #1036 | تست کشف PowerShell و capability probe در Linux/Windows | ادغام‌شده |
| #1037 | اصلاح تزریق محیط خالی در Platform Adapters | ادغام‌شده |
| #1038 | سخت‌سازی اعتبارسنجی Host authority در Cloud Quota API | ادغام‌شده |
| #1039 | تست regression برای timeout کلاینت OCI | ادغام‌شده |
| #1040 | اصلاح newline فایل config تست OCI | ادغام‌شده |
| #1041 | تست خطای شروع Kaggle CLI و جداسازی environment | ادغام‌شده |
| #1042 | تست خطای شروع OCI CLI و عدم افشای جزئیات حساس | ادغام‌شده |
| #1043 | تست مرزهای preflight در OCI و Kaggle CLI | ادغام‌شده |
| #1044 | اعتبارسنجی دقیق Migration Ledger و Schema در Research، تشخیص drift و rollback اتمی | ادغام‌شده |
| #1045 | اعتبارسنجی دقیق Migration Ledger و Schema در Cloud Quota، تشخیص drift و rollback اتمی | ادغام‌شده |
| #1046 | اعتبارسنجی ساختار Migration Ledger در Cloud Resources | ادغام‌شده |\n| #1047 | اعتبارسنجی ساختار Migration Ledger در Platform Adapters | ادغام‌شده |

## وضعیت PRهای باز

- PR [#1048 — اعتبارسنجی ساختار Migration Ledger در Programming](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1048) باز است و هنوز ادغام نشده.
- روی head PR #1048: Programming Standalone Linux/Windows، تست مستقل Programming، Legacy schema registry Host orchestration، Module Isolation Audit، Dependency Audit و Tests موفق شده‌اند. CodeQL و Browser E2E هنوز در حال اجرا هستند.
- Full Test Suite و Full Project Acceptance عمداً skipped مانده‌اند.
- PR #1047 با commit `1120aebd6f90eb9952a04c16e860e3cfb84d4b58` ادغام شد؛ تمام کنترل‌های هدفمند روی head PR سبز بودند. CI پس از merge روی push به‌علت اجرای commit مستندات بعدی بخشی لغو شد؛ Task Runtime/Platform Adapters Standalone و Dependency Audit موفق شدند، Browser E2E هنوز در حال اجرا بود و Tests/CodeQL لغو شدند. موفقیت کامل CI پس از merge فرض نمی‌شود.
- workflow مستقل `autonomous-codex-engineering` در pushهای اخیر با failure پایان یافته؛ علت از شواهد موجود مشخص نیست و به تست‌های ماژول نسبت داده نمی‌شود.
- بازبینی خودکار Codex برای PR #1047 به‌دلیل اتمام سهمیه تکمیل نشد؛ این مورد تأیید بازبینی کد محسوب نمی‌شود.
- Full Test Suite و Full Project Acceptance تا استقلال کامل هر ۱۷ ماژول اجرا نمی‌شوند.

## وضعیت استقلال و کارهای باقی‌مانده

| ماژول | وضعیت | مهم‌ترین مانع باقیمانده |
|---|---|---|
| ai_learning | در حال انجام | Host/legacy schema cutover، browser/worker recovery و بازبینی مستقل امنیت #52 |
| autonomous_engineering | در حال انجام | استقلال orchestration و state/checkpoint lifecycle |
| chat | در حال انجام | انتقال مالکیت conversation schema و Host cutover |
| cloud_quota | در حال انجام | Host consumer، migration/rollback و تکمیل پذیرش provider CLI |
| cloud_resources | در حال انجام | قراردادهای HTTP و Host consumer cutover |
| experience | در حال انجام | قراردادهای Sandbox/Task Runtime و Host route/DB integration |
| knowledge | در حال انجام | انتقال داده، migration/rollback و مالکیت task |
| learning | در حال انجام | رفع موانع Legacy Schema، task ownership و reviewer contract |
| llm_runtime | در حال انجام | provider integration، compatibility adapter و امنیت |
| platform_adapters | در حال انجام | consumer compatibility و پذیرش واقعی PowerShell در Windows؛ سخت‌سازی Ledger در PR #1047 |
| programming | در حال انجام | استقلال ابزارها و قراردادهای Sandbox |
| quality | در حال انجام | Host consumer و evaluation/integration |
| research | در حال انجام | Host/peer integration و بازبینی SSRF/DNS/redirect/TLS |
| sandbox | در حال انجام | Task Runtime lease/checkpoint و Docker acceptance |
| self_improvement | در حال انجام | جداسازی UI/Host composition و Docker consent/acceptance |
| storage | در حال انجام | تمرین عملیاتی Backup/Restore/Rollback |
| task_runtime | در حال انجام | پذیرش Windows واقعی، multi-worker و end-to-end contracts |

### کارهای سطح پروژه که هنوز بسته نشده‌اند

1. اثبات استقلال عملیاتی، lifecycle، shutdown/cancellation/timeout و recovery برای هر ۱۷ ماژول.
2. تکمیل مالکیت مستقل Schema، Migration، انتقال داده و rollback.
3. تکمیل Host cutover و قراردادهای ارتباطی نسخه‌دار و قابل بازگشت.
4. پذیرش واقعی Windows، multi-worker و crash/restart روی میزبان هدف.
5. تمرین staging برای Backup/Restore/Rollback.
6. بازبینی امنیتی مستقل Issue #52؛ اصلاح loopback در #1035 جایگزین reviewer مستقل نیست.
7. تکمیل UI و بازبینی دستی RTL/LTR، صفحه‌کلید، کنتراست و Screen Reader.
8. ارزیابی زنده مدل‌ها و داوری انسانی کیفیت پاسخ.
9. فعال‌سازی و راستی‌آزمایی Branch Protection و Required Status Checks؛ آخرین وضعیت API در زمان این بازبینی `main.protected=false` است.
10. تکمیل معیارهای پذیرش Issue #290.

### سیاست تست قطعی

- تغییر ماژول: تست همان ماژول و وابستگی‌های مستقیم.
- تغییر مشترک: تست تمام مصرف‌کنندگان و قراردادهای ارتباطی مرتبط.
- تغییر دیتابیس: Migration، سازگاری Schema، انتقال داده و rollback/integration مرتبط.
- تغییر امنیتی: تست امنیتی و regression همان مرز.
- تست‌های مستقل ماژول‌ها می‌توانند موازی اجرا شوند.
- **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام تغییرات مربوطه در main اجرا نمی‌شوند.**

---

## وضعیت PR #1042 و CI

- PR [#1042 — پوشش خطای شروع OCI CLI](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1042) با روش squash ادغام شد.
- merge commit: `3666810b09fe67845462548e6f26a5b37bbd4678`.
- فایل تغییرکرده: `app/modules/cloud_quota/tests/domain/test_oci_quota.py`. تست، `OSError` هنگام شروع OCI CLI را شبیه‌سازی می‌کند و تبدیل آن به خطای امن `OciQuotaClientError` را بدون افشای مسیر/میزبان بررسی می‌کند.
- روی head PR، Cloud Quota standalone Linux/Windows، Cloud Quota isolated، Cloud Resources isolated، Legacy schema registry Host orchestration، Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E و تست‌های workflow با scope انتخاب‌شده موفق شدند.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند.
- Codex review به علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست کد است و نه تأیید بازبینی مستقل.
- جستجوی workflowهای push روی merge SHA در زمان ثبت این snapshot هیچ run قابل مشاهده‌ای برنگرداند؛ بنابراین CI پس از ادغام **نامشخص/بدون run قابل مشاهده** است و موفق فرض نمی‌شود.

## وضعیت استقلال و کارهای باقی‌مانده

| ماژول | وضعیت | مهم‌ترین مانع باقیمانده |
|---|---|---|
| ai_learning | در حال انجام | Host/legacy schema cutover، browser/worker recovery و بازبینی مستقل امنیت #52 |
| autonomous_engineering | در حال انجام | استقلال orchestration و state/checkpoint lifecycle |
| chat | در حال انجام | انتقال مالکیت conversation schema و Host cutover |
| cloud_quota | در حال انجام | Host consumer، migration/rollback و تکمیل پذیرش provider CLI |
| cloud_resources | در حال انجام | قراردادهای HTTP و Host consumer cutover |
| experience | در حال انجام | قراردادهای Sandbox/Task Runtime و Host route/DB integration |
| knowledge | در حال انجام | انتقال داده، migration/rollback و مالکیت task |
| learning | در حال انجام | رفع موانع Legacy Schema، task ownership و reviewer contract |
| llm_runtime | در حال انجام | provider integration، compatibility adapter و امنیت |
| platform_adapters | در حال انجام | consumer compatibility و پذیرش واقعی PowerShell در Windows |
| programming | در حال انجام | استقلال ابزارها و قراردادهای Sandbox |
| quality | در حال انجام | Host consumer و evaluation/integration |
| research | در حال انجام | Host/peer integration و بازبینی SSRF/DNS/redirect/TLS |
| sandbox | در حال انجام | Task Runtime lease/checkpoint و Docker acceptance |
| self_improvement | در حال انجام | جداسازی UI/Host composition و Docker consent/acceptance |
| storage | در حال انجام | تمرین عملیاتی Backup/Restore/Rollback |
| task_runtime | در حال انجام | پذیرش Windows واقعی، multi-worker و end-to-end contracts |

### کارهای سطح پروژه که هنوز بسته نشده‌اند

1. اثبات استقلال عملیاتی، lifecycle، shutdown/cancellation/timeout و recovery برای هر ۱۷ ماژول.
2. تکمیل مالکیت مستقل Schema، Migration، انتقال داده و rollback.
3. تکمیل Host cutover و قراردادهای ارتباطی نسخه‌دار و قابل بازگشت.
4. پذیرش واقعی Windows، multi-worker و crash/restart روی میزبان هدف.
5. تمرین staging برای Backup/Restore/Rollback.
6. بازبینی امنیتی مستقل Issue #52؛ اصلاح loopback در #1035 جایگزین reviewer مستقل نیست.
7. تکمیل UI و بازبینی دستی RTL/LTR، صفحه‌کلید، کنتراست و Screen Reader.
8. ارزیابی زنده مدل‌ها و داوری انسانی کیفیت پاسخ.
9. فعال‌سازی و راستی‌آزمایی Branch Protection و Required Status Checks؛ آخرین وضعیت ثبت‌شده `main.protected=false` است.

### سیاست تست قطعی

- تغییر ماژول: تست همان ماژول و وابستگی‌های مستقیم.
- تغییر مشترک: تست تمام مصرف‌کنندگان و قراردادهای ارتباطی مرتبط.
- تغییر دیتابیس: Migration، سازگاری Schema، انتقال داده و rollback/integration مرتبط.
- تغییر امنیتی: تست امنیتی و regression همان مرز.
- تست‌های مستقل ماژول‌ها می‌توانند موازی اجرا شوند.
- **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام تغییرات مربوطه در main اجرا نمی‌شوند.**

---

---

## تاریخچه snapshotهای قبلی

## 1. وضعیت GitHub و آخرین تغییر

- PR #1023 مستندات وضعیت جاری و backlog را پس از موفقیت تست‌های documentation-only، Markdown/link validation، import-cycle guard و Change-Based scope test در main ادغام کرد.
- exact-head PR #1023: `8a65eba401d36b1c194ee4b6dd211cf71a85c1b5`؛ merge commit: `8e552c7673672b9725a0818d85ff9bba5d4d553b`.
- Full Test Suite عمداً skipped ماند؛ هیچ ادعای اجرای آن وجود ندارد.

- code baseline جاری: `ffe686fdd36cd10dbce007bfdd4400df8dc80056`؛ آخرین main HEAD برابر `fb0393eb1a2bf2659e28d656c04e3d3e810665f2` است.
- PRهای #1022 تا #1033 ادغام شده‌اند؛ PR #1032 تغییرات تست Storage و PR #1033 مستندات baseline را وارد `main` کردند. در بررسی 2026-12-19 هیچ PR بازی وجود نداشت.
- Issueهای باز: [#290 — برنامه پذیرش کل پروژه و UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) و [#52 — بازبینی امنیتی مستقل](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52). Issue #769 پس از تطبیق backlog با main بسته شده است.
- پذیرش عملیاتی باقی‌مانده در Issue #290 و بازبینی مستقل امنیت در #52 پیگیری می‌شود.

- PR #1024 در merge commit `0da8f5e824771f7903e253d5ea7dbecafa21b492`، PR #1025 در `66d362991f508fc5009139a5c2ae54e5d1c8843a`، PR #1026 در `658115bfc6d35451edc48f4bc69374c180b21b40`، PR #1027 در `c1f2fbba11bba8a5533933f37251d51f5be125c3` و PR #1028 در `2501c7cb08d938e879ba385e8e5c6b1b02d57cc9` ادغام شدند.
- PR #1025 تمام checkهای دامنه تغییر را پاس کرد: تست‌های مستقل ۱۷ ماژول، Host Compositionها، AI Learning standalone در Linux و Windows (هرکدام ۲۴۶ تست)، Windows storage regressions، Browser E2E، CodeQL، Dependency Audit و Module Isolation Audit. Full Test Suite و Full Project Acceptance عمداً skipped ماندند.
- خروجی Module Isolation Audit در exact head PR #1025: ۱۸۰۰ فایل tracked، صفر فایل بدون مالک، صفر parse error، صفر candidate cross-module edge، صفر legacy module-to-host edge، صفر module boundary violation و ۱۷ database contract بدون failure؛ ۳۴۴ Host composition edge همچنان نشان‌دهنده وجود composition در سطح Host است، نه استقلال عملیاتی نهایی.
### نتیجه نهایی بازتطبیق Issue #769 با main جاری
- **#744 — حفظ candidateهای متناقض:** مسیر فعلی Learning از حذف مخرب evidence جلوگیری می‌کند؛ lifecycle و تست‌های جدید و ابزار repair برای legacy candidateها در main موجودند. بازیابی رکوردهای قدیمی فقط وقتی ممکن است که evidence/hash معتبر باقی مانده باشد؛ داده‌ای که قبلاً بدون منبع قابل بازیابی پاک شده باشد تضمین‌شده نیست.
- **#743 — URL parsing و redaction:** اصلاح authority خالی، پورت خالی، IPv6 zone و عدم ذخیره جزئیات خام خطاهای DNS/HTTP در PR #1025 ادغام شد.
- **#745 — API contract inventory:** ابزار `scripts/export_api_contract_inventory.py` و تست آن در main موجود است و در CI اجرا می‌شود.
- **#747 — lease/fencing:** fencing و regression در `tests/test_task_lease_fencing.py` وجود دارد؛ پذیرش crash/restart چندworker و recovery عملیاتی در #290 باقی است.
- **#766 — Windows provisioning/ACL:** broker، provisioning و ACLهای کم‌دسترسی در معماری فعلی وجود دارند؛ تست‌های `tests/test_autonomous_engineering_windows_portability.py` و `tests/test_autonomous_engineering_state_broker.py` پوشش می‌دهند؛ پذیرش روی میزبان Windows واقعی در #290 باقی است.
- **#738 — positive integer API IDs:** `tests/test_api_contract_inventory.py` مقدار `integer_path_parameters_without_positive_minimum == 0` را الزام می‌کند؛ PR #1027 اجرای این تست را در CI هر PR اضافه کرد. قرارداد OpenAPI و اجرای CI تکمیل شده‌اند؛ تست HTTP runtime برای `0` و منفی فقط پوشش تکمیلی احتمالی است.
- **#752 — محدودیت پاسخ Ollama و Codex alias:** سقف پاسخ ۸ MiB در `app/modules/llm_runtime/adapters/ollama.py` و `transport.py` پیاده‌سازی شده؛ `app/modules/llm_runtime/tests/test_transport.py::test_request_json_enforces_response_limit` آن را تست می‌کند. بازیابی legacy Codex context alias نیز در `tests/test_startup_model_preflight.py` تست دارد؛ مورد از نظر کد و regression پوشش داده شده است.
- **#758 — عدم cold-load در VerifyOnly:** شاخه `if ($VerifyOnly)` در `verify_ollama_context.ps1` فقط model metadata و context تخصیص‌یافته را بررسی می‌کند؛ create/load/generate در شاخه غیر VerifyOnly قرار دارد. `tests/test_codex_smoke_diagnostics.py` guard را بررسی می‌کند؛ پذیرش process-level روی میزبان Windows در #290 باقی است.
- **#730 — adaptive context:** انتخاب context بر اساس metadata مدل، حافظه، وزن‌های loaded و KV cache در `app/modules/llm_runtime/domain/ollama_context.py` پیاده‌سازی شده و `tests/test_ollama_context.py` و `tests/test_ollama_model_metadata.py` پوشش می‌دهند؛ ارزیابی زنده مدل/سخت‌افزار و benchmark در #290 باقی است.
- به‌دلیل divergence شدید branchهای قدیمی از main، هیچ‌یک از PRهای بسته‌شده مستقیماً cherry-pick نمی‌شوند؛ فقط gapهای اثبات‌شده به تغییر تازه منتقل می‌شوند.

- `main.protected=false` است و Required Status Checks در سطح GitHub enforce نمی‌شوند؛ فعال‌سازی Branch Protection نیازمند دسترسی مدیریتی repository است.

## 2. کارهای انجام‌شده و دارای شواهد

| حوزه | وضعیت انجام‌شده | مرز شواهد |
|---|---|---|
| تفکیک بسته‌ها | ۱۷ ماژول دارای manifest و بسته‌بندی مستقل هستند؛ ۱۷/۱۷ clean-install اختصاصی Linux و Windows ثبت شده است. | استقلال عملیاتی نهایی هنوز تأیید نشده است. |
| مالکیت Schema | هر ۱۷ manifest دارای `schema_version` صریح است؛ نسخه‌ها در چک‌لیست اصلی ثبت شده‌اند. | مالکیت migration، انتقال داده، rollback و Host cutover برای همه ماژول‌ها هنوز کامل نیست. |
| Legacy Learning schema registry | تست Host orchestration مستقل در PR #1020 موفق؛ ۳۰ تست schema registry موفق. | پذیرش repository-level؛ بررسی کپی دیتابیس عملیاتی فقط در صورت نیاز و با backup جداگانه. |
| CI مبتنی بر دامنه تغییر | workflow تست، تغییر مسیرها را طبقه‌بندی می‌کند؛ full suite در PRها غیرفعال است؛ تست‌های ماژولی/قراردادی و Windows حساس به تغییر انتخاب می‌شوند. | باید در تغییرات آینده مراقب پوشش dependency graph و مسیرهای ناشناخته بود؛ انتخاب محافظه‌کارانه نباید به کاهش تست منجر شود. |
| Task Runtime process supervisor و crash recovery | PR #1022 supervisor خارجی را اضافه کرد؛ PR #1030 تست مستقل خروج ناگهانی process، بازیابی checkpoint، افزایش epoch و رد نوشتن worker قدیمی را اضافه و ادغام کرد. Linux/Windows standalone tests و ماتریس وابستگی‌های مستقیم موفق شدند. | پذیرش Windows target واقعی، multi-worker عملیاتی، end-to-end تمام task contractها و backup/restore عملیاتی همچنان باز است. |
| UI و Browser E2E | Dashboard و مسیرهای اصلی UI، RTL/responsive، کنترل‌های عملیاتی و تست‌های Chromium در repository موجودند. | تست مرورگر جایگزین بازبینی دستی صفحه‌خوان، کنتراست، صفحه‌کلید و پذیرش مالک روی میزبان واقعی نیست. |
| امنیت شبکه و ورودی | کنترل‌های loopback/Host، Origin/Fetch Metadata، HTTPS/public-IP pinning، محدودیت پاسخ، timeout، proxy isolation و CodeQL در مسیرهای مربوط پیاده‌سازی و CI شده‌اند؛ URL authority validation و redaction خطاهای شبکه در AI Learning نیز در PR #1025 اصلاح شد. | Issue #52 تا بازبینی مستقل و ثبت findings/disposition/retest باز می‌ماند؛ CodeQL سبز به معنی zero findings نیست. |
| Task durability و recovery | قراردادهای task، lease/fencing، محدودیت payload/checkpoint/result و چندین regression در main وجود دارند. | crash/restart چندفرایندی، بازیابی واقعی روی میزبان هدف و soak هنوز نیازمند evidence هستند. |
| Backup/restore | ماژول Storage فرمت کامل v3، snapshot اتمیک، checksum، SQLite integrity/foreign-key validation و restore مرحله‌ای بدون overwrite را پیاده‌سازی کرده است؛ تست‌های پایه موجودند. | PR #1032 تست‌های منفی/adversarial را اضافه کرد؛ Storage isolated: ۳۹ تست در Linux و ۳۹ تست در Windows موفق، clean-install هر دو سیستم‌عامل موفق، Windows SQLite migration/restore/staging cleanup موفق، Change-Based CI، CodeQL، Dependency Audit و Browser Smoke موفق. تمرین staging restore و rollback روی میزبان هدف همچنان باز است. |

### شواهد CI مربوط به PR #1025
- exact head: `8b302317dfe7b024dfeaa4787d2b3df86a9dd3fb`؛ merge commit: `66d362991f508fc5009139a5c2ae54e5d1c8843a`.
- ۱۷/۱۷ تست مستقل ماژول و تمام Host Compositionهای انتخاب‌شده: موفق.
- AI Learning standalone: ۲۴۶ تست در Linux و ۲۴۶ تست در Windows؛ clean install/core smoke هر دو سیستم‌عامل موفق.
- Windows storage regressions، Browser E2E، CodeQL، Dependency Audit، Module Isolation Audit و Change-Based test job: موفق.
- Full Test Suite و Full Project Acceptance عمداً skipped شدند.
- PR #1025 migration یا schema دیتابیس را تغییر نداد.
- تغییر CI مالکیت فایل، سند وضعیت پروژه را به Host نسبت داد و regression test برای جلوگیری از بازگشت فایل‌های بدون مالک اضافه کرد.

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
| `ai_learning` | در حال انجام | hardening اعتبارسنجی URL منابع در PR #1025 ادغام شد؛ legacy schema و Host composition، قراردادهای Ollama، recovery مرورگر/worker، اثبات مالکیت داده و cutover باقی است؛ بازبینی مستقل امنیتی #52 همچنان باز است |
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
| `storage` | در حال انجام | تست عملیاتی Backup/Restore/Rollback و integration با consumerها؛ تست‌های منفی و سازگاری فرمت‌های v1/v2/v3؛ پذیرش Windows target و staging restore واقعی |
| `task_runtime` | در حال انجام | supervisor و external worker در PR #1022؛ تست مستقل crash/recovery و fencing در PR #1030 با CI Linux/Windows موفق و در main ادغام شده‌اند. Host handler و maintenance callback باقیمانده‌ای در manifest ثبت نشده است؛ پذیرش Windows target واقعی، multi-worker عملیاتی و end-to-end task contracts باقی است. |

**قاعده مشترک پذیرش:** برای هر ماژول باید lifecycle مستقل، shutdown/cancellation/timeout، failure injection و recovery، API نسخه‌دار و error contract، جداسازی config/secrets، health/logging/telemetry مستقل، مالکیت persistence/migration/backup/restore/rollback، نبود Host/sibling import و cycle، Host cutover برگشت‌پذیر، security review و مستندات نصب/اجرا/upgrade/recovery اثبات شوند.

## 4. کارهای در حال انجام در سطح پروژه

1. **استقلال ماژول‌ها:** تبدیل clean-install evidence به استقلال واقعی و انتقال مسئولیت‌های Host به ports/contracts.
2. **معماری و API:** تکمیل inventory قراردادهای API، خطاها، validation، logging/redaction و مالکیت داده.
3. **UI:** تکمیل parity گردش‌کارها و بازبینی دستی accessibility، RTL/LTR، کنتراست و صفحه‌کلید.
4. **Resilience:** تست crash/restart، multi-worker، lease/checkpoint، bounded resource و recovery روی Windows واقعی.
5. **CI:** حفظ Change-Based Testing و به‌روزرسانی dependency map؛ اجرای تست‌های مرتبط برای هر تغییر و جلوگیری از اجرای زودهنگام Full Suite.
6. **مستندات:** تطبیق Issue #769 انجام شد؛ لینک و نتیجه نهایی در status و engineering log ثبت شده است.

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
| P1 | Issue #290 | پذیرش عملیاتی باقی‌مانده شامل Windows target-host، multi-worker recovery، benchmark، UI accessibility و ارزیابی انسانی/امنیتی تکمیل شود؛ Issue #769 بسته شده است. |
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


## 8. بازبینی تکمیلی روی HEAD مورخ 2026-12-19

**Exact main HEAD:** `ca315effb00c5b71905ec3fb17e5fab4c4645c50`  
**آخرین تغییر کد:** `fb0393eb1a2bf2659e28d656c04e3d3e810665f2` (PR #1032)  
**تغییر مستندات:** commit `ca315eff` — بدون تغییر کد اجرایی یا schema.

### وضعیت دقیق GitHub و CI روی HEAD

- PR باز: صفر.
- Issueهای باز: #290 (بستن دروازه‌های پذیرش و UI) و #52 (بازبینی امنیتی مستقل مرز شبکه Ollama).
- Workflow اصلی `tests` روی exact HEAD مستنداتی `ca315eff` با conclusion=success تمام شد؛ اجرای Full Test Suite انجام نشد.
- Task Runtime Standalone روی exact HEAD `ca315eff` با conclusion=success تمام شد.
- CodeQL و Dependency Audit روی exact HEAD `ca315eff` با conclusion=success تمام شدند.
- Independent Module Tests روی کد HEAD قبلی #1032، ماژول Storage و Host schema registry را با موفقیت تست کردند؛ Storage isolated در Linux و Windows موفق بود و full project acceptance عمداً skipped شد.
- Storage در PR #1032: ۳۹ تست مستقل Linux و ۳۹ تست مستقل Windows موفق؛ این شواهد فقط برای Storage و exact head همان PR معتبر است.
- Workflow `autonomous-codex-engineering` روی exact HEAD `ca315eff` با conclusion=failure ثبت شده است. Run ID برابر `50471357813` است؛ endpoint مربوط به jobs آرایه خالی برگرداند و لاگ قابل‌دسترسی نبود. علت failure از شواهد فعلی قابل تعیین نیست و نباید به خطای کد نسبت داده شود.
- Full Test Suite و Full Project Acceptance اجرا نشده‌اند؛ این وضعیت عمدی و مطابق شرط پذیرش پروژه است.

### طبقه‌بندی وضعیت کارها

**انجام‌شده با شواهد در مخزن/CI**
- ۱۷ بسته ماژولی، manifest، ساختار تست و workflowهای مستقل وجود دارند.
- Change-Based selector در `scripts/module_migration/test_scope.py` وابستگی‌های مستقیم و مصرف‌کنندگان مستقیم را از قراردادهای manifest انتخاب می‌کند؛ تست fail-closed برای manifest مفقود و انتخاب ناشناخته وجود دارد.
- تست‌های مستقل ماژول‌ها و چند Host composition در CI به‌صورت ماتریسی/موازی قابل اجرا هستند.
- Task Runtime supervisor، recovery checkpoint و fencing در main ادغام شده‌اند؛ Storage backup/restore v3 و تست‌های adversarial در main ادغام شده‌اند.
- کنترل‌های سریع API contract، import-cycle، Markdown، retrieval/claim benchmark، CodeQL و Dependency Audit در CI موجودند.

**در حال انجام**
- تبدیل استقلال بسته‌بندی و clean-install به استقلال عملیاتی واقعی برای تمام ۱۷ ماژول.
- انتقال کامل lifecycle، persistence، migration، secrets/configuration و task ownership از Host به مرزهای متعلق به هر ماژول.
- تثبیت قراردادهای HTTP/CLI/file exchange نسخه‌دار بین ماژول‌ها و حذف compatibility adapters پس از cutover.
- تکمیل UI parity و پذیرش دستی accessibility/RTL/LTR/keyboard/screen-reader/contrast.
- تکمیل پذیرش عملیاتی Windows target host، Runner/Broker، Ollama/Codex، crash/restart و multi-worker.
- اجرای تمرین عملیاتی staging restore و rollback برای Storage و مصرف‌کنندگان.
- تکمیل live model evaluation و human adjudication فارسی/انگلیسی.

**باقی‌مانده و مسدودکننده‌های پذیرش**
- همه ۱۷ manifest همچنان `standalone = false` هستند؛ هیچ ماژولی بر اساس صرف clean-install یا وجود تست مستقل، مستقل نهایی اعلام نمی‌شود.
- Issue #52 تا ثبت بازبینی مستقل، یافته‌ها، شدت، اصلاح و retest باز است.
- Issue #290 تا تکمیل پذیرش target-host، multi-worker/recovery، live evaluation، accessibility و human review باز است.
- Branch protection و Required Status Checks برای `main` هنوز enforce نشده‌اند.
- Full Test Suite و Full Project Acceptance تا استقلال ۱۷/۱۷ ماژول و ادغام همه تغییرات در `main` اجرا نمی‌شوند.

### اقدام‌های بعدی به ترتیب وابستگی

1. بررسی و رفع علت workflow شکست‌خورده `autonomous-codex-engineering` با دسترسی به job/log واقعی؛ فعلاً علت نامشخص است.
2. بازبینی گراف dependency و قراردادهای هر ماژول؛ برای هر PR فقط ماژول تغییرکرده، dependency مستقیم، مصرف‌کننده مستقیم و Host composition مربوط تست شود.
3. تکمیل cutover و مالکیت مستقل schema/migration/backup/restore هر ماژول، همراه با تست‌های مهاجرت و rollback در همان دامنه.
4. ثبت evidence پذیرش مستقل برای هر ماژول در چک‌لیست اصلی؛ فقط پس از تکمیل تمام شروط، manifest همان ماژول تغییر کند.
5. بستن Issueهای #52 و #290 و فعال‌سازی Required Checks.
6. پس از ادغام استقلال همه ماژول‌ها در main، اجرای Full Test Suite و Full Project Acceptance روی همان exact SHA.

**محدودیت تست حفظ‌شده:** هیچ Full Test Suite برای این بازبینی اجرا نشده است و تا اثبات استقلال عملیاتی ۱۷/۱۷ ماژول و ادغام همه تغییرات آن‌ها در `main` اجرا نخواهد شد.

### الحاقیه وضعیت پس از commit `ca315eff`

- `tests`: موفق — https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50471359125
- `CodeQL Security Analysis`: موفق — https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50471359171
- `Task Runtime Standalone`: موفق — https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50471359200
- `dependency-audit`: موفق — https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/50471359214
- `autonomous-codex-engineering`: ناموفق با Run ID `50471357813`؛ بدون job و log قابل‌دسترسی، علت نامشخص است.
- در بررسی مجدد GitHub: PR باز صفر؛ Issueهای باز #290 و #52.
- این الحاقیه صرفاً وضعیت CI و GitHub را به‌روز می‌کند؛ هیچ تست کامل یا تغییر کد/دیتابیس انجام نشده است.


---

## الحاقیه بازبینی مجدد — 2026-12-19

**مبنای دقیق این الحاقیه:** شاخه main در commit a0ead1c7c0b6bc1e677fb711b167613359d73077. آخرین تغییر کد ادغام‌شده پیش از این snapshot، PR #1032 با merge commit fb0393eb1a2bf2659e28d656c04e3d3e810665f2 است. این الحاقیه مستندات را تصحیح می‌کند و تغییری در کد یا دیتابیس ندارد.

### وضعیت جاری GitHub

- PR باز: [#1034 — اعتبارسنجی ساختار Migration Ledger در Storage](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1034).
- Issueهای باز: [#52 — بازبینی امنیتی مستقل](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) و [#290 — دروازه‌های پذیرش و UI](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290).
- هر ۱۷ ماژول هنوز standalone=false هستند؛ وجود بسته و تست مستقل به‌تنهایی استقلال عملیاتی را اثبات نمی‌کند.
- گردش‌کار autonomous-codex-engineering در exact head مربوط به PR #1034 نیز failure داده است؛ endpoint مربوط به Jobs خروجی قابل‌استفاده نداد و علت از شواهد در دسترس قابل تعیین نیست. این failure به تست‌های کد نسبت داده نمی‌شود.

### وضعیت تست PR #1034 در زمان ثبت

| کنترل | نتیجه |
|---|---|
| Storage Standalone | موفق |
| Storage Isolated Windows | موفق |
| Independent Module Tests | موفق |
| Module Isolation Audit | موفق |
| CodeQL | موفق |
| Dependency Audit | موفق |
| Browser E2E | موفق |
| تست‌های اصلی پروژه | موفق |
| Windows Storage Regression | در حال اجرا؛ هنوز نتیجه نهایی ثبت نشده |
| Full Test Suite | اجرا نشده؛ عمداً skipped |

PR #1034 تا موفقیت کامل تمام کنترل‌های مرتبط و پایان Windows Storage Regression نباید merge شود.

### تغییر کد پیشنهادی PR #1034

اعتبارسنجی جدول schema_migrations در Storage از بررسی صرف وجود چند ستون به اعتبارسنجی ساختار دقیق DDL گسترش یافته است. ستون اضافه، Index یا Trigger غیرمنتظره باعث رد fail-closed می‌شود. سه regression test برای این تغییر اضافه شده است. تست‌ها از دیتابیس SQLite موقت استفاده می‌کنند و به دیتابیس کاربر دست نمی‌زنند.

### محدودیت و قاعده تست

- تست‌های انتخاب‌شده بر اساس دامنه تغییر و وابستگی‌های مستقیم اجرا می‌شوند.
- تست‌های امنیتی، Migration و Schema فقط در تغییرات مربوط به خود فعال می‌شوند.
- Full Test Suite و Full Project Acceptance تا زمان استقلال عملیاتی و ادغام همه ۱۷ ماژول در main اجرا نمی‌شوند.
- پس از استقلال ۱۷/۱۷، کنترل نهایی Full Test Suite پیش از انتشار لازم است.
- Issue #52 فقط با بازبینی مستقل واقعی، ثبت reviewer/commit/findings/severity/disposition و شواهد retest قابل بستن است؛ سبز بودن CodeQL یا تست‌های پیاده‌سازی جایگزین این بازبینی نیست.

### وضعیت تکمیل

**انجام‌شده با شواهد:** ساختار ۱۷ بسته، manifestها، تست‌های مستقل و clean-install برای چندین ماژول، Change-Based CI، قراردادهای اولیه، task supervisor و recovery پایه، Storage backup/restore v3، کنترل‌های امنیتی پیاده‌سازی‌شده و CI خودکار.

**در حال انجام:** استقلال عملیاتی همه ماژول‌ها، انتقال مالکیت Schema و migration، حذف وابستگی‌های Host، پذیرش Windows واقعی و multi-process، integration قراردادها، تکمیل PR #1034 و مستندسازی شواهد هر ماژول.

**باقی‌مانده:** تست end-to-end تمام task typeها، migration/rollback و cutover تمام ماژول‌ها، تمرین staging backup/restore، بازبینی امنیتی مستقل #52، پذیرش UI و دسترس‌پذیری، ارزیابی زنده مدل‌ها، فعال‌سازی Branch Protection توسط مدیر مخزن و در نهایت Full Test Suite پس از استقلال ۱۷/۱۷.

**قاعده پیشروی:** ماژول‌ها به‌صورت مستقل و موازی تست می‌شوند؛ هیچ standalone=true بدون تکمیل معیارهای master checklist ثبت نمی‌شود. تست کامل پروژه پیش از موعد اجرا نخواهد شد.


---

## الحاقیه وضعیت پس از ادغام PR #1034 و #1035 — 2026-12-19

**مبنای این الحاقیه:** شاخه `main` در commit `4caee4a29cb7d53cc4773cb2f3cfce739be058e1`.

### تغییرات ادغام‌شده پس از snapshot قبلی

- PR #1034 با commit `a806fbda69c6889a4400b4b366ce33d4c9da26b3` ادغام شد. اعتبارسنجی Migration Ledger در Storage دقیق‌تر شد و ستون/Index/Trigger غیرمنتظره را fail-closed رد می‌کند؛ سه regression test مرتبط اضافه شد.
- PR #1035 با commit `4caee4a29cb7d53cc4773cb2f3cfce739be058e1` ادغام شد. در `app/modules/ai_learning/adapters/ollama.py` تمام endpointهای غیر-loopback، مستقل از HTTP یا HTTPS بودن scheme، رد می‌شوند. تست‌های `app/modules/ai_learning/tests/test_ollama_adapter.py` برای remote IPv4 HTTP، remote IPv4 HTTPS و remote hostname HTTPS اضافه/تکمیل شدند و فراخوانی opener شبکه پیش از رد endpoint کنترل می‌شود.

### شواهد تست PR #1035

- AI Learning isolated Linux: موفق.
- AI Learning isolated Windows: موفق.
- تست‌های اصلی پروژه و Independent Module Tests: موفق.
- Module Isolation Audit، Dependency Audit و CodeQL: موفق.
- Browser dashboard smoke/E2E: موفق.
- Full Test Suite و Full Test Suite (Windows): عمداً skipped؛ اجرا نشدند.
- PR #1035 بدون migration یا تغییر داده پایدار بود.

### وضعیت CI پس از ادغام

در لحظه ثبت این الحاقیه، commit جدید main برابر `4caee4a29cb7d53cc4773cb2f3cfce739be058e1` است و workflowهای push مربوط به آن در حال اجرا/صف هستند؛ از جمله تست‌های مستقل AI Learning و Task Runtime در Linux/Windows، package، dashboard smoke، CodeQL و dependency audit. نتیجه نهایی این runها هنوز ثبت نشده و نباید موفق فرض شود. PR بازی در مخزن مشاهده نشد.

### وضعیت استقلال و backlog

- هر ۱۷ فایل `app/modules/*/module.toml` همچنان `standalone = false` هستند؛ استقلال عملیاتی نهایی: **۰ از ۱۷ تأییدشده**.
- Issue #52 (بازبینی امنیتی مستقل) و Issue #290 (پذیرش کل پروژه/UI) همچنان موانع باز هستند. اصلاح loopback در PR #1035 بخشی از hardening است و جایگزین reviewer مستقل برای #52 نیست.
- Branch protection و Required Status Checks باید جداگانه با دسترسی مدیریتی فعال و verify شوند.
- موارد عملیاتی باز شامل Host cutover و حذف coupling، مالکیت کامل schema/migration/rollback، پذیرش Windows واقعی، multi-worker/crash recovery، تمرین staging backup/restore/rollback، accessibility دستی، live model evaluation و human adjudication هستند.
- علت workflow قدیمی `autonomous-codex-engineering` که پیش‌تر failure ثبت کرده بود، با شواهد قابل دسترس تعیین نشده است؛ علت آن نامشخص باقی می‌ماند و به تست‌های کد نسبت داده نمی‌شود.

### قاعده تست حفظ‌شده

Change-Based Testing بر اساس ماژول تغییرکرده، وابستگی‌های مستقیم، قراردادهای مشترک، migration/schema و سطح امنیتی اجرا می‌شود؛ تست‌های مستقل قابل موازی‌سازی هستند. **Full Test Suite و Full Project Acceptance تا زمانی که استقلال عملیاتی هر ۱۷ ماژول اثبات و تغییراتشان در main ادغام نشده، اجرا نمی‌شوند.** پس از آن، کنترل نهایی روی exact SHA پیش از انتشار انجام خواهد شد.


---

## الحاقیه وضعیت پس از ادغام PR #1036 — 2026-12-19

**مبنای دقیق:** `main` در commit `b9074f8f75f4c468f0c31f6ee53e9d266649a6a9`؛ این commit در GitHub به‌عنوان HEAD شاخه main تأیید شد.

### تغییر ادغام‌شده
- PR [#1036 — تست کشف PowerShell و capability probe](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1036) با روش squash ادغام شد.
- فایل جدید: `app/modules/platform_adapters/tests/test_windows_powershell.py`؛ شامل آزمون عدم کشف روی non-Windows، اولویت PowerShell Core، اجرای non-interactive بدون shell و با timeout، اعتبارسنجی خروجی probe و fallback در خطا/timeout.
- این PR فقط تست بود؛ کد runtime، schema و داده دیتابیس تغییر نکردند.
- commit ادغام: `b9074f8f75f4c468f0c31f6ee53e9d266649a6a9`.

### شواهد تست PR #1036
- Platform Adapters standalone Linux: `67 passed`.
- Platform Adapters standalone Windows: `67 passed`.
- Independent Module Tests، تست‌های اصلی، Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E: موفق روی head PR.
- Full Test Suite: عمداً اجرا نشد.
- بازبینی خودکار Codex کامل نشد؛ سرویس اعلام کرد سهمیه بازبینی تمام شده است. این مورد نه failure تست کد است و نه تأیید بازبینی مستقل.

### وضعیت CI پس از ادغام روی exact main SHA
در لحظه ثبت این الحاقیه، workflowهای push روی commit `b9074f8f75f4c468f0c31f6ee53e9d266649a6a9` هنوز queued بودند؛ بنابراین نتیجه آن‌ها نامشخص/در انتظار است و موفق فرض نمی‌شوند:
- `tests` — run 50475535809
- `CodeQL Security Analysis` — run 50475535860
- `Task Runtime Standalone` — run 50475535803
- `Independent Module Tests` — run 50475535845
- `Platform Adapters Standalone` — run 50475535847
- `dependency-audit` — run 50475535792
- `browser-e2e` — run 50475535798
- workflow `autonomous-codex-engineering` در run `50475534556` با failure تمام شد؛ اطلاعات job/log قابل اتکا برای تعیین علت در این بررسی در دسترس نبود. علت نامشخص است و به تست‌های کد نسبت داده نمی‌شود.

### وضعیت مخزن و استقلال
- PR باز: صفر (پس از ادغام #1036).
- Issueهای باز شناخته‌شده: #52 و #290؛ وضعیت بسته‌شدن آن‌ها در این الحاقیه تغییر نکرده است.
- استقلال عملیاتی: **۰ از ۱۷ تأییدشده**؛ هیچ مدرکی در این تغییر برای تغییر وضعیت manifestها وجود ندارد.
- تمام موارد باز قبلی در بخش‌های ۲ تا ۷ این سند همچنان معتبرند: Host cutover، مالکیت schema/migration/rollback، پذیرش Windows واقعی و multi-worker، تمرین staging backup/restore، accessibility دستی، live-model evaluation، human adjudication، بازبینی مستقل #52 و فعال‌سازی Required Checks.

### سیاست تست
تست‌های تغییرات بعدی همچنان باید مبتنی بر دامنه تغییر و وابستگی‌های مستقیم باشند. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.** runهای queued بالا نیز Full Suite محسوب نمی‌شوند؛ نتیجه هرکدام باید جداگانه پس از پایان بررسی و ثبت شود.


---

## الحاقیه وضعیت پس از ادغام PR #1037 — 2026-12-19

**مبنای تغییر کد:** merge commit در main برابر `ee10a65e3e8c3f754cc39b5c2c473d9c5ec53284`.

### تغییر ادغام‌شده
- PR [#1037 — اصلاح تزریق محیط خالی در Platform Adapters](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1037) با روش squash ادغام شد.
- در `app/modules/platform_adapters/adapters/windows_powershell.py` مقدار `environ={}` دیگر به‌عنوان محیط falsy تلقی نشده و به `os.environ` جایگزین نمی‌شود؛ فقط `None` باعث استفاده از محیط واقعی process خواهد شد.
- regression test در `app/modules/platform_adapters/tests/test_windows_powershell.py` تضمین می‌کند متغیر `WINDIR` میزبان به محیط تزریق‌شده خالی نشت نکند. کشف PowerShell Core از Registry همچنان مجاز است.
- تغییر دیتابیس یا schema وجود نداشت.

### شواهد تست PR #1037 روی head نهایی
- Platform Adapters standalone Linux: موفق.
- Platform Adapters standalone Windows: موفق.
- Independent Module Tests: موفق؛ scope انتخاب‌شده و تست‌های لازم موفق.
- تست‌های اصلی workflow: موفق.
- Windows Storage Regression: موفق.
- Module Isolation Audit، Dependency Audit، Browser E2E و CodeQL: موفق.
- Full Test Suite (Windows): عمداً skipped؛ اجرا نشد.
- Codex automated review به علت اتمام سهمیه سرویس تکمیل نشد؛ این مورد failure تست کد نیست و نباید به‌عنوان تأیید review ثبت شود.

### وضعیت پس از ادغام
- PR #1037 بسته و merged است؛ merge commit: `ee10a65e3e8c3f754cc39b5c2c473d9c5ec53284`.
- درخواست دریافت workflowهای push برای merge commit در زمان ثبت این الحاقیه هنوز هیچ runای برنگرداند؛ بنابراین CI پس از ادغام روی main **نامشخص/در انتظار مشاهده** است و موفق فرض نمی‌شود.
- آخرین نتیجه قابل اتکا برای این تغییر، CI موفق روی head خود PR است.
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ تغییر فوق معیارهای استقلال عملیاتی هیچ ماژولی را کامل نکرد.
- Issue #52 (بازبینی امنیتی مستقل) و #290 (پذیرش نهایی و UI) همچنان موانع ثبت‌شده قبلی هستند.

### سیاست تست
Change-Based Testing و تست موازی ماژول‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**


---

## الحاقیه وضعیت پس از ادغام PR #1038 — 2026-12-19

**مبنای تغییر:** PR [#1038 — مرز امنیتی API ماژول Cloud Quota](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1038) با روش squash ادغام شد.
- merge commit: `99e6666351eb2dfd693eae9c0a0b7eac0d6adfea`.
- در `app/modules/cloud_quota/api/security.py` اعتبارسنجی authority خام هدر Host اضافه شد: authority خالی/نامعتبر، پورت malformed یا خارج از محدوده، userinfo و اجزای path/query/fragment رد می‌شوند؛ Host همچنان باید در allowlist محلی باشد.
- تست‌های مستقیم در `app/modules/cloud_quota/tests/api/test_security.py` loopback IPv4/IPv6، peer نامعتبر/غایب، Host غیرمحلی و malformed، Origin غیرهم‌مبدأ و bearer token اختیاری را پوشش می‌دهند.
- **این PR فقط تست نبود؛ کد runtime امنیتی و تست‌های regression را تغییر داد.** Migration، Schema و داده پایدار دیتابیس تغییر نکردند.

### شواهد CI روی head دقیق PR
- Cloud Quota standalone Linux و Windows: موفق.
- تست‌های اصلی workflow با scope انتخاب‌شده: موفق؛ Host startup integration و Full Test Suite عمداً skipped.
- Independent Module Tests: موفق؛ Cloud Quota و Cloud Resources و آزمون‌های legacy schema/Host orchestration انتخاب‌شده موفق؛ Full project acceptance skipped.
- Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E: موفق.
- هیچ Full Test Suite اجرا نشد.

### وضعیت پس از ادغام
- PR #1038 merged است؛ merge commit: `99e6666351eb2dfd693eae9c0a0b7eac0d6adfea`.
- درخواست فهرست workflowهای `push` برای همین merge SHA، در زمان بررسی هیچ runای برنگرداند؛ بنابراین CI پس از ادغام روی main **نامشخص/بدون run قابل مشاهده** است و موفق فرض نمی‌شود. شواهد سبز مربوط به head PR است.
- Codex review به علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست کد است و نه تأیید بازبینی مستقل.
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ هیچ manifest به `standalone=true` تغییر نکرد.
- Issue #52 (بازبینی امنیتی مستقل) و #290 (پذیرش نهایی/UI) همچنان باز و نیازمند پیگیری‌اند.

### سیاست تست حفظ‌شده
Change-Based Testing بر اساس ماژول تغییرکرده، وابستگی‌های مستقیم و قراردادهای مرتبط ادامه دارد؛ تست‌های مستقل موازی‌اند. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**


---

## الحاقیه وضعیت پس از ادغام PR #1039 — 2026-12-19

**مبنای تغییر:** PR [#1039 — تست timeout کلاینت OCI در Cloud Quota](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1039) با روش squash در main ادغام شد.
- merge commit: `f88c76a1851753e6efa2120bad32a345f8793dfc`.
- فایل تغییرکرده: `app/modules/cloud_quota/tests/domain/test_oci_quota.py`.
- regression test جدید بررسی می‌کند که `subprocess.TimeoutExpired` به خطای محدود و غیرحساس `OciQuotaClientError` با پیام timeout تبدیل شود.
- کد runtime، دیتابیس، Schema و داده پایدار تغییر نکردند.

### شواهد تست روی head دقیق PR
- Cloud Quota standalone Linux و Windows: موفق.
- تست‌های workflow با scope انتخاب‌شده: موفق.
- Independent Module Tests: Cloud Quota، Cloud Resources و Legacy schema registry Host orchestration انتخاب‌شده موفق؛ سایر compositionهای نامرتبط و Full project acceptance عمداً skipped.
- Module Isolation Audit، Dependency Audit، CodeQL و Browser dashboard smoke: موفق.
- Full Test Suite و Full Test Suite (Windows): عمداً skipped؛ اجرا نشدند.
- Codex automated review به علت اتمام سهمیه سرویس تکمیل نشد؛ این مورد failure تست کد نیست و تأیید review نیز محسوب نمی‌شود.

### وضعیت CI پس از ادغام
- PR #1039 بسته و merged است؛ merge commit: `f88c76a1851753e6efa2120bad32a345f8793dfc`.
- جستجوی workflowهای `push` روی همین SHA در زمان ثبت این الحاقیه هیچ run قابل مشاهده‌ای برنگرداند؛ بنابراین CI پس از ادغام روی main **نامشخص/بدون run قابل مشاهده** است و موفق فرض نمی‌شود. شواهد سبز مربوط به head PR هستند.

### وضعیت استقلال و backlog
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ PR #1039 فقط regression test اضافه کرد و معیار استقلال عملیاتی ماژولی را تکمیل نکرد.
- Issueهای #52 (بازبینی امنیتی مستقل) و #290 (پذیرش نهایی و UI) همچنان موانع ثبت‌شده‌اند.
- Host cutover، مالکیت کامل schema/migration/rollback، پذیرش Windows واقعی و multi-worker، تمرین staging backup/restore/rollback، دسترس‌پذیری دستی، ارزیابی زنده مدل‌ها و فعال‌سازی Branch Protection/Required Status Checks همچنان باقی‌اند.

### سیاست تست
Change-Based Testing و اجرای موازی تست‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**

---

## الحاقیه وضعیت پس از ادغام PR #1041 — 2026-12-19

**مبنای تغییر کد:** merge commit در main برابر `ef4b0c921587d58bd761d6366d603b40cd9f2db0`.

### تغییر ادغام‌شده
- PR [#1041 — پوشش خطای شروع CLI در Kaggle و جداسازی محیط](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1041) با روش squash ادغام شد.
- در `app/modules/cloud_quota/tests/adapters/test_kaggle_quota_client.py` تست regression اضافه شد تا `OSError` هنگام شروع Kaggle CLI به خطای امن `KaggleQuotaClientError` تبدیل شود و جزئیات مسیر/میزبان افشا نشود.
- تست موفقیت تقویت شد تا انتقال `KAGGLE_API_TOKEN` و عدم انتقال `UNRELATED_SECRET` در environment اثبات شود.
- هیچ runtime، schema، migration یا داده پایدار تغییر نکرد.

### شواهد تست روی head دقیق PR
- Cloud Quota standalone Linux و Windows: موفق.
- Tests workflow با scope انتخاب‌شده: موفق.
- Independent Module Tests: موفق؛ Cloud Quota، Cloud Resources و Legacy schema registry Host orchestration انتخاب‌شده موفق؛ Full project acceptance عمداً skipped.
- Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E: موفق.
- Full Test Suite و Full Test Suite Windows: عمداً skipped؛ اجرا نشدند.
- Codex review به علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست است و نه تأیید بازبینی مستقل.

### وضعیت CI پس از ادغام
- PR #1041 merged است؛ merge commit: `ef4b0c921587d58bd761d6366d603b40cd9f2db0`.
- workflowهای push روی merge commit در زمان ثبت این الحاقیه در صف بودند: Browser E2E، CodeQL، Tests، Cloud Quota Standalone، Dependency Audit، Task Runtime Standalone و Independent Module Tests. نتیجه نهایی پس از ادغام هنوز مشخص نیست و موفق فرض نمی‌شود.
- workflow مستقل `autonomous-codex-engineering` در run `50483167841` با failure پایان یافت؛ علت از داده‌های فعلی مشخص نیست و به تست‌های پروژه نسبت داده نمی‌شود.

### وضعیت استقلال و backlog
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ PR #1041 فقط پوشش regression در تست‌های Cloud Quota را تکمیل کرد.
- وضعیت PR #1041 از «باز» به «ادغام‌شده» تغییر کرد؛ PRهای #1034 تا #1041 همگی ادغام شده‌اند.
- Issue #52 (بازبینی امنیتی مستقل) و #290 (پذیرش نهایی/UI) همچنان موانع ثبت‌شده‌اند.
- Host cutover، مالکیت کامل schema/migration/rollback، پذیرش Windows واقعی و multi-worker، تمرین staging backup/restore/rollback، دسترس‌پذیری دستی، ارزیابی زنده مدل‌ها و فعال‌سازی Branch Protection/Required Status Checks همچنان باقی‌اند.

### سیاست تست
Change-Based Testing و اجرای موازی تست‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**


---

## الحاقیه وضعیت پس از ادغام PR #1043 — 2026-12-19

**مبنای تغییر:** PR [#1043 — پوشش مرزهای پیش‌اعتبارسنجی CLI در Cloud Quota](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1043) با روش squash در main ادغام شد.
- merge commit: `bd3b7ee6419107d42c78d65b264f25505943a33b`.
- فایل‌های تغییرکرده: `app/modules/cloud_quota/tests/domain/test_oci_quota.py` و `app/modules/cloud_quota/tests/adapters/test_kaggle_quota_client.py`.
- تست‌های OCI نبودن executable/config و timeout نامعتبر (۰، ۳۱، bool و float) را پیش از اجرای subprocess بررسی می‌کنند.
- تست‌های Kaggle نبودن executable و timeout نامعتبر را پیش از اجرای subprocess بررسی می‌کنند.
- این PR فقط پوشش تست را توسعه داد؛ runtime، دیتابیس، schema، migration و داده پایدار تغییر نکردند.

### شواهد CI روی head دقیق PR
- Tests workflow: موفق؛ تست‌های هدفمند اجراشده موفق.
- Cloud Quota Standalone Linux و Windows: موفق.
- Independent Module Tests: موفق؛ Cloud Quota، Cloud Resources و Legacy schema registry Host orchestration انتخاب‌شده موفق.
- Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E: موفق.
- Full Test Suite (Windows) و Full project acceptance suite: عمداً skipped.
- Codex review به علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست است و نه تأیید بازبینی مستقل.

### وضعیت پس از ادغام
- PR #1043 بسته و merged است؛ merge commit: `bd3b7ee6419107d42c78d65b264f25505943a33b`.
- در زمان ثبت این الحاقیه، برای event از نوع `push` روی merge SHA هیچ workflow قابل مشاهده‌ای برنگشت؛ بنابراین CI پس از ادغام روی main **نامشخص/بدون run قابل مشاهده** است و موفق فرض نمی‌شود. شواهد سبز مربوط به head PR هستند.
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ PR #1043 فقط پوشش regression در Cloud Quota را افزایش داد.
- Full Test Suite و Full Project Acceptance همچنان تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام تغییراتشان در main اجرا نمی‌شوند.


---

## الحاقیه وضعیت پس از ادغام PR #1044 — 2026-12-19

**مبنای کد:** merge commit در main برابر `7ffeb28c1cf2d6791119bdb1fe8f0c7334f5c8d7`.

### تغییر ادغام‌شده
- PR [#1044 — اعتبارسنجی Migration Ledger و Schema ماژول Research](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1044) با روش squash ادغام شد.
- فایل‌های تغییرکرده: `app/modules/research/infrastructure/database.py` و `app/modules/research/tests/test_database.py`.
- ساختار دقیق جدول migration ledger بررسی می‌شود؛ ستون، index و trigger غیرمنتظره رد می‌شوند.
- پیوستگی تاریخچه migration، checksum و تطابق schema واقعی با schema بازسازی‌شده از migrationهای ثبت‌شده بررسی می‌شود.
- rollback کامل در migration ناموفق و امکان retry سالم با تست regression پوشش داده شد.
- تست‌ها از فایل‌های SQLite موقت در pytest استفاده می‌کنند؛ داده پایدار کاربر تغییر نکرد.
- Full Test Suite و Full Project Acceptance عمداً اجرا نشدند.

### شواهد CI روی head دقیق PR
- Research Standalone Linux و Windows: موفق.
- Independent Module Tests: موفق؛ Research و وابستگی‌های مستقیم انتخاب‌شده موفق.
- Tests workflow، Module Isolation Audit و Dependency Audit: موفق.
- CodeQL Security Analysis و Browser E2E: موفق.
- Codex automated review به‌علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست است و نه تأیید review مستقل.

### وضعیت CI پس از ادغام
در زمان ثبت این الحاقیه، workflowهای push روی merge SHA شروع شده‌اند و هنوز queued بودند:
- Tests — run `50488730233`
- Independent Module Tests — run `50488730279`
- Dependency Audit — run `50488730245`
- CodeQL Security Analysis — run `50488730209`
- workflow مستقل `autonomous-codex-engineering` در run `50488729015` با failure پایان یافت؛ علت آن در این بررسی مشخص نشده و به تست‌های کد نسبت داده نمی‌شود.
نتیجه CI پس از merge تا پایان runها نامشخص است و موفق فرض نمی‌شود.

### وضعیت استقلال و backlog
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ تغییر Research به‌تنهایی معیار استقلال عملیاتی ماژول را کامل نمی‌کند.
- موانع هر ۱۷ ماژول و کارهای سطح پروژه در جدول‌های بالای سند ثبت شده‌اند.
- Issue #52 برای بازبینی امنیتی مستقل و Issue #290 برای پذیرش نهایی/UI همچنان از موانع ثبت‌شده‌اند.
- Host cutover، مالکیت کامل schema/migration/rollback، پذیرش Windows واقعی و multi-worker، تمرین staging backup/restore/rollback، دسترس‌پذیری دستی، ارزیابی زنده مدل‌ها و فعال‌سازی Branch Protection/Required Status Checks همچنان باقی‌اند.

### سیاست تست
Change-Based Testing و اجرای موازی تست‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**


---

## الحاقیه وضعیت پس از ادغام PR #1045 — 2026-12-19

**مبنای تغییر:** PR [#1045 — اعتبارسنجی Migration Ledger و Schema ماژول Cloud Quota](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1045) با روش squash در main ادغام شد.
- merge commit: `6d633bec789b683542b0e9da83531e9acd44e8e1`.
- فایل‌های تغییرکرده: `app/modules/cloud_quota/infrastructure/database.py` و `app/modules/cloud_quota/tests/infrastructure/test_database.py`.
- ساختار دقیق migration ledger بررسی می‌شود؛ ستون، index و trigger غیرمنتظره رد می‌شوند.
- پیوستگی تاریخچه، checksum و تطابق schema واقعی با schema بازسازی‌شده از migrationهای ثبت‌شده بررسی می‌شود.
- rollback کامل در migration ناموفق و امکان retry سالم با تست regression پوشش داده شد.
- schema version و تعریف migrationهای فعلی provider تغییر نکردند. تست‌ها از SQLite موقت در pytest استفاده می‌کنند.
- Cloud Quota Standalone Linux و Windows، Cloud Quota و Cloud Resources isolated، Legacy schema registry Host orchestration، Tests، Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E روی head PR موفق شدند.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند.
- Codex review به‌علت محدودیت سهمیه تکمیل نشد؛ این مورد نه failure تست است و نه تأیید بازبینی مستقل.
- CI پس از merge روی push برای SHA بالا در زمان ثبت این الحاقیه run قابل مشاهده نداشت؛ نتیجه نامشخص است.
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است؛ سخت‌سازی Migration Ledger به‌تنهایی استقلال عملیاتی Cloud Quota را ثابت نمی‌کند.

### سیاست تست
Change-Based Testing و اجرای موازی تست‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**



---

## الحاقیه وضعیت پس از ادغام PR #1047 — 2026-12-19

- PR [#1047 — اعتبارسنجی ساختار Migration Ledger در Platform Adapters](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1047) با روش squash در main ادغام شد.
- merge commit: `1120aebd6f90eb9952a04c16e860e3cfb84d4b58`.
- فایل‌های تغییرکرده: `app/modules/platform_adapters/infrastructure/database.py` و `app/modules/platform_adapters/tests/test_database.py`.
- ساختار دقیق جدول `module_schema_migrations` اعتبارسنجی می‌شود و ستون، index و trigger غیرمنتظره رد می‌شوند.
- تست‌های regression برای هر سه نوع دست‌کاری Ledger اضافه شدند. تست‌ها از SQLite موقت pytest استفاده می‌کنند؛ schema نسخه‌های فعلی و دادهٔ پایدار تغییر نکرده است.
- Platform Adapters Standalone Linux/Windows، تست‌های مستقل ماژول و Legacy schema registry Host orchestration، Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E، Tests، Windows storage regressions و commit-broker-package روی head PR موفق شدند.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند.
- CI پس از merge در آخرین بررسی: Platform Adapters Standalone و Browser E2E در صف بودند؛ workflow `autonomous-codex-engineering` failure داشت و علت آن هنوز مشخص نیست. موفقیت CI پس از merge را نباید فرض کرد.
- Codex review به علت quota usage limits تکمیل نشد.
- استقلال عملیاتی همچنان **۰ از ۱۷ تأییدشده** است. سخت‌سازی migration ledger به‌تنهایی استقلال عملیاتی Platform Adapters را ثابت نمی‌کند.

### سیاست تست
Change-Based Testing و اجرای موازی تست‌های مستقل حفظ می‌شود. **Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی هر ۱۷ ماژول و ادغام همه تغییرات آن‌ها در main اجرا نمی‌شوند.**

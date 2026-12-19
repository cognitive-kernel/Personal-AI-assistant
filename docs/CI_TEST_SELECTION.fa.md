# سیاست انتخاب دامنهٔ تست در CI

تاریخ: 2026-12-15

## هدف

اجرای Full Test Suite در میانهٔ تفکیک و ادغام ماژول‌ها ممنوع است. انتخاب تست باید از مسیرهای تغییرکرده و مرزهای مالکیت پیروی کند؛ مسیر ناشناخته یا تغییر مشترک، ماتریس همهٔ ماژول‌های متأثر و قراردادهای مشترک را فعال می‌کند، نه Full Suite. Full Suite فقط پس از مستقل‌شدن همهٔ ماژول‌ها و ادغام آن‌ها در `main` اجرا می‌شود.

## قواعد انتخاب تست

| دامنهٔ تغییر | تست‌های اجراشونده |
|---|---|
| فقط یک ماژول در `app/modules/<module>/**` | تست مستقل همان ماژول در `independent-module-tests.yml`؛ jobهای Host مربوط به آن ماژول در صورت وجود؛ تست‌های سریع قرارداد/benchmark در workflow اصلی؛ Full Suite لینوکس و ویندوز اجرا نمی‌شود. |
| تغییر ماژول Windows-sensitive | موارد بالا به‌علاوه Windows Storage/Runtime regressions. ماژول‌های فعلی این دسته: `autonomous_engineering`, `platform_adapters`, `storage`, `task_runtime`, `sandbox`, `llm_runtime`. |
| چند ماژول در یک PR | تست ایزولهٔ همهٔ ماژول‌های متأثر، Host composition و قراردادهای بین‌ماژولی؛ Full Suite تا دروازهٔ نهایی اجرا نمی‌شود. |
| تغییر در Host، API مشترک، bootstrap، تنظیمات، وابستگی‌های ریشه، تست‌های ریشه یا اسکریپت‌های عمومی | تست همهٔ ماژول‌های مصرف‌کننده، Host composition، قراردادهای مشترک و Windows regressions مرتبط؛ Full Suite deferred می‌ماند. |
| تغییر دیتابیس، schema registry یا migration | تست migration/schema/upgrade/integrity/backup/restore/rollback در محدودهٔ مالکیت متأثر و تمام مصرف‌کنندگان قرارداد؛ Full Suite deferred می‌ماند. |
| تغییر امنیتی یا مرز شبکه | تست‌های امنیتی و شبکه‌ای مرتبط، CodeQL، Dependency Audit و تست ماژول‌های متأثر؛ Full Suite فقط در دروازهٔ نهایی. |
| مسیر ناشناخته یا بدون مالک مشخص | انتخاب محافظه‌کارانهٔ همهٔ ۱۷ ماژول، قراردادها و بررسی‌های مشترک؛ Full Suite در میانهٔ ادغام اجرا نمی‌شود. |
| push به `main` در زمان ادغام میانی | فقط تست‌های هدفمند ماژول‌های متأثر، قراردادهای مشترک و Windows regressions مرتبط؛ Full Suite اجرا نمی‌شود. |
| پس از ادغام تمام ماژول‌ها در `main` و `standalone=true` شدن همه manifestها | ماتریس پذیرش مستقل همه ماژول‌ها و سپس Full Suite کامل لینوکس و ویندوز. اجرای دستی workflow پذیرش فقط روی `main` و پس از همین شرط مجاز است. |

## پیاده‌سازی در Workflowها

- `.github/workflows/tests.yml`: job به نام `scope` مسیرهای تغییر را از base/head دقیق مقایسه می‌کند و خروجی‌های `full` و `windows` را تعیین می‌کند. اگر base در دسترس نباشد یا مسیر تغییر ناشناخته باشد، انتخاب به ماتریس همهٔ ماژول‌ها و بررسی‌های مشترک بازمی‌گردد؛ Full Suite همچنان تا پذیرش نهایی deferred است.
- `.github/workflows/independent-module-tests.yml`: ماژول‌های تغییرکرده را تشخیص می‌دهد، هر بسته را خارج از checkout و بدون Host/ماژول‌های دیگر نصب و تست می‌کند، و برای Host adapterهای شناخته‌شده تست ترکیبی اجرا می‌کند.
- Full project acceptance در workflow مستقل فقط روی `main`، پس از ادغام تغییرات تفکیک همه ماژول‌ها و زمانی که تمام manifestها `standalone = true` باشند اجرا می‌شود؛ نه روی PR و نه روی شاخهٔ integration.
- CodeQL، Dependency Audit و Browser E2E workflowهای مستقل خود را دارند؛ این تغییر آن‌ها را حذف یا تضعیف نمی‌کند.
- روی pushهای میانی به `main`، workflow اصلی فقط تست‌های هدفمند را اجرا می‌کند. Full Suite تا زمانی که همه ماژول‌ها مستقل و تغییرات آن‌ها در `main` ادغام نشده‌اند، اجرا نمی‌شود.

## محدودیت‌ها و قواعد ایمنی

1. تست مستقل به معنی تأیید کامل ماژول نیست؛ مقدار `standalone = true` فقط پس از clean install، اجرای مستقل، قراردادهای API، مالکیت داده، migration/rollback و آزمون‌های عملیاتی مجاز است.
2. هر تغییر مشترک، چندماژولی یا ناشناخته باید تمام تست‌های ماژول‌های متأثر، قراردادها و کنترل‌های مشترک را اجرا کند؛ Full Suite فقط در دروازه پذیرش نهایی پس از ادغام همه ماژول‌ها در `main` و `standalone=true` شدن همه manifestها اجرا می‌شود.
3. تست‌های Windows فقط برای تغییرات حساس به Windows حذف نمی‌شوند؛ برای شش ماژول فهرست‌شده، Windows regressions همچنان اجرا می‌شود.
4. Full Suite در PR نهاییِ پذیرش استقلال ماژول‌ها و پس از ادغام روی `main` اجرا می‌شود.
5. این سیاست branch protection را فعال نمی‌کند. وضعیت محافظت شاخه باید جداگانه توسط مدیر مخزن تنظیم شود و CI لازم به‌عنوان required checks ثبت شود.

## معیار پذیرش این تغییر

- [ ] تغییر یک ماژول منفرد، تست همان ماژول را اجرا و Full Suite را skip کند.
- [ ] تغییر هم‌زمان دو ماژول، تست همه ماژول‌های متأثر و قراردادهای مشترک را فعال کند؛ Full Suite میانی اجرا نشود.
- [ ] تغییر در `app/db.py`، `app/main.py`، Host، تست ریشه، security یا workflow، تمام تست‌های مرتبط و کنترل‌های امنیتی را فعال کند؛ Full Suite تا دروازه نهایی deferred بماند.
- [ ] تغییر فقط Markdown، Full Suite را skip کند ولی لینک‌های مستندات بررسی شوند.
- [ ] تغییر ماژول Windows-sensitive، Windows regressions را اجرا کند.
- [ ] push میانی به `main` Full Suite را اجرا نکند؛ پس از ادغام همه ماژول‌ها و true شدن همه manifestها، push به `main` ماتریس همه ماژول‌ها و Full Suite نهایی را اجرا کند.
- [ ] هر خطا در تشخیص base/head باعث انتخاب Full Suite شود، نه skip شدن تست‌ها.
- [ ] Exact-head CI روی همین تغییر موفق شود.

Full Suite روی PR یا شاخهٔ integration اجرا نمی‌شود. workflow مستقل، پس از سبز بودن ماتریس همهٔ ماژول‌ها و Host/registry checks، فقط روی push یا اجرای دستی `main` و در صورت `standalone=true` بودن همهٔ manifestها Full Suite را اجرا می‌کند.


## تکمیل انتخاب وابستگی‌های مستقیم — 2026-12-16

PR #983 انتخاب‌گر را برای دنبال‌کردن وابستگی‌های مستقیم ماژول تغییرکرده تکمیل کرد و تست‌های مالکیت فایل‌های انتخاب‌گر را افزود. این اصلاح با موفقیت در main ادغام شد. تغییرات Task Runtime در PR #985 نیز با همین سیاست بررسی شدند: تست‌های مستقل ماژول، Task Runtime standalone، Module Isolation Audit، CodeQL، Dependency Audit، Browser E2E و تست‌های انتخاب‌شده موفق شدند؛ Full Suite عمداً اجرا نشد.

این سیاست نباید به skip کردن تست‌های قرارداد یا مصرف‌کنندگان مستقیم منجر شود. در تغییرات Host، registry، DB، schema، امنیت یا مسیر ناشناخته باید تمام دامنه‌های متأثر انتخاب شوند. Full Suite فقط پس از تکمیل استقلال همه ماژول‌ها و ادغام آن‌ها در main اجرا می‌شود.


## شواهد به‌روزرسانی‌شده — PRهای #987 و #988 (2026-12-16)

- PR #987: تست AST مرز Import برای Storage اضافه شد؛ تست‌های Storage و کنترل‌های هدفمند مرتبط موفق شدند.
- PR #988: Cloud Resources خارج از checkout و فقط از پوشهٔ خودش در Linux و Windows نصب و تست شد؛ core package بدون optional dependencies نیز import و دیتابیس موقت آن initialize شد.
- در PR #988، ماتریس تست مستقل ۱۷ ماژول و Host compositionهای تعریف‌شده، Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E و Windows regressions موفق شدند.
- Full Test Suite لینوکس/ویندوز و Full Project Acceptance عمداً skipped ماندند.
- به دلیل تغییر هم‌زمان workflow و مالکیت فایل‌ها، انتخاب CI محافظه‌کارانه بود و ماتریس همهٔ ماژول‌ها اجرا شد؛ این تست‌ها Full Test Suite محسوب نمی‌شوند.
- نتیجهٔ clean-install برای Cloud Resources هنوز مجوز تغییر standalone = false نیست؛ Host consumer review و پذیرش عملیاتی باید جداگانه تکمیل شوند.



## شواهد پس از PR #990 — 2026-12-16

- تغییر در `tests/test_module_http_integration.py` اکنون باعث اجرای `tests/test_main_startup.py` و `tests/test_module_http_integration.py` در workflow تست‌های هدفمند می‌شود.
- روی exact-head PR #990، تست‌های Host/HTTP integration، تست‌های common انتخاب‌شده، Dependency Audit، CodeQL، Module Isolation Audit و ماتریس Independent Module Tests موفق شدند.
- ماتریس ۱۷ ماژول در این PR به‌دلیل فایل تست مشترکِ فاقد mapping اختصاصی، محافظه‌کارانه همه ماژول‌ها را اجرا کرد. این پوشش اضافی است، نه اجرای Full Test Suite.
- Full Linux/Windows Test Suite و Full Project Acceptance اجرا نشدند و تا استقلال کامل همه ماژول‌ها و ادغام آن‌ها در main deferred می‌مانند.
- بهینه‌سازی بعدی: ثبت mapping صریح فایل‌های integration مشترک به ماژول‌های مالک/مصرف‌کننده و حفظ fallback محافظه‌کارانه برای فایل‌های واقعاً unmapped.


---

## شواهد و وضعیت پس از PRهای #992 تا #1002 — 2026-12-19

- PRهای #992 (Sandbox)، #993 (Storage)، #994 (Knowledge)، #995 (Learning)، #997 (AI Learning)، #1000 (Task Runtime)، #1001 (Cloud Quota) و #1002 (Experience) با تست‌های هدفمند ادغام شدند.
- برای ماژول‌هایی که workflow اختصاصی دارند، clean-install خارج از checkout روی Linux و Windows اجرا شد؛ تست‌های import boundary، packaging، Host composition یا migration متناسب با تغییر نیز اجرا شدند.
- CodeQL، Dependency Audit، Module Isolation Audit و Browser E2E مطابق دامنه هر PR حذف نشدند.
- در PRهای تغییر مالکیت/قرارداد مشترک، ماتریس مستقل ۱۷ ماژول به‌صورت محافظه‌کارانه اجرا شد. این کار Full Test Suite محسوب نمی‌شود.
- Full project acceptance و Full test suite لینوکس/ویندوز عمداً skipped باقی ماندند.
- PR #1002 با commit `2892b7b1fe8ad374a7ac36e4a1ec4fc0d39f079e` در main ادغام شد؛ کنترل‌های exact-head آن موفق بودند.
- در HEAD پس از #1002، هر ۱۷ فایل manifest همچنان `standalone = false` دارند. بنابراین شرط نهایی Full Suite هنوز برقرار نشده است.
- Full Suite تا تکمیل استقلال عملیاتی همه ۱۷ ماژول و ادغام همه تغییرات در `main` اجرا نخواهد شد؛ تست‌های هدفمند، امنیت، DB migrations، قراردادها و clean-install همچنان لازم‌اند.

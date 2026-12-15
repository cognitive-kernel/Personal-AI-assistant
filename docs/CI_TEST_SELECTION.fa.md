# سیاست انتخاب دامنهٔ تست در CI

تاریخ: 2026-12-15

## هدف

اجرای Full Test Suite برای هر تغییر کوچک لازم نیست. انتخاب تست باید از مسیرهای تغییرکرده و مرزهای مالکیت ماژول پیروی کند؛ اما هر مسیر ناشناخته یا تغییری که مرز مشترک را لمس کند باید به‌صورت محافظه‌کارانه به تست کامل منتهی شود.

## قواعد انتخاب تست

| دامنهٔ تغییر | تست‌های اجراشونده |
|---|---|
| فقط یک ماژول در `app/modules/<module>/**` | تست مستقل همان ماژول در `independent-module-tests.yml`؛ jobهای Host مربوط به آن ماژول در صورت وجود؛ تست‌های سریع قرارداد/benchmark در workflow اصلی؛ Full Suite لینوکس و ویندوز اجرا نمی‌شود. |
| تغییر ماژول Windows-sensitive | موارد بالا به‌علاوه Windows Storage/Runtime regressions. ماژول‌های فعلی این دسته: `autonomous_engineering`, `platform_adapters`, `storage`, `task_runtime`, `sandbox`, `llm_runtime`. |
| چند ماژول در یک PR | تست‌های ایزولهٔ همهٔ ماژول‌های انتخاب‌شده و Full Suite کامل؛ چون تغییر هم‌زمان چند مالک می‌تواند قرارداد بین‌ماژولی را تغییر دهد. |
| تغییر در Host، API مشترک، bootstrap، تنظیمات، وابستگی‌های ریشه، تست‌های ریشه، اسکریپت‌های عمومی یا مسیرهای نامشخص | Full Suite لینوکس و ویندوز، به‌علاوه Windows regressions. |
| تغییر دیتابیس، schema registry یا migration مشترک | Full Suite و تست‌های migration/restore/rollback مربوط؛ برای تغییرات ماژول‌محور، تست مستقل همان ماژول نیز اجرا می‌شود. |
| تغییر امنیتی یا مرز شبکه | Full Suite، CodeQL، Dependency Audit و تست‌های امنیتی/شبکه‌ای مربوط. |
| فقط مستندات Markdown | Full Suite و تست‌های Windows اجرا نمی‌شوند؛ نصب وابستگی‌ها، بررسی لینک‌های Markdown، بررسی import-cycle و benchmarkهای سریع workflow اصلی همچنان اجرا می‌شوند. |
| push به `main`، اجرای دستی workflow اصلی یا شاخهٔ پذیرش نهایی | Full Suite کامل لینوکس و ویندوز و Windows regressions. |

## پیاده‌سازی در Workflowها

- `.github/workflows/tests.yml`: job به نام `scope` مسیرهای تغییر را از base/head دقیق مقایسه می‌کند و خروجی‌های `full` و `windows` را تعیین می‌کند. اگر base در دسترس نباشد یا تغییر در دستهٔ شناخته‌شده و محدود قرار نگیرد، انتخاب به Full Suite بازمی‌گردد.
- `.github/workflows/independent-module-tests.yml`: ماژول‌های تغییرکرده را تشخیص می‌دهد، هر بسته را خارج از checkout و بدون Host/ماژول‌های دیگر نصب و تست می‌کند، و برای Host adapterهای شناخته‌شده تست ترکیبی اجرا می‌کند.
- Full project acceptance در workflow مستقل فقط پس از سبز بودن jobهای ایزوله و در زمان پذیرش نهایی اجرا می‌شود؛ روی PR عادی، تنها وقتی همهٔ manifestها `standalone = true` شده باشند فعال خواهد شد.
- CodeQL، Dependency Audit و Browser E2E workflowهای مستقل خود را دارند؛ این تغییر آن‌ها را حذف یا تضعیف نمی‌کند.
- روی push به `main`، workflow اصلی Full Suite را اجرا می‌کند تا وضعیت نهایی پس از ادغام بررسی شود.

## محدودیت‌ها و قواعد ایمنی

1. تست مستقل به معنی تأیید کامل ماژول نیست؛ مقدار `standalone = true` فقط پس از clean install، اجرای مستقل، قراردادهای API، مالکیت داده، migration/rollback و آزمون‌های عملیاتی مجاز است.
2. هر تغییر مشترک، چندماژولی یا ناشناخته باید به Full Suite برگردد. کاهش دامنهٔ تست بر اساس حدس یا صرفاً نام PR ممنوع است.
3. تست‌های Windows فقط برای تغییرات حساس به Windows حذف نمی‌شوند؛ برای شش ماژول فهرست‌شده، Windows regressions همچنان اجرا می‌شود.
4. Full Suite در PR نهاییِ پذیرش استقلال ماژول‌ها و پس از ادغام روی `main` اجرا می‌شود.
5. این سیاست branch protection را فعال نمی‌کند. وضعیت محافظت شاخه باید جداگانه توسط مدیر مخزن تنظیم شود و CI لازم به‌عنوان required checks ثبت شود.

## معیار پذیرش این تغییر

- [ ] تغییر یک ماژول منفرد، تست همان ماژول را اجرا و Full Suite را skip کند.
- [ ] تغییر هم‌زمان دو ماژول، Full Suite را فعال کند.
- [ ] تغییر در `app/db.py`، `app/main.py`، Host، تست ریشه، security یا workflow، Full Suite را فعال کند.
- [ ] تغییر فقط Markdown، Full Suite را skip کند ولی لینک‌های مستندات بررسی شوند.
- [ ] تغییر ماژول Windows-sensitive، Windows regressions را اجرا کند.
- [ ] push به `main`، Full Suite لینوکس و ویندوز را اجرا کند.
- [ ] هر خطا در تشخیص base/head باعث انتخاب Full Suite شود، نه skip شدن تست‌ها.
- [ ] Exact-head CI روی همین تغییر موفق شود.

تا تکمیل تست‌های exact-head، این سیاست در وضعیت «در حال اعتبارسنجی» است و نباید به‌عنوان پذیرش نهایی CI تلقی شود.

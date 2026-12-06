# ممیزی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۰۶

- شاخه: `refactor/independent-module-layout`
- SHA دقیق ممیزی: `ed1ed1ccf3a428bdb921161646900bbeca229b52`
- workflow ممیزی: [Module Isolation Audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47616367624)
- artifact ممیزی: `module-isolation-audit`، شناسهٔ `15973891198`
- workflow تست پروژه: [tests](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47616367592)
- ابزار بازتولید: `python scripts/module_migration/audit.py --output artifacts/module-isolation-audit.json`

## نتیجهٔ ممیزی در SHA جاری

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked در inventory | ۱٬۵۴۵ |
| فایل‌های Python تحلیل‌شده | ۱٬۲۴۷ |
| فایل‌های غیر Python در inventory | ۲۹۷ |
| فایل‌های بی‌مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| ورودی‌های صریح مالکیت در `file_ownership.json` | ۶۷۵ |
| فایل‌های ماژول‌مالک خارج از پوشهٔ ماژول | ۰ |
| ماژول‌های دارای `standalone = true` | ۰ از ۱۷ |
| یال‌های import تحلیل‌شده | ۶٬۳۴۳ |
| نقض import بین ماژول‌ها/Host در تعریف فعلی audit | ۰ |
| یال‌های Host composition به ماژول‌ها | ۲۶۶ |
| محل‌های dynamic import شناسایی‌شده | ۹۵ |
| تعداد فراخوانی‌های dynamic import | ۱۱۵ |
| dynamic importهای دارای target غیرقابل‌حل ایستا | ۲۹ |
| dynamic import حل‌نشده در کد ماژول | ۱ مورد، در allowlist بازبینی‌شده |
| محل‌های dynamic file loading | ۸ |
| file loading پویا با مسیر قابل‌حل و ثبت‌شده | ۰ |
| محل‌های حساس به مسیر فایل/runtime | ۵۳۶ |
| تعداد رخداد markerهای مسیر، DB، lock، checkpoint و lease | ۶٬۰۲۲ |
| خطاهای parse در فایل‌های Python | ۰ |
| فایل‌های UI داخل ماژول‌ها | ۲۱ |
| نقض مرز UI طبق قواعد فعلی audit | ۰ |
| قراردادهای ساختاری دیتابیس ماژول‌ها | ۱۷ از ۱۷ |
| خطاهای ساختاری قرارداد دیتابیس | ۰ |
| فایل‌های دامنه‌ای باقی‌مانده در Host طبق فهرست کاندیدهای بازبینی‌شده | ۰ |

## وضعیت مالکیت فایل‌ها

طبقه‌بندی tracked inventory:

| دسته | تعداد |
|---|---:|
| کد و سایر فایل‌ها | ۷۱۹ |
| تنظیمات | ۶۸ |
| مستندات | ۱۴۱ |
| تست‌ها | ۴۵۰ |
| Assets | ۲۳ |
| Scripts | ۱۳۸ |
| داده و fixture | ۶ |

هر ۱۷ ماژول دارای manifest، requirements و README مستقل است. تمام ۱۷ ماژول در این SHA دارای `standalone = false` هستند:

`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

## وضعیت CI در همین SHA

- workflow ممیزی استقلال: موفق؛ تست‌های `scripts/module_migration/tests/test_audit.py` و تولید artifact هر دو موفق.
- workflow تست پروژه: موفق؛ jobهای `Full test suite (Windows)`، `windows-storage-regressions`، `test` و `runner-python-package / package` موفق.
- موفقیت CI به معنی تأیید standalone نیست؛ آزمون‌های black-box نصب و اجرا در محیطی که Host و سایر ماژول‌ها در آن نصب نیستند باید برای هر ماژول مستقل و قابل ردیابی باشند.

## تفسیر و محدودیت ممیزی

۱. صفر بودن نقض import در این گزارش فقط نتیجهٔ گراف AST و طبقه‌بندی مالکیت فعلی است. این نتیجه به‌تنهایی نبود وابستگی در زمان اجرا، دسترسی به فایل، subprocess، reflection، plugin discovery، UI route، دیتابیس یا شبکه را اثبات نمی‌کند.

۲. از ۱۱۵ فراخوانی dynamic import، تعداد ۲۹ مورد target ایستای قابل‌حل ندارند. یک مورد در `app/modules/autonomous_engineering/__init__.py` با توضیح مشخص در allowlist قرار دارد؛ باید صحت فهرست exportهای مجاز و نبود مسیر خروج از package در تست runtime حفظ شود.

۳. هشت محل `spec_from_file_location` در تست‌ها وجود دارد که مسیر فایل از متغیر/عبارت runtime ساخته می‌شود؛ audit نتوانسته مسیر نهایی آن‌ها را در تحلیل ایستا resolve کند. این موارد باید در بررسی تست‌ها و path resolution به‌صورت جداگانه تأیید شوند.

۴. تعداد ۵۳۶ فایل دارای نشانه‌های حساس به مسیر و ۶٬۰۲۲ رخداد marker است. این فهرست شامل `__file__`، `Path.cwd()`، SQLite، lock، checkpoint، lease و سایر نشانه‌های filesystem/runtime است. این‌ها کاندید بررسی‌اند، نه الزاماً نقض؛ مسیر واقعی، مالک state و رفتار مهاجرت/rollback باید در سطح هر ماژول آزموده شود.

۵. ۲۶۶ یال Host composition به ماژول‌ها ثبت شده است. این یال‌ها ذاتاً مجازند، مشروط به اینکه فقط bootstrap و تزریق قرارداد عمومی باشند و منطق دامنه یا زیرساخت اختصاصی ماژول در Host باقی نمانده باشد.

۶. بررسی دیتابیس در این گزارش، وجود manifest، نام متغیر محیطی، مسیر پیش‌فرض، adapter و فایل تست را کنترل می‌کند؛ عدد ۱۷ از ۱۷ به‌تنهایی اجرای migration، rollback، حفظ داده یا استقلال واقعی دیتابیس را اثبات نمی‌کند.

۷. تعداد صفر فایل ماژول‌مالک بیرون پوشهٔ ماژول بر اساس `file_ownership.json` و قواعد فعلی classifier است. این عدد جایگزین بازبینی دستی مالکیت فایل‌های مبهم، workflowها، assets، اسکریپت‌های deployment و فایل‌های runtime نیست.

## گیت‌های باقی‌مانده پیش از standalone

- [ ] بازبینی runtime تمام ۲۹ dynamic import حل‌نشده و ۸ محل file loader.
- [ ] بازبینی ۵۳۶ محل path-sensitive، با تمرکز بر state، lock، checkpoint، cache، DB و مسیرهای نسبی.
- [ ] اثبات اینکه هر یک از ۲۶۶ یال Host composition فقط اتصال و bootstrap است.
- [ ] اجرای نصب package از پوشهٔ ماژول در پروژهٔ خالی، بدون نصب Host یا سایر ماژول‌ها.
- [ ] اجرای import، startup، API/CLI و تست‌های هر ماژول در subprocess مستقل.
- [ ] اثبات عدم استفاده از کد داخلی Host/Platform و سایر ماژول‌ها با آزمون‌های runtime و filesystem.
- [ ] آزمون ارتباط اختیاری در سه حالت مقصد فعال، غیرفعال و غیرقابل‌دسترس؛ شامل timeout و fallback.
- [ ] آزمون migration، rollback، backup/restore و حفظ کامل داده برای هر ماژول دارای state.
- [ ] ثبت خروجی تست مستقل هر ماژول و فعال کردن `standalone = true` فقط پس از سبز شدن تمام گیت‌های همان ماژول.

**تصمیم:** در SHA این گزارش هیچ ماژولی standalone تأیید نمی‌شود. هیچ تغییری به `main` منتقل نشود. این گزارش baseline بازتولیدپذیر مرحلهٔ ممیزی است، نه اعلام تکمیل استقلال.

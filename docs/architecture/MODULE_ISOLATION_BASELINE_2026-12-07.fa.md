# ممیزی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۰۷

- شاخه: `refactor/independent-module-layout`
- SHA دقیق ممیزی: `d22dcfd35d04ce6f43b4b51cfde8ef139ee651e7`
- Workflow: [Module Isolation Audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47738058677)
- Artifact: [module-isolation-audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47738058677/artifacts/16024676959)
- ابزار بازتولید: `python scripts/module_migration/audit.py --output artifacts/module-isolation-audit.json`

## نتیجهٔ ممیزی ایستا

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۵۷۱ |
| فایل‌های Python تحلیل‌شده در ریشه‌های اسکن | ۱٬۲۶۷ |
| ورودی‌های صریح مالکیت | ۶۷۸ |
| فایل بی‌مالک | ۰ |
| خطای manifest مالکیت | ۰ |
| فایل ماژول‌مالک خارج از پوشهٔ مالک | ۰ |
| یال‌های import ایستا | ۶٬۴۷۷ |
| نقض import بین ماژول‌ها/Host در classifier فعلی | ۰ |
| یال‌های Host composition | ۲۷۱ |
| فایل‌های دارای محل dynamic import | ۹۵ |
| فراخوانی‌های dynamic import | ۱۱۵ |
| targetهای پویا با حل‌نشدن ایستا | ۲۹ |
| target حل‌نشده در کد ماژول | ۱ مورد، allowlisted |
| target حل‌نشدهٔ تأییدنشده در کد ماژول | ۰ |
| محل‌های dynamic file loader | ۸، همگی در تست‌ها |
| dynamic file load شناسایی‌شده در کد ماژول | ۰ |
| محل‌های path-sensitive | ۵۴۲ |
| رخداد markerهای path/runtime | ۶٬۰۴۷ |
| فایل‌های UI داخل ماژول‌ها | ۲۵ |
| نقض مرز UI | ۰ |
| قراردادهای ساختاری دیتابیس | ۱۷ از ۱۷ |
| خطای ساختاری قرارداد دیتابیس | ۰ |
| فایل Legacy دامنه‌ای طبق classifier | ۰ |
| خطای parse | ۰ |

## مالکیت tracked inventory

| دسته | تعداد |
|---|---:|
| کد و سایر فایل‌ها | ۷۳۴ |
| تنظیمات | ۶۸ |
| مستندات | ۱۴۳ |
| تست‌ها | ۴۵۷ |
| Assets | ۲۵ |
| Scripts | ۱۳۸ |
| داده و fixture | ۶ |
| **جمع** | **۱٬۵۷۰** |

تمام ۱۷ ماژول دارای `module.toml`، `requirements.txt` و `README.md` هستند.

## وضعیت ادعاهای standalone

پنج ماژول در manifestهای پیش از این ممیزی `standalone = true` داشتند: `ai_learning`، `chat`، `cloud_quota`، `platform_adapters` و `storage`. در commit `4922934` هر پنج مورد به `false` تغییر یافتند، زیرا گیت‌های runtime، ارتباط اختیاری و migration/rollback هنوز کامل و اثبات نشده بودند.

در SHA این گزارش:
- تعداد ماژول‌های دارای `standalone = true`: صفر
- تعداد ماژول‌های دارای `standalone = false`: ۱۷

## تفسیر و محدودیت

۱. صفر بودن نقض import/UI فقط نتیجهٔ AST و classifier فعلی است و نبود وابستگی runtime، reflection، subprocess، مسیر پویا، دسترسی به فایل، شبکه یا state مشترک را اثبات نمی‌کند.

۲. از ۱۱۵ فراخوانی dynamic import، ۲۹ target به‌صورت ایستا resolve نشده‌اند. فقط یک مورد داخل کد ماژول است: lazy export نسبی Autonomous Engineering در `app/modules/autonomous_engineering/__init__.py` که در allowlist ثبت شده و باید با تست runtime محدود بودن آن به همان package حفظ شود.

۳. هشت محل `spec_from_file_location` در تست‌ها مسیر فایل را از عبارت runtime می‌سازند؛ audit آن‌ها را file load اجرایی ماژول تشخیص نداده است، اما مسیر تست‌ها باید در بازبینی جداگانه بررسی شود.

۴. ۵۴۲ محل path-sensitive شامل مسیرهای فایل، SQLite، state، lock، checkpoint و lease هستند. این‌ها کاندید بازبینی‌اند، نه لزوماً خطای قطعی.

۵. ۲۷۱ یال Host composition ذاتاً نقض نیستند، مشروط به اینکه فقط bootstrap و تزریق قرارداد عمومی باشند و منطق دامنه یا زیرساخت اختصاصی در Host نمانده باشد.

۶. ۱۷ از ۱۷ قرارداد دیتابیس از نظر ساختاری معتبرند؛ این شاخص جایگزین اجرای migration، rollback، backup/restore و اثبات حفظ داده نیست.

۷. تمام ۱۷ ماژول باید در محیط خالی نصب، import، اجرا و تست شوند. موفقیت تست‌های package در CI فقط بخشی از گیت‌های پذیرش است.

## گیت‌های باقی‌مانده

- [ ] بازبینی runtime تمام dynamic importها و file loaderها.
- [ ] بازبینی ۵۴۲ محل path-sensitive، شامل state، lock، cache، checkpoint و DB.
- [ ] اثبات اینکه ۲۷۱ یال Host composition صرفاً bootstrap/adapter هستند.
- [ ] نصب و اجرای مستقل هر ماژول از کپی پوشهٔ خودش در پروژهٔ خالی.
- [ ] تست قراردادهای اختیاری در حالت فعال، غیرفعال، timeout و unavailable.
- [ ] آزمون migration، rollback، backup/restore و حفظ داده.
- [ ] ثبت نتیجهٔ قابل‌بازتولید هر گیت و فعال کردن `standalone = true` فقط پس از سبز شدن تمام گیت‌های همان ماژول.

**تصمیم:** در این SHA هیچ ماژولی مستقلِ تأییدشده نیست. تغییرات فقط روی شاخهٔ مهاجرت انجام می‌شوند و تا عبور همهٔ گیت‌ها وارد `main` نمی‌شوند.

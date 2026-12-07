# ممیزی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۰۷

- شاخه: `refactor/independent-module-layout`
- SHA دقیق ممیزی: `85accbde779baf7a8b12cf1b7acf01bc1b22d8b2`
- Workflow: [Module Isolation Audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47739579532)
- Artifact: [module-isolation-audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47739579532/artifacts/16025122098)
- ابزار بازتولید: `python scripts/module_migration/audit.py --output artifacts/module-isolation-audit.json`

## نتیجهٔ ممیزی ایستا

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۵۷۶ |
| فایل‌های Python تحلیل‌شده در ریشه‌های اسکن | ۱٬۲۶۷ |
| ورودی‌های صریح مالکیت | ۶۷۹ |
| فایل بی‌مالک | ۰ |
| خطای manifest مالکیت | ۰ |
| فایل ماژول‌مالک خارج از پوشهٔ مالک | ۰ |
| یال‌های import ایستا | ۶٬۵۰۵ |
| نقض import بین ماژول‌ها/Host در classifier فعلی | ۰ |
| یال‌های Host composition | ۲۷۴ |
| فایل‌های دارای محل dynamic import | ۹۵ |
| فراخوانی‌های dynamic import | ۱۱۵ |
| targetهای پویا با حل‌نشدن ایستا | ۲۹ |
| target حل‌نشده در کد ماژول | ۱ مورد، allowlisted |
| target حل‌نشدهٔ تأییدنشده در کد ماژول | ۰ |
| محل‌های dynamic file loader | ۸، همگی در تست‌ها |
| dynamic file load شناسایی‌شده در کد ماژول | ۰ |
| محل‌های path-sensitive | ۵۴۲ |
| رخداد markerهای path/runtime | ۶٬۰۵۰ |
| فایل‌های UI داخل ماژول‌ها | ۲۵ |
| نقض مرز UI | ۰ |
| قراردادهای ساختاری دیتابیس | ۱۷ از ۱۷ |
| خطای ساختاری قرارداد دیتابیس | ۰ |
| کاندید وابستگی Host شناسایی‌شده با بازبینی دستی | ۸ |
| محل port تزریقی در کد Learning | ۲ |
| وابستگی manifest با transport=host-port | ۱ |
| خطای parse | ۰ |

## مالکیت tracked inventory

| دسته | تعداد |
|---|---:|
| کد و سایر فایل‌ها | ۷۳۶ |
| تنظیمات | ۶۸ |
| مستندات | ۱۴۳ |
| تست‌ها | ۴۶۰ |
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

## وابستگی‌های Host که هنوز باید حذف شوند

ممیزی تکمیلی اکنون این هشت محل را صریحاً دنبال می‌کند:

- `app/host/schema_registry.py`: تعریف schemaهای چند ماژول و هماهنگی انتقال دادهٔ بین ماژولی.
- `app/host/adapters/learning/service.py`: تزریق DB و سرویس‌های Host/ماژول‌های دیگر به Learning.
- `app/host/adapters/learning/capabilities.py`: تزریق DB و providerهای درون‌پردازه‌ای به Learning.
- `app/host/adapters/learning/chat_candidates.py`: فراخوانی مستقیم storage ماژول Knowledge.
- `app/host/adapters/learning/candidate_routes.py`: import مستقیم oracleهای دامنهٔ Knowledge.
- `app/host/adapters/knowledge/lifecycle.py`: تزریق Host و sibling-module objectها.
- `app/host/adapters/research/plan_tasks.py`: فراخوانی درون‌پردازه‌ای Chat و LLM Runtime.
- `app/host/adapters/autonomous_engineering/model_pull.py`: تزریق تنظیمات Ollama از Host به سرویس ماژول.

دو فایل ماژول Learning نیز هنوز portهای Host را مصرف می‌کنند: `application/ports.py` و `application/learning_service.py`. در `module.toml` همین ماژول، وابستگی `capability_database` با `transport = "host-port"` ثبت شده است. این سه مورد با قواعد معماری مجاز نیستند.

نکتهٔ مهم: metric قدیمی `host_domain_logic_candidates=0` فقط فهرست دو مسیر hard-coded را بررسی می‌کرد؛ بنابراین نبود coupling را اثبات نمی‌کرد. فهرست تکمیلی بالا اکنون در artifact ممیزی ثبت می‌شود و باید با انتقال به adapterهای مستقل HTTP/CLI/file از بین برود.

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

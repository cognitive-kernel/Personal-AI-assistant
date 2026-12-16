# ممیزی وضعیت تفکیک ماژول‌ها — ۱۶ دسامبر ۲۰۲۶

## دامنه و مبنای بررسی

- مخزن: cognitive-kernel/Personal-AI-assistant
- main: d9be0955c5c85b0a45ccbb394c8749e8cac93147
- شاخه تفکیک: refactor/independent-module-layout
- HEAD شاخه تفکیک: bc325006ee92fb2d6689fb8dd328ba917bc7387c
- درخت main: ۱٬۹۴۰ مسیر و ۱۷ پوشه ماژول در app/modules.

این گزارش snapshot وضعیت GitHub و مستندات است؛ ادعای ممیزی خط‌به‌خط همه فایل‌ها نیست. در این نوبت Full Test Suite اجرا نشده است. فقط نتایج CI موجود بررسی شده‌اند.

## جمع‌بندی

| موضوع | وضعیت |
|---|---|
| ساختار ۱۷ ماژول | پوشه‌های هر ۱۷ ماژول در app/modules وجود دارند؛ این به‌تنهایی استقلال را ثابت نمی‌کند. |
| تست مستقل | در checkهای شاخه تفکیک، هر ۱۷ job ماژولی نتیجه success داشته‌اند. |
| شاخه تفکیک | HEAD برابر bc325... دارای ۲۸ check موفق، ۱ skipped و ۱ failure است؛ CodeQL ناموفق است. |
| Full Suite در main | در آخرین SHA بررسی‌شده عمداً skipped است؛ اجرا نشده است. |
| Full Suite در شاخه تفکیک | در checkهای HEAD شاخه، job پذیرش کامل success گزارش شده است؛ این نتیجه جایگزین پذیرش نهایی و review امنیتی نیست. |
| وضعیت standalone | گزارش PR #905 اعلام می‌کند هر ۱۷ manifest مقدار standalone=false دارند؛ تا تکمیل معیارها همین وضعیت حفظ شود. |
| PRهای فعال | ۸ PR باز؛ تعدادی بر مبنای SHA قدیمی integration هستند و باید همگام شوند. |
| امنیت | CodeQL روی HEAD شاخه تفکیک failure دارد و بازبینی مستقل امنیتی هنوز لازم است. |

## وضعیت ۱۷ ماژول

تمام این پوشه‌ها در main وجود دارند:

| ماژول | وضعیت فعلی |
|---|---|
| ai_learning | PR #923 باز و Draft؛ تست مستقل گزارش‌شده موفق؛ موانع Schema/Host و شکست general tests باز |
| autonomous_engineering | تفکیک backend انجام شده؛ انتقال اسکریپت‌های باقیمانده، lifecycle و پذیرش Windows/Runner باز |
| chat | پوشه مستقل موجود؛ پذیرش نهایی قراردادها و مصرف‌کنندگان Host لازم |
| cloud_quota | PR #920 باز و Draft؛ تست مستقل گزارش‌شده موفق؛ بررسی Host و migration باز |
| cloud_resources | PR #919 باز و Draft؛ تست مستقل گزارش‌شده موفق؛ بررسی قراردادها و Host باز |
| experience | پوشه مستقل موجود؛ بررسی کامل مرزهای integration و مصرف‌کنندگان لازم |
| knowledge | PR #921 باز و Draft؛ تست مستقل و benchmark گزارش‌شده موفق؛ انتقال داده Learning و قراردادها باز |
| learning | PR #922 باز و Draft؛ تست مستقل و Host composition گزارش‌شده موفق؛ اختلاف Schema blocker است |
| llm_runtime | بسته مستقل و job اختصاصی موجود؛ پذیرش integration و مصرف‌کنندگان Host لازم |
| platform_adapters | بسته مستقل و job اختصاصی موجود؛ بررسی consumerها و قراردادهای نهایی لازم |
| programming | پوشه مستقل موجود؛ بررسی استقلال و قراردادهای Sandbox/LLM لازم |
| quality | بسته مستقل و تست اختصاصی گزارش‌شده؛ پذیرش consumerها و legacy runner لازم |
| research | بسته مستقل و job اختصاصی موجود؛ بازبینی consumerها و integration graph لازم |
| sandbox | PR #918 باز و Draft؛ تست مستقل Linux/Windows و Docker گزارش‌شده موفق؛ قرارداد Task Runtime و Host باز |
| self_improvement | job مستقل موجود؛ انتقال کامل مالکیت جدول legacy و integration با Host باز |
| storage | PR #914 باز و Draft؛ تست مستقل Linux/Windows گزارش‌شده موفق؛ تست یکپارچگی backup/restore و migration باز |
| task_runtime | بسته مستقل و job اختصاصی موجود؛ انتقال handlerها و maintenance callbackهای Host به قراردادهای owner-module نیازمند پذیرش است |

## PRهای باز در زمان ممیزی

| PR | موضوع | اقدام لازم |
|---|---|---|
| #925 | اصلاح origin صریح API برای handlerهای مستقل | روی SHA فعلی check ثبت نشده؛ تست قرارداد تمام consumerها لازم |
| #923 | AI Learning | Draft؛ تست مستقل موفق گزارش شده ولی general tests شکست خورده و مانع Schema registry باقی است |
| #922 | Learning | Draft؛ ۴۰ fingerprint مشاهده‌شده در برابر انتظار ۳۸ و جدول self_improvement_proposals باقی است |
| #921 | Knowledge | Draft؛ انتقال داده و قراردادهای Learning/Sandbox/Task Runtime باز |
| #920 | Cloud Quota | Draft؛ بررسی رفتار providerها و migration باز |
| #919 | Cloud Resources | Draft؛ بررسی قراردادهای Task Runtime/Research/Cloud Quota و Host باز |
| #918 | Sandbox | Draft؛ پذیرش قرارداد Task Runtime و Host باز |
| #914 | Storage | Draft؛ integration backup/restore و migration باز |

PRهای ماژولی بر مبنای SHA قدیمی‌تر شاخه integration ساخته شده‌اند. پیش از merge باید base/head و diff هر PR دوباره بررسی، با HEAD فعلی همگام و تست‌ها روی SHA نهایی همان PR اجرا شوند. نتایج نوشته‌شده در توضیحات PR جایگزین checkهای دقیق HEAD فعلی نیستند.

## موانع اصلی باقی‌مانده

1. **مالکیت Schema و migration:** اختلاف ۴۰ fingerprint مشاهده‌شده با انتظار ۳۸ در تست legacy registry و باقی‌ماندن جدول self_improvement_proposals در Schema قدیمی Learning. انتقال این جدول متعلق به Self Improvement است؛ تغییر انتظار تست یا حذف جدول بدون migration مالک‌محور مجاز نیست.
2. **انتقال فایل‌های خارج از مالکیت:** گزارش ثبت‌شده در PR #905، ۵۲ فایل بیرون از پوشه مالک را مشخص کرده بود: ۴۷ اسکریپت Autonomous Engineering و ۵ فایل Learning. این عدد snapshot تاریخی است و باید روی HEAD فعلی دوباره محاسبه شود.
3. **قراردادهای Host:** handlerها، taskها، maintenance callbackها، routeها و lifecycleها باید از Host به API نسخه‌دار یا ports منتقل شوند؛ وابستگی معکوس ممنوع است.
4. **PR #925:** تغییر origin در handlerها هنوز check روی HEAD خودش ندارد و باید با تمام ماژول‌های مصرف‌کننده اعتبارسنجی شود.
5. **CodeQL:** check ناموفق روی HEAD شاخه تفکیک باید از annotations/log بررسی و رفع شود.
6. **پذیرش عملی:** Windows بدون Administrator، Runner بدون سرویس اجباری، بازیابی crash/restart، Ollama/Codex زنده و backup/restore روی میزبان هدف شواهد جداگانه می‌خواهند.
7. **بازبینی امنیتی مستقل:** Issue #52 باز است؛ بررسی loopback/DNS/HTTP، sandbox، task dispatch، secrets و مرزهای Host لازم است.
8. **تطبیق مستندات:** نقشه وابستگی، migration inventory و دفتر PR باید با SHA واقعی و import graph تازه تطبیق داده شوند.

## برنامه اجرایی

1. تثبیت شاخه integration و تولید snapshot تازه از import graph، مالکیت فایل‌ها، manifestها، dependencyها و Schema.
2. رفع اختلاف Schema با migration مالک‌محور Self Improvement و Learning؛ حفظ backup و rollback.
3. انتقال فایل‌های بیرون از پوشه مالک به ماژول مربوط و اصلاح package-data، entrypointها، workflowها و مسیرهای runtime.
4. همگام‌سازی PRهای باز با HEAD integration و رفع PR #925؛ اجرای فقط تست‌های ماژول و قراردادهای مستقیم تغییرکرده.
5. اثبات clean-install/import/run/test خارج از checkout برای هر ۱۷ ماژول و تست ترکیب Host برای هر اتصال.
6. رفع CodeQL، بازبینی امنیتی مستقل و پذیرش عملی Windows/Runner/Ollama/Codex و backup/restore.
7. بازبینی نهایی diff شاخه integration نسبت به main؛ سپس اجرای Full Test Suite روی candidate نهایی.
8. فقط پس از موفقیت همه دروازه‌ها، ادغام شاخه integration در main و اجرای تست پس از ادغام در نقطه کنترل انتشار.

## سیاست Change-Based Testing

- تغییر یک ماژول: تست‌های همان ماژول، clean-install و وابستگی‌های مستقیم.
- تغییر قرارداد مشترک/HTTP: تست provider و consumerهای متصل، Host composition و سازگاری نسخه.
- تغییر Schema/migration: تست migration، fingerprint، backup/restore، rollback و مالکیت داده مرتبط.
- تغییر امنیتی: تست‌های امنیتی مسیر مربوط و آزمون‌های منفی/مرزی.
- تست‌های مستقل ماژول‌ها می‌توانند موازی اجرا شوند، به شرط جداسازی محیط و دیتابیس تست.
- Full Test Suite تا تکمیل تفکیک و آماده‌شدن candidate نهایی اجرا نشود.
- هیچ تستی حذف، skip یا ضعیف نشود تا pipeline سبز به نظر برسد؛ skip باید علت و مالک مشخص داشته باشد.

## تعریف تکمیل یک ماژول

ماژول فقط وقتی DONE است که manifest و package metadata معتبر، نصب مستقل در محیط تمیز، import خارج از مخزن، entrypoint/smoke test، تست مستقل، قرارداد عمومی مستند و نسخه‌پذیر، نبود import از Host و sibling internals، مالکیت داده/config/cache/migration، تست مرز معماری، سازگاری سیستم‌عامل‌های پشتیبانی‌شده و مستندات نصب/اجرا/محدودیت‌ها همگی با شواهد CI روی SHA نهایی تأیید شده باشند. تا آن زمان standalone=false باقی می‌ماند.

---
این سند snapshot مورخ ۱۶ دسامبر ۲۰۲۶ است؛ پیش از هر merge وضعیت زنده GitHub و SHA دقیق باید دوباره بررسی شود.

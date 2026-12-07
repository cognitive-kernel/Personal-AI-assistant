# قرارداد تفکیک و استقلال کامل ماژول‌ها

## هدف قطعی

هر ماژول یک بستهٔ خودبسنده و قابل‌انتقال است. تمام کد اجرایی، تنظیمات، وابستگی‌های اختصاصی، رابط کاربری، قالب‌ها، منابع، migrationها، تست‌ها، ابزارهای اختصاصی و مستندات آن باید فقط در پوشهٔ اصلی همان ماژول و زیرپوشه‌های داخلی خودش قرار بگیرد.

**وابستگی داخلی بین ماژول‌ها مطلقاً ممنوع است.** هیچ ماژولی نباید فایل، کلاس، تابع، سرویس، asset، migration، تنظیمات یا تست متعلق به ماژول دیگری را import، فراخوانی، بارگذاری یا در زمان اجرا مصرف کند؛ مستقیم یا غیرمستقیم. این ممنوعیت شامل وابستگی به فایل‌های داخلی `app/platform/` نیز می‌شود. هدف، استقلال واقعی است نه صرفاً جداسازی ظاهری پوشه‌ها.

## ساختار مقصد

```text
app/
  modules/
    chat/
      __init__.py
      module.toml
      requirements.txt
      api/
      domain/
      services/
      infrastructure/
      adapters/
      assets/
        css/
        js/
        images/
      templates/
      migrations/
      tests/
      scripts/
      docs/
      README.md
    autonomous_engineering/
      ... تمام اجزای اختصاصی مهندسی ...
    learning/
      ... تمام اجزای اختصاصی یادگیری ...
    <other_module>/
      ... تمام اجزای اختصاصی همان ماژول ...
  host/
    ... فقط راه‌اندازی برنامه و اتصال مستقل ماژول‌ها ...
```

هر ماژول فقط زیرشاخه‌های موردنیاز خودش را ایجاد می‌کند. همهٔ اجزای اختصاصی آن، حتی نیازمندی‌ها و ابزارهای توسعه/عملیات، داخل همان پوشه می‌مانند. فایل اختصاصی ماژول نباید در ریشهٔ مشترک `app/`، پوشهٔ ماژول دیگر یا پوشهٔ عمومی پروژه باقی بماند.

## قواعد وابستگی

1. هر فایل اختصاصی دقیقاً یک مالک دارد و مالکیت آن همان پوشهٔ ماژول است.
2. import از یک ماژول به هر ماژول داخلی دیگر ممنوع است؛ import غیرمستقیم، dynamic import و دسترسی به فایل/مسیر ماژول دیگر نیز ممنوع است.
3. وابستگی به کد داخلی Host یا Platform نیز ممنوع است؛ ماژول باید بدون Host قابل نصب، import، اجرا و تست باشد.
4. فقط وابستگی به کتابخانه‌ها و سرویس‌های بیرونیِ اعلام‌شده در manifest/requirements همان ماژول مجاز است.
5. اگر چند ماژول به قابلیت مشابه نیاز دارند، هر ماژول باید پیاده‌سازی یا adapter مستقل خودش را در پوشهٔ خودش داشته باشد؛ استخراج فایل مشترک داخلی یا ایجاد کتابخانهٔ داخلی مشترک برای دور زدن این قاعده مجاز نیست.
6. ارتباط اختیاری با برنامهٔ میزبان یا سامانه‌های دیگر فقط از مرزهای بیرونی و مستقل مانند HTTP، CLI/process، فایل تبادلی با schema نسخه‌دار یا پروتکل استاندارد انجام می‌شود؛ ماژول نباید کد طرف مقابل را import کند.
7. Host فقط مسئول کشف، پیکربندی، راه‌اندازی و اتصال ماژول‌ها از طریق نقاط ورود/پروتکل‌های عمومی است؛ منطق دامنه و فایل‌های اختصاصی ماژول‌ها در Host قرار نمی‌گیرند.
8. هیچ فایل اجرایی، asset، migration، state یا تنظیمات اختصاصی بین ماژول‌ها symlink، کپی مشترک یا مالکیت دوگانه ندارد.

## قرارداد وابستگی‌های اختیاری

هر وابستگی اختیاری باید در `module.toml` اعلام شود و حداقل این فیلدها را داشته باشد:

- `enabled_by_default`: فعال یا غیرفعال بودن قابلیت؛
- `transport`: فقط HTTP، subprocess/CLI یا فایل تبادلی نسخه‌دار؛
- `endpoint` یا `path`/مسیر executable متناسب با transport؛
- `timeout` و در صورت نیاز سقف timeout؛
- `contract` و `contract_version`؛
- `fallback`: رفتار مشخص هنگام غیرفعال بودن، نصب نبودن یا عدم دسترسی مقصد.

هر ماژول کلاینت مستقل همان وابستگی را در پوشهٔ خودش پیاده‌سازی می‌کند. نبود مقصد نباید باعث crash شود و باید حالت کاهش‌یافته یا خطای محدود و قابل‌بازیابی ایجاد کند. برای هر وابستگی فعال، تست موفق ارتباط با مقصد و تست عدم دسترسی/غیرفعال بودن مقصد الزامی است. تزریق تابع یا object از Host جایگزین این قرارداد نیست.

## الزام پایگاه دادهٔ اختصاصی هر ماژول

هر ماژول، حتی اگر در نسخهٔ فعلی فقط بخشی از قابلیت‌هایش به persistence نیاز داشته باشد، مالک چرخهٔ عمر دادهٔ خودش است و در صورت نیاز به دادهٔ پایدار باید زیرساخت دیتابیس مستقل خودش را داشته باشد:

- مسیر فایل/آدرس دیتابیس باید در namespace تنظیمات همان ماژول باشد (برای SQLite متغیر محیطی یکتا مانند `<MODULE>_DB_PATH`) و پیش‌فرض آن فایل جداگانه در مسیر دادهٔ همان ماژول باشد.
- اتصال، connection factory، transaction policy، timeout، foreign-key policy، migration runner، schema history/checksum، backup/restore و repositoryها در همان پوشهٔ ماژول قرار می‌گیرند.
- schema و migration یک ماژول نباید در دیتابیس ماژول دیگر یا دیتابیس عمومی Host ثبت شود. هر ماژول شناسه/نسخه و تاریخچهٔ migration مختص خود را دارد.
- اشتراک موتور دیتابیس یا پروتکل استاندارد مجاز است؛ اشتراک فایل دیتابیس، connection، schema، migration، repository یا کد داخلی Storage ممنوع است. حتی استفاده از primitiveهای بستهٔ Storage در ماژول دیگر ممنوع است؛ در صورت نیاز، adapter و migration runner لازم باید داخل همان ماژول مستقل باشد.
- Host فقط مسیر/secret/config لازم را از طریق قرارداد عمومی تزریق می‌کند و مجاز به ساختن connection یا اجرای migration به‌جای ماژول نیست.
- ارتباط داده‌ای بین ماژول‌ها فقط از API/CLI یا export/import نسخه‌دار انجام می‌شود؛ foreign key بین دیتابیس دو ماژول، join مستقیم، attach کردن فایل DB ماژول دیگر یا نوشتن مستقیم در آن ممنوع است.
- تست پذیرش هر ماژول باید استقلال مسیر دیتابیس، ایجاد schema خالی، migration، rollback، fail-closed روی schema ناشناخته و عدم دسترسی به DB ماژول دیگر را اثبات کند.

## الزامات بستهٔ مستقل

هر ماژول باید در پوشهٔ خودش داشته باشد:
- manifest شامل نام، نسخه، entrypoint، قابلیت‌ها و وابستگی‌های بیرونی؛
- فایل نیازمندی‌های مستقل و نسخه‌بندی‌شده؛
- README مستقل با نصب، پیکربندی، اجرا، تست و انتقال؛
- کد API، domain، services، infrastructure و adapters موردنیاز خودش؛
- تمام assets، templates، migrations، تست‌ها، scripts و docs اختصاصی؛
- تستی که ثابت کند ماژول بدون نصب یا import هیچ جزء داخلی مخزن میزبان/ماژول دیگر اجرا می‌شود.

کپی‌کردن فقط پوشهٔ ماژول به پروژهٔ دیگر باید برای نصب و اجرای مستقل آن کافی باشد، به‌جز کتابخانه‌ها و سرویس‌های بیرونی که صریحاً در manifest اعلام شده‌اند.

## قواعد مهاجرت

1. پیش از جابه‌جایی، مالکیت تمام فایل‌ها و گراف کامل وابستگی‌های ایستا، پویا و زمان اجرا استخراج شود.
2. هر وابستگی داخلی بین ماژول‌ها باید با انتقال مالکیت، پیاده‌سازی مستقل در ماژول مصرف‌کننده یا تبدیل به ارتباط بیرونی استاندارد حذف شود؛ ایجاد shared internal package راه‌حل قابل‌قبول نیست.
3. تمام مسیرهای داده، دیتابیس، state، lock، cache، checkpoint، log، config، asset، template، migration، CLI، subprocess، worker و workflow بررسی شوند.
4. انتقال هر ماژول به‌صورت عمودی و اتمیک انجام شود: کد، نیازمندی‌ها، UI، تست‌ها، مستندات و ابزارهای اختصاصی با هم منتقل شوند.
5. در زمان مهاجرت، compatibility shim فقط موقت و بیرون از بستهٔ نهایی مجاز است؛ بستهٔ نهایی نباید به آن وابسته باشد.
6. پس از هر انتقال، تست مستقل نصب/اجرا، آزمون ممنوعیت import بین‌ماژولی، تست مسیرها و تست‌های رفتاری اجرا شوند.
7. حذف مسیر قدیمی فقط پس از اثبات نبود مصرف‌کننده و موفقیت CI انجام شود.
8. تغییرات فقط در شاخهٔ مستقل انجام شوند و تا عبور گیت‌ها وارد main نشوند.

## معیارهای پذیرش اجباری

- [ ] تمام فایل‌های اختصاصی هر ماژول فقط داخل پوشهٔ خودش قرار دارند.
- [ ] هیچ فایل اختصاصی ماژول در ریشهٔ مشترک یا پوشهٔ ماژول دیگر باقی نمانده است.
- [ ] صفر import مستقیم یا غیرمستقیم بین ماژول‌ها وجود دارد.
- [ ] صفر وابستگی ماژول به کد داخلی Host یا Platform وجود دارد.
- [ ] هیچ دسترسی فایل‌سیستمی/پویا به منابع اختصاصی ماژول دیگر وجود ندارد.
- [ ] هر ماژول requirements و manifest مستقل دارد.
- [ ] هر ماژول با کپی پوشه‌اش در یک پروژهٔ خالی، نصب و تست می‌شود.
- [ ] تست‌های ماژول بدون نصب ماژول‌های دیگر موفق‌اند.
- [ ] هیچ چرخهٔ import یا وابستگی پنهان وجود ندارد.
- [ ] داده‌های runtime، state، lock، cache و checkpoint در مهاجرت حفظ می‌شوند.
- [ ] Host فقط نقش bootstrap و اتصال را دارد و مالک منطق دامنه نیست.

## وضعیت اجرا

این سند قرارداد الزامی مقصد است و به معنی انجام انتقال یا اثبات استقلال فعلی نیست. تا زمانی که هر معیار با آزمون قابل تکرار اثبات نشده باشد، آن ماژول مستقل اعلام نمی‌شود.


## نمونهٔ مرجع: بستهٔ مستقل Autonomous Engineering

ساختار مرجع برای ماژول مهندسی به شکل زیر است. زیرشاخه‌های خالی یا غیرضروری در پیاده‌سازی نهایی ایجاد نمی‌شوند و نام/تعداد فایل‌ها هنگام انتقال با inventory واقعی تطبیق داده می‌شود.

```text
app/
└── modules/
    └── autonomous_engineering/
        ├── __init__.py
        ├── module.toml
        ├── requirements.txt
        ├── README.md
        ├── api/
        │   ├── __init__.py
        │   ├── routes.py
        │   ├── schemas.py
        │   └── endpoints/
        ├── domain/
        │   ├── __init__.py
        │   ├── models.py
        │   ├── entities.py
        │   ├── policies.py
        │   └── contracts.py
        ├── services/
        │   ├── engineering_service.py
        │   ├── planning_service.py
        │   ├── execution_service.py
        │   ├── task_service.py
        │   ├── control_service.py
        │   ├── recovery_service.py
        │   └── validation_service.py
        ├── infrastructure/
        │   ├── database/
        │   ├── persistence/
        │   ├── checkpoint/
        │   ├── locking/
        │   ├── process/
        │   ├── filesystem/
        │   └── logging/
        ├── adapters/
        │   ├── ollama/
        │   ├── codex/
        │   ├── github/
        │   ├── runner/
        │   ├── windows/
        │   └── linux/
        ├── ui/
        │   ├── templates/
        │   │   ├── engineering.html
        │   │   └── components/
        │   └── assets/
        │       ├── css/
        │       ├── js/
        │       └── images/
        ├── migrations/
        ├── config/
        ├── scripts/
        ├── tests/
        │   ├── unit/
        │   ├── integration/
        │   ├── architecture/
        │   ├── recovery/
        │   ├── security/
        │   └── acceptance/
        └── docs/
            ├── architecture/
            ├── api/
            ├── installation/
            ├── operations/
            └── troubleshooting/
```

در این مدل، adapter اتصال به Ollama، Codex، GitHub و Runner، تنظیمات و تست‌های آن‌ها همگی در همین پوشه قرار می‌گیرند. اگر ماژول چت نیز به Ollama نیاز داشته باشد، adapter جداگانهٔ خودش را در پوشهٔ چت خواهد داشت. هیچ فایل یا سرویس داخلی از ماژول دیگر مصرف نمی‌شود. حتی logging، persistence، locking و process adapter موردنیاز مهندسی نیز در همین بسته هستند؛ هیچ Platform یا کتابخانهٔ داخلی مشترکی پیش‌نیاز اجرای آن نیست.

برای تأیید استقلال، پوشهٔ ماژول باید به یک پروژهٔ خالی منتقل شود و با نصب فقط requirements خودش، بدون حضور Host یا سایر ماژول‌های این مخزن، import، اجرا و تست شود.


## Host composition boundary

Cross-module wiring belongs under `app/host/adapters/`, but only at public protocol boundaries. Host may discover modules, read manifests, pass versioned configuration values and secrets, launch processes, mount public ASGI routes, and connect external endpoints.

Host adapters may import only a module's documented public entrypoints (package root, `api`, `cli`, `entrypoints`, or `bootstrap`). They must not import `domain`, `application`, `infrastructure`, `repository`, `database`, `migrations`, or other implementation packages. Root-level compatibility facades are transitional and must not become a dependency of the portable module.

Host must not inject in-process callables, service objects, repositories, database connections, connection factories, ORM sessions, Task Runtime managers, or sibling-module clients into a module. Configuration may be passed as versioned data or environment values; the module owns its own HTTP, subprocess, and file-exchange clients. Task dispatch and module-to-module communication use HTTP, CLI/subprocess, or versioned file exchange only. Optional feature callbacks are not an accepted transport.

Host adapters are not copied when moving a module into another project. The module must still install, import, run, and test without them.


## مرز مستقل رابط کاربری ماژول‌ها

- تمام HTML، CSS، JavaScript، تصاویر، قالب‌ها و منابع UI اختصاصی باید فقط در `app/modules/<module>/assets/` یا `templates/` همان ماژول قرار گیرند.
- UI یک ماژول فقط مجاز است به API همان ماژول و portهای عمومی‌ای که Host هنگام mount کردن تزریق می‌کند متصل شود؛ بارگذاری فایل، DOM selector، global object یا endpoint اختصاصی ماژول دیگر ممنوع است.
- UI ماژول‌ها نباید یکدیگر را import یا بارگذاری کنند. هر ماژول باید bundle و entrypoint مستقل داشته باشد.
- فرم اصلی تنها مالک منو، ناوبری و انتخاب ماژول است. Host با انتخاب منو، entrypoint ماژول مربوط را mount می‌کند؛ منطق و assetهای صفحه در Host قرار نمی‌گیرند.
- تست بسته‌بندی هر ماژول باید وجود assetهای UI در بستهٔ نصب‌شده و نبود import از Host/ماژول دیگر را بررسی کند.
- shell عمومی می‌تواند portهای عمومی مانند navigation یا dashboard utilities را تزریق کند؛ این portها نباید API داخلی یا state ماژول دیگری را در اختیار UI قرار دهند.

## اجرای تست مستقل هر ماژول در CI

Workflow با نام `.github/workflows/independent-module-tests.yml` برای هر یک از ۱۷ ماژول یک job مستقل ایجاد می‌کند. هر job روی runner تازه، فقط `requirements.txt` و `pyproject.toml` همان ماژول را نصب می‌کند و سپس تمام پوشه‌های داخل همان ماژول را که فایل `test_*.py` دارند اجرا می‌کند؛ این شامل تست‌های زیرپوشه‌هایی مانند `infrastructure/database/tests` نیز هست. نصب ریشهٔ پروژه، Host یا بسته‌های همسایه در این job انجام نمی‌شود.

این workflow مکمل تست کامل پروژه است و جای آن را نمی‌گیرد:
- تغییر یک ماژول باید ابتدا تست مستقل همان ماژول را اجرا کند.
- تست‌های integration و قراردادهای Host فقط برای مرزهای اتصال و در workflowهای مربوط اجرا می‌شوند.
- تست کامل پروژه همچنان برای اطمینان از سازگاری ترکیب نهایی اجرا می‌شود.
- وجود workflow به‌تنهایی اثبات استقلال نیست؛ هر ماژول تا موفقیت job مستقل، تست بسته‌بندی، ممیزی import/path و تکمیل مالکیت فایل‌ها باید `standalone = false` بماند.


## وضعیت ممیزی ۲۰۲۶-۱۲-۰۴

ممیزی schema v5 در SHA `68fe439f26cb2c0a7609f42a14afcab73cc95b7b`، صفر فایل بی‌مالک، صفر فایل ماژولی خارج از پوشهٔ مالک، صفر وابستگی کاندید بین‌ماژولی، صفر نقض مرز import و صفر خطای قرارداد دیتابیس را گزارش کرد. این نتایج به‌تنهایی استقلال اجرایی را اثبات نمی‌کنند. تمام ۱۷ ماژول تا عبور از تست مستقل، بسته‌بندی مستقل، اجرای بدون Host، قرارداد ارتباط بیرونی و آزمون migration باید `standalone = false` باقی بمانند.


## ممیزی exact-head شاخه — ۲۰۲۶-۱۲-۰۵

- SHA دقیق بررسی‌شده: `654844ff30ba841fcc308203713da7f0e2770434`.
- اجرای ممیزی: [Module Isolation Audit — run 47525521066](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47525521066).
- اجرای کامل تست پروژه روی همین SHA: [Tests — run 47525521030](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/47525521030)؛ job لینوکس و Windows هر دو موفق شدند.
- گزارش JSON ممیزی تولید و با artifact ID `15934023931` ذخیره شد. exit code گیت ممیزی ۱ است، چون ۷ مورد منطق دامنه در Host باقی مانده‌اند؛ تولید گزارش و تست‌های خود ممیزی موفق بوده‌اند.

نتایج ممیزی:

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked | ۱٬۵۱۰ |
| فایل‌های Python اسکن‌شده | ۱٬۲۱۱ |
| فایل‌های غیر Python | ۲۹۸ |
| ورودی‌های صریح مالکیت | ۶۵۲ |
| فایل‌های بی‌مالک | ۰ |
| فایل‌های ماژولی خارج از پوشه مالک | ۰ |
| خطاهای manifest مالکیت | ۰ |
| یال‌های import ایستا/پویا | ۶٬۱۹۵ |
| محل‌های dynamic import | ۹۶ |
| فراخوانی‌های dynamic import | ۱۱۶ |
| فراخوانی‌های dynamic با هدف غیرثابت/حل‌نشده | ۲۹ |
| محل‌های بارگذاری فایل با `spec_from_file_location` | ۸ |
| محل‌های حساس به مسیر/runtime | ۵۲۲ |
| رخداد markerهای مسیر/state | ۵٬۹۸۶ |
| یال کاندید بین‌ماژولی | ۰ |
| یال Legacy ماژول به Host | ۰ |
| نقض مرز import ماژول | ۰ |
| یال‌های composition در Host | ۲۵۴ |
| فایل‌های UI ماژولی | ۲۱ |
| نقض مرز UI | ۰ |
| خطای parse | ۰ |
| قراردادهای ساختاری دیتابیس بررسی‌شده | ۱۷ |
| خطای قرارداد ساختاری دیتابیس | ۰ |
| ادعای standalone فعال | ۰ |
| موارد منطق دامنه باقی‌مانده در Host | ۷ |

### موارد منطق دامنهٔ باقی‌مانده در Host

این هفت مورد مانع پذیرش معماری هستند و باید منطق دامنه‌شان به پوشه ماژول مالک منتقل و Host به composition adapter محدود شود:

- Autonomous Engineering: `app/host/adapters/autonomous_engineering/router.py` — dispatch گردش‌کار، policy وضعیت و orchestration کنترل خودکار.
- Learning: `app/host/adapters/knowledge/lifecycle.py` — review/readiness/promotion کاندیداهای موقت روی رکوردهای Learning.
- Learning: `app/host/adapters/learning/candidate_routes.py` — orchestration و validation چرخه عمر candidate API.
- Learning: `app/host/adapters/learning/learning_tasks.py` — چرخه عمر task یادگیری، escalation و cancellation.
- Learning: `app/host/adapters/learning/review_routes.py` — رفتار API بازبینی و انتقال وضعیت چرخه عمر.
- Learning: `app/host/adapters/learning/review_tasks.py` — بازبینی candidate، sandbox و چرخه عمر review.
- Research: `app/host/adapters/research/chat.py` — policy تصمیم پژوهش، retrieval، synthesis و بررسی شواهد.

### موارد runtime که هنوز نیازمند بررسی معنایی هستند

- ۲۹ فراخوانی dynamic با هدف غیرثابت/حل‌نشده، ۹۶ محل dynamic import و ۸ محل بارگذاری فایل پویا باید با مسیرهای واقعی و شرایط اجرا بررسی شوند. صفر بودن نقض boundary در resolver فعلی، اثبات نبود دسترسی runtime نیست.
- ۵۲۲ فایل دارای marker مسیر/runtime و ۵٬۹۸۶ رخداد marker شامل مسیرهای state، lock، checkpoint، cache و فایل هستند؛ این اعداد شمارنده نقاط بررسی‌اند، نه تعداد خطاهای اثبات‌شده.
- هشت محل `spec_from_file_location` در تست‌ها شناسایی شده‌اند؛ ممیزی آن‌ها باید مسیر هدف و ریشه مجاز را جداگانه اثبات کند.
- قرارداد ساختاری دیتابیس هر ۱۷ ماژول معتبر است؛ این نتیجه آزمون واقعی migration، rollback، حفظ داده، restore و fail-closed روی schema ناشناخته را جایگزین نمی‌کند.

### وضعیت standalone

تمام ۱۷ ماژول زیر در artifact این SHA مقدار `standalone = false` دارند: `ai_learning`، `autonomous_engineering`، `chat`، `cloud_quota`، `cloud_resources`، `experience`، `knowledge`، `learning`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `research`، `sandbox`، `self_improvement`، `storage` و `task_runtime`.

**تصمیم:** این ممیزی مالکیت و مرزهای import را در سطح static تأیید می‌کند، نه استقلال اجرایی کامل را. هیچ ماژولی پذیرفته یا standalone اعلام نشده است. انتقال هفت مورد Host، بررسی runtime، اثبات transport بیرونی و fallback، migration/rollback و تست clean-project برای هر ماژول همچنان باز است. ادغام در `main` ممنوع می‌ماند.

---

## وضعیت پذیرش شاخهٔ مهاجرت — ۲۰۲۶-۱۲-۰۵

آخرین snapshot ثبت‌شده: b30e1e8750cc1f81d899bba9f507b67863d63fa4 در PR شمارهٔ ۹۰۵.

این وضعیت صرفاً برای جلوگیری از گم‌شدن معیارهاست؛ پذیرش معماری صادر نشده است:

- Learning برای dispatch به Task Runtime از client HTTP نسخه‌دار متعلق به خودش استفاده می‌کند. Host در monolith فقط ASGI HTTP transport را فراهم می‌کند.
- محاسبهٔ learning value اکنون کد pure داخل Learning است و دیگر به Host-port جداگانه وابسته نیست.
- تنها Host-port باقی‌مانده در manifest ماژول Learning، capability_database است؛ حذف آن منوط به انتقال کامل schema و دادهٔ Learning است.
- ممیزی exact-head هنوز ۶ مورد منطق دامنه در Host گزارش می‌کند؛ فایل‌ها و مالک‌هایشان در MODULE_MIGRATION_INVENTORY.fa.md ثبت شده‌اند.
- تمام ۱۷ ماژول همچنان standalone=false هستند.

هیچ ماژولی صرفاً با موفقیت import یا تست ایزوله، مستقل محسوب نمی‌شود. پذیرش فقط پس از حذف واقعی Host/Platform dependency، ارتباط صرفاً از قرارداد بیرونی نسخه‌دار، حفظ داده و migration قابل‌بازگشت، و عبور کامل تست‌ها و ممیزی روی SHA نهایی ممکن است.


## Root-level test and script ownership

Repository-root tests and scripts are not automatically Host-owned. The migration ownership manifest takes precedence; otherwise module-specific filename prefixes determine ownership. Any module-owned test, fixture, script or asset that remains outside its package is recorded as an outstanding relocation and blocks a standalone claim.



## Development database reset policy

The repository owner has confirmed that this project is still under active development/testing and contains no valuable runtime data that must be preserved. Therefore, module extraction is allowed to rebuild module-owned development databases from an empty state.

- Do not add legacy-data importers, cross-database copy jobs, compatibility layers, or data-preservation rollback solely to retain disposable test data.
- A module owns its complete schema, migration history, connection factory, and initialization. The Host must not create or migrate module databases.
- Existing development databases may be deleted and recreated when necessary to complete ownership separation. First verify the resolved path is inside the project's configured development-data area or the module's documented home data directory; do not delete arbitrary paths or user files.
- Keep structural migration tests: fresh database creation, sequential schema upgrades, transaction rollback on failed migration, checksum validation, and fail-closed behavior for unknown schemas.
- This policy does not permit deleting source code, manifests, configuration, assets, fixtures, tests, or documentation. It only removes the requirement to preserve disposable runtime/database contents.
- Do not mark a module standalone until its database and all other dependencies are owned by the module and the isolated-package acceptance tests pass.

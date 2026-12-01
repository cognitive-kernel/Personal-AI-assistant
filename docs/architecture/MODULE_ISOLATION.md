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

Cross-module wiring belongs under `app/host/adapters/`. Root-level compatibility modules may re-export those adapters for legacy imports, but they must not contain new cross-module orchestration. Portable packages under `app/modules/<module>/` must not import `app.host`, Host adapters, or another module's implementation. Host adapters may inject versioned protocols, task-queue operations, settings, authentication and optional feature callbacks; they are not copied when moving a module into another project.

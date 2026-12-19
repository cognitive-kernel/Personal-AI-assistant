# الحاقیه وضعیت پروژه Personal AI Assistant — 2026-12-16 (پس از PR #985)

> این سند مکمل `PROJECT_COMPLETION_STATUS_2026-12-16.fa.md` و الحاقیه PR #981 است. وضعیت فقط بر اساس فایل‌های `main`، manifestها، PRهای باز و نتیجه GitHub Actions ثبت شده است. این گزارش ادعای اجرای نرم‌افزار روی میزبان واقعی کاربر ندارد.

## 1. مبنای بررسی

- مخزن: [cognitive-kernel/Personal-AI-assistant](https://github.com/cognitive-kernel/Personal-AI-assistant)
- شاخه مرجع: `main`
- PR #983 با موفقیت ادغام شد: [commit 2251437](https://github.com/cognitive-kernel/Personal-AI-assistant/commit/2251437bc35a25cccdc1de6ea1c86a5dcf26a1e4).
- PR #985 با موفقیت ادغام شد: [commit a98db7f](https://github.com/cognitive-kernel/Personal-AI-assistant/commit/a98db7f145904452f53d70b6877c64237236705b).
- پس از ادغام PR #985، هشت PR قدیمی #914، #918، #919، #920، #921، #922، #923 و #925 همچنان باز هستند.
- موجودی فعلی شامل ۱۷ ماژول دامنه‌ای است؛ در هر ۱۷ فایل `module.toml` مقدار `standalone = false` ثبت شده است.

## 2. تغییرات تکمیل‌شده و ادغام‌شده در این نوبت

### PR #983 — اصلاح دامنه تست مبتنی بر تغییر

- انتخاب تست‌ها برای تغییر یک ماژول به تست همان ماژول و وابستگی‌های مستقیم گسترش یافت.
- تست‌های مستقیم انتخاب‌گر دامنه تغییر و مالکیت فایل‌های مربوط به آن اضافه/ثبت شد.
- ممیزی مالکیت فایل‌ها و مرزهای معماری در CI موفق شد.
- PR در `main` ادغام شد؛ این تغییر جایگزین اجرای Full Suite در میانه ادغام نمی‌شود.

### PR #985 — نظارت و بازیابی workerهای Task Runtime

- supervisor داخلی برای تشخیص خروج غیرمنتظره worker thread اضافه شد.
- راه‌اندازی مجدد worker با exponential backoff محدود تا ۳۰ ثانیه انجام می‌شود.
- شمارنده تلاش پس از اجرای پایدار worker reset می‌شود.
- وضعیت سلامت Runtime شامل supervisor و workerهای پیکربندی‌شده است.
- lifecycle توقف طوری تغییر کرد که پس از درخواست shutdown، supervisor worker جدید راه‌اندازی نکند.
- تست‌های خروج غیرمنتظره، بازیابی worker، سلامت Runtime و اعتبارسنجی محدوده supervisor interval اضافه شد.
- README و manifest قابلیت جدید را ثبت کردند.
- مرز قابلیت صریح است: این supervisor فقط threadهای همان process را مدیریت می‌کند؛ restart خود process، مدیریت سرویس سیستم‌عامل و پذیرش چندفرایندی را انجام نمی‌دهد.
- هیچ Schema یا Migration دیتابیس در PR #985 تغییر نکرد.

### شواهد CI روی SHA دقیق PR #985

هفت workflow زیر روی head دقیق PR #985 موفق شدند:

| Workflow | نتیجه |
|---|---|
| Dependency Audit | موفق |
| Independent Module Tests | موفق |
| Task Runtime Standalone | موفق |
| Module Isolation Audit | موفق |
| CodeQL Security Analysis | موفق |
| Browser E2E | موفق |
| Tests (انتخاب‌شده بر اساس دامنه تغییر) | موفق |

Full Project Acceptance و Full Test Suite کامل عمداً اجرا نشدند؛ این نتیجه با سیاست پذیرش میانی پروژه سازگار است. موفقیت این workflowها به معنی پذیرش عملیاتی روی میزبان واقعی نیست.

## 3. موجودی ماژول‌ها و وضعیت فعلی

| ماژول | قابلیت‌های موجود در مخزن | وضعیت |
|---|---|---|
| `ai_learning` | مدیریت دوره/درس، browser automation، ذخیره‌سازی خصوصی و ارزیابی | در حال تکمیل استقلال نصب/اجرا، lifecycle داده، migration و پذیرش مرورگر |
| `autonomous_engineering` | گردش‌کار مهندسی، Git/GitHub، Codex، checkpoint، صف، کنترل و داشبورد | زیرساخت و تفکیک کد موجود؛ پذیرش Runner/Broker/Ollama/Codex واقعی، crash/restart و بررسی workflowهای بدون job باقی است |
| `chat` | API گفتگو، تاریخچه، feedback و اتصال‌های اختیاری | تست و کد موجود؛ پذیرش مستقل end-to-end و قرارداد مصرف‌کنندگان باقی است |
| `cloud_quota` | خواندن سهمیه OCI/Kaggle و ذخیره رضایت/گزارش | parserها و API موجود؛ انتقال انتخابی PR قدیمی، failure modeها و پذیرش provider واقعی باقی است |
| `cloud_resources` | استخراج شواهد منابع، policy و برنامه‌ریزی انتخاب | هسته و API موجود؛ انتقال انتخابی PR قدیمی، migration و پذیرش provider باقی است |
| `experience` | حافظه تجربه، retrieval، embedding cache، feedback و source revalidation | هسته موجود؛ تکمیل consent، مالکیت داده و integration مستقل باقی است |
| `knowledge` | FTS5، منبع/ادعا، evidence، factual review و retrieval | قابلیت‌ها موجود؛ انتقال داده legacy، schema ownership و migration پذیرش‌شده باقی است |
| `learning` | curriculum، lesson، مرور، ارزیابی و task lifecycle | قابلیت‌ها و تست‌ها موجود؛ migration/انتقال داده، reviewer contract و استقلال عملیاتی باقی است |
| `llm_runtime` | اتصال مدل‌ها، context/resource guard و telemetry | کد و تست موجود؛ آزمون provider واقعی و benchmark با مدل/تنظیمات ثابت باقی است |
| `platform_adapters` | تشخیص OS، CPU/RAM/GPU و قابلیت ابزارها | کد و تست موجود؛ اعتبارسنجی ماتریس میزبان واقعی Linux/Windows باقی است |
| `programming` | قراردادهای کمک برنامه‌نویسی و اتصال اختیاری Learning | هسته و تست موجود؛ پذیرش end-to-end ابزارها و runtime واقعی باقی است |
| `quality` | اعتبارسنجی dataset، diagnostics، benchmark و worksheet داوری انسانی | کد و تست موجود؛ clean-install/Host acceptance و داوری انسانی benchmark زنده باقی است |
| `research` | HTTPS source discovery، کنترل DNS/SSRF، برنامه‌ریزی و task | تست مستقل و composition موجود؛ پذیرش امنیت شبکه و provider واقعی باقی است |
| `sandbox` | اجرای محدود، consent، timeout، audit و API مستقل | پایه بسته‌بندی/CI موجود؛ clean-install کامل، process supervision و crash/recovery عملیاتی باقی است |
| `self_improvement` | proposal ledger و lifecycle تغییر کنترل‌شده | هسته و تست موجود؛ integration مستقل، اجرای کنترل‌شده و rollback عملیاتی باقی است |
| `storage` | migration، backup/restore، integrity و manifest چند-store | تست مستقل و Windows regression موجود؛ restore واقعی، recovery و انتقال انتخابی PR قدیمی باقی است |
| `task_runtime` | صف SQLite، lease، checkpoint، fencing، worker، API و launcher | supervisor درون-process ادغام شد؛ restart خود process، recovery چندفرایندی و حذف bootstrap اجرایی باقیمانده از Host باقی است |

**نکته:** «کد/تست موجود» یا «تست مستقل CI موفق» به‌تنهایی به معنی مستقل بودن عملیاتی نیست. تا زمانی که تمام معیارهای پذیرش مستقل پاس نشده‌اند، مقدار manifestها `standalone = false` باقی می‌ماند.

## 4. وضعیت معماری

### انجام‌شده

- Host و ۱۷ بسته دامنه‌ای با مرزهای اولیه مشخص وجود دارند.
- inventory و مالکیت فایل‌ها برای ممیزی معماری نگهداری می‌شوند.
- تست مستقل ماژول‌ها و Module Isolation Audit در CI اجرا می‌شوند.
- قراردادهای HTTP نسخه‌دار برای بخشی از ارتباطات بین‌ماژولی پیاده‌سازی شده‌اند.
- Task Runtime دارای queue پایدار، lease، checkpoint، fencing و workerهای مجاز است.
- Change-Based Testing برای PRها پیاده‌سازی شده و PR #983 انتخاب وابستگی‌های مستقیم را تکمیل کرده است.
- امنیت کد و dependency در workflowهای جداگانه بررسی می‌شود.

### در حال انجام

- انتقال مرحله‌ای کدهای legacy از `app/*.py` و Host به ماژول مالک، بدون ایجاد import مستقیم بین siblingها.
- تکمیل مالکیت مستقل تنظیمات، دیتابیس، migration و lifecycle هر ماژول.
- جایگزینی ارتباط مستقیم بین ماژول‌ها با قرارداد نسخه‌دار، timeout، authentication و error mapping.
- تکمیل چرخه عمر Task Runtime در سطح process و چند worker.
- انتقال گزینشی کدهای مفید PRهای قدیمی به شاخه‌های جدید بر پایه main.
- تکمیل تست‌های failure/restart، clean-install و packaging خارج از checkout.

### باقی‌مانده

- پذیرش مستقل هر ۱۷ ماژول با clean-install و اجرای واقعی خارج از checkout.
- رفع کامل وابستگی‌های مستقیم به Host و sibling modules.
- مالکیت و migration نسخه‌دار برای تمام دیتابیس‌های ماژول‌ها، همراه با upgrade، integrity، backup/restore و rollback.
- process supervisor، recovery چندفرایندی، shutdown، cancellation، lease expiry و اجرای چند worker در Task Runtime.
- پذیرش Linux و Windows روی میزبان واقعی.
- بازبینی امنیتی مستقل [Issue #52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52).
- پذیرش UI و محصول [Issue #290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290)، شامل فارسی/RTL، accessibility، responsive و workflowهای end-to-end.
- benchmark واقعی کیفیت پاسخ با مدل ثابت، retrieval/provenance و human adjudication.
- طراحی و پیاده‌سازی ماژول‌های مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در موجودی فعلی ۱۷ ماژول وجود ندارند.
- پذیرش نهایی و Full Test Suite فقط پس از تکمیل تفکیک و ادغام همه ماژول‌ها در main.

## 5. PRهای باز و مانع ادغام

در زمان این snapshot، PRهای زیر بازند:

| PR | دامنه | شاخه مقصد فعلی | تصمیم |
|---|---|---|---|
| [#914](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/914) | Storage | `refactor/independent-module-layout` | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| [#918](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/918) | Sandbox | همان شاخه قدیمی | مقایسه با قابلیت‌های ادغام‌شده و انتقال فقط diff جدید |
| [#919](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/919) | Cloud Resources | همان شاخه قدیمی | انتقال گزینشی |
| [#920](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/920) | Cloud Quota | همان شاخه قدیمی | انتقال گزینشی |
| [#921](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/921) | Knowledge | همان شاخه قدیمی | انتقال گزینشی با حل مالکیت schema |
| [#922](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/922) | Learning | همان شاخه قدیمی | انتقال گزینشی با حل migration |
| [#923](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/923) | AI Learning | همان شاخه قدیمی | انتقال گزینشی و بازآزمایی lifecycle |
| [#925](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/925) | Host/module handler integration | همان شاخه قدیمی | بازبینی فقط تغییرات ضروری Host |

همه این PRها بر پایه `refactor/independent-module-layout` هستند، نه main؛ GitHub آن‌ها را mergeable گزارش نمی‌کند. Diff آن‌ها گسترده و هم‌پوشان است و چندین PR هم‌زمان فایل‌های Host، `app/db.py`، registry، migration، Task Runtime و تست‌های سراسری را تغییر می‌دهند. بنابراین merge کامل یا cherry-pick کامل آن‌ها خطر بازگرداندن کد قدیمی و تداخل مالکیت دارد.

**روش مجاز:** برای هر ماژول، diff منحصربه‌فرد از فایل‌های مالک همان ماژول استخراج شود؛ تغییرات مشترک Host/DB/registry/migration در PR جداگانه و با تست تمام مصرف‌کنندگان منتقل شود. هر PR جدید باید از main جاری منشعب و محدود به یک دامنه مشخص باشد.

## 6. سیاست قطعی تست

| تغییر | تست الزامی |
|---|---|
| یک ماژول | تست همان ماژول و وابستگی مستقیم |
| چند ماژول یا API مشترک | تست همه مصرف‌کنندگان، Host composition و contract tests |
| دیتابیس/Migration | fresh install، upgrade، schema/fingerprint، FK/integrity، backup/restore و rollback روی دیتابیس موقت |
| امنیت | تست‌های امنیتی و شبکه‌ای مرتبط، CodeQL و Dependency Audit |
| Windows-sensitive | تست ماژول به‌علاوه Windows Runtime/Storage regressions |
| مسیر ناشناخته | ماتریس محافظه‌کارانه همه ماژول‌ها و کنترل‌های مشترک؛ Full Suite میانی اجرا نشود |
| پس از تفکیک همه ماژول‌ها و ادغام در main | Full Test Suite لینوکس و ویندوز و سپس Full Project Acceptance |

تست‌های مستقل ماژول‌ها می‌توانند موازی اجرا شوند. تعویق Full Suite در میانه کار به معنی حذف تست نیست؛ تست‌های هدفمند و قراردادهای مرتبط باید همچنان کامل اجرا شوند.

## 7. وضعیت دیتابیس

- PR #985 هیچ schema یا migration را تغییر نداده است.
- دیتابیس‌های ماژول‌ها باید مالکیت مستقل، مسیر قابل تنظیم و migration نسخه‌دار داشته باشند.
- خالی بودن دیتابیس توسعه اجازه می‌دهد migrationها روی دیتابیس آزمایشی موقت با create-from-empty و upgrade آزمایش شوند؛ اما guardهای migration، fingerprint، integrity و rollback نباید حذف شوند.
- هیچ دیتابیس میزبان واقعی در این نوبت reset یا دستکاری نشده است.

## 8. ترتیب اجرایی پیشنهادی

1. بررسی و انتقال گزینشی PRهای باز، هر بار یک ماژول از main جدید.
2. تکمیل schema ownership و migrationهای Knowledge، Learning، AI Learning و Self Improvement.
3. تکمیل process lifecycle و recovery چندفرایندی Task Runtime.
4. تکمیل clean-install، import boundary، API contract و failure/restart برای همه ماژول‌ها.
5. تکمیل انتقال منطق باقی‌مانده از Host به مالک دامنه‌ای و حذف importهای مستقیم sibling.
6. تکمیل تست‌های امنیت، UI، benchmark انسانی و پذیرش میزبان واقعی.
7. تأیید `standalone = true` فقط برای ماژول‌هایی که تمام معیارهای مستقل را پاس کرده‌اند.
8. پس از ادغام همه ماژول‌ها در main، اجرای Full Test Suite و Full Project Acceptance.

## 9. وضعیت نهایی این snapshot

- PR #983 و PR #985 ادغام شده‌اند.
- تست‌های هدفمند CI برای PR #985 موفق‌اند.
- ۱۷ ماژول در مخزن موجود است، اما ۱۷ مورد هنوز `standalone = false` هستند.
- ۸ PR قدیمی باز مانده‌اند و هیچ‌کدام برای ادغام مستقیم آماده نیستند.
- Full Test Suite کامل اجرا نشده و تا دروازه نهایی اجرا نخواهد شد.
- پروژه هنوز برای انتشار نهایی یا بهره‌برداری حساس پذیرفته نشده است.


---

## 10. الحاقیهٔ اجرایی پس از PRهای #986 تا #988 — 2026-12-16

### تغییرات ادغام‌شده در main

| PR | نتیجه | دامنه و شواهد |
|---|---|---|
| [#986](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/986) | ادغام‌شده | به‌روزرسانی مستندات وضعیت پروژه، فهرست انجام‌شده/درحال انجام/باقی‌مانده و سیاست Change-Based Testing پس از #985. |
| [#987](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/987) | ادغام‌شده | تست AST مرز Import برای Storage و ثبت مالکیت فایل تست در audit. تست‌های Storage مستقل، تست‌های Windows، CodeQL، Dashboard Smoke، Module Isolation Audit و آزمون‌های انتخاب‌شده موفق شدند. |
| [#988](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/988) | ادغام‌شده | دروازهٔ clean-install مستقل Cloud Resources روی Linux و Windows، تست import boundary، اصلاح تست public API برای استفاده از import عمومی، و تکمیل metadata وابستگی اختیاری Uvicorn. |

### وضعیت Cloud Resources پس از #988

- پوشهٔ ماژول به‌تنهایی خارج از checkout کپی، نصب و تست شد؛ تست‌های ماژول در Linux و Windows موفق شدند.
- core package بدون نصب FastAPI/Pydantic/Uvicorn/HTTPX نصب و import شد؛ API اختیاری در extra جداگانه قرار دارد.
- دیتابیس موقت و خالی در آزمون ساخته شد و schema version 10 با موفقیت initialize شد؛ هیچ دیتابیس عملیاتی یا دادهٔ کاربر تغییر نکرد.
- تست AST، import مستقیم Host و siblingها و relative import خارج‌شونده از ریشهٔ package را کنترل می‌کند.
- تست‌های مستقل همهٔ ۱۷ ماژول و Host compositionهای موجود در workflow مربوط به #988 موفق شدند؛ Full Test Suite و Full Project Acceptance اجرا نشدند.

**محدودیت پذیرش:** فایل app/modules/cloud_resources/module.toml همچنان standalone = false است. دروازه‌های بسته‌بندی و اجرای core سبز شده‌اند، اما پذیرش نهایی به بازبینی کامل مصرف‌کنندگان Host/API، رفتار اختیاری peerها در محیط عملیاتی و تأیید قراردادهای داده و lifecycle وابسته است. سبز بودن clean-install به‌تنهایی مجوز تغییر پرچم نیست.

### وضعیت Storage پس از #987

تست مرز Import به Storage افزوده شده است؛ این تغییر اثبات می‌کند کد اجرایی Storage در سطح importهای ایستا از Host و siblingها عبور نمی‌کند. این تست به‌تنهایی استقلال عملیاتی، process lifecycle، migration compatibility یا پذیرش محصول را ثابت نمی‌کند. standalone در Manifest مربوط به Storage نیز false باقی می‌ماند.

### موجودی و وضعیت فعلی ماژول‌ها

هر ۱۷ ماژول موجود در فهرست بخش ۲ همچنان standalone = false دارند. بنابراین وضعیت پروژه «۱۷ ماژول با تست‌های مستقل در CI، اما بدون پذیرش نهایی استقلال عملیاتی» است؛ نباید تست موفق ماتریسی با استقلال کامل package/runtime اشتباه گرفته شود.

### کارهای باقی‌مانده با اولویت

1. **Cloud Resources:** تکمیل بازبینی Host consumers و قراردادهای Task Runtime/Research/Cloud Quota؛ سپس تصمیم مستند دربارهٔ standalone.
2. **Storage و Sandbox:** انتقال گزینشی تغییرات مفید PRهای #914 و #918 به PRهای تازه بر پایه main؛ حذف تغییرات مشترک قدیمی و جلوگیری از merge کامل PRهای واگرا.
3. **Cloud Quota:** بررسی package مستقل و clean-install Linux/Windows؛ بازسازی گزینشی PR #920.
4. **Knowledge و Learning:** تکمیل مرزهای package، ownership schema، migrationهای مستقل و قراردادهای مصرف‌کنندگان؛ بازسازی گزینشی PRهای #921 و #922.
5. **AI Learning:** تکمیل clean-install، database/lifecycle ownership و پذیرش مستقل؛ بازسازی گزینشی PR #923.
6. **Host integration:** بازبینی و انتقال فقط تغییرات ضروری PR #925؛ حذف importهای مستقیم بین siblingها و نگه‌داشتن Host به‌عنوان composition root.
7. **تمام ماژول‌ها:** آزمون runtime خارج از checkout، dependency isolation، migration/upgrade/rollback، failure/restart، API contract، telemetry و Linux/Windows.
8. **Task Runtime:** تکمیل process-level supervision، چند worker، crash recovery، cancellation، lease expiry و shutdown؛ قابلیت PR #985 فقط threadهای داخل همان process را نظارت می‌کند.
9. **محصول و امنیت:** بستن موارد باز Issue #52 و #290، آزمون انسانی UI فارسی/RTL و accessibility، benchmark ثابت کیفیت پاسخ و پذیرش میزبان هدف.
10. **دامنه‌های غایب:** طراحی/پیاده‌سازی مستقل Math، Language/NLP، Vision و Audio؛ این‌ها جزو ۱۷ ماژول فعلی نیستند.

### تصمیم قطعی تست و ادغام

- PR #988 تمام تست‌های هدفمند، ماتریس مستقل ماژول‌ها، Host composition، clean-install Linux/Windows، Module Isolation Audit، Dependency Audit، CodeQL و Dashboard Smoke را با موفقیت گذراند.
- Full Test Suite لینوکس/ویندوز و Full Project Acceptance در این مرحله اجرا نشدند.
- تست‌های مستقل می‌توانند موازی اجرا شوند؛ تغییرات مشترک باید قراردادها و تمام مصرف‌کنندگان مستقیم را پوشش دهند.
- PRهای قدیمی #914 و #918–#923 و #925 هنوز روی شاخهٔ قدیمی هستند؛ ادغام کامل آن‌ها ممنوع است. فقط تغییرات منحصربه‌فرد و بازبینی‌شده باید روی شاخهٔ جدید از main منتقل شوند.
- Full Test Suite فقط پس از تکمیل استقلال عملیاتی همهٔ ماژول‌ها و ادغام آن‌ها در main اجرا می‌شود.



---

## الحاقیه ۱۱ — وضعیت پس از PRهای #989 و #990، 2026-12-16

### تغییرات ادغام‌شده

- PR #989 با commit `2519b9b593be016c1e73af07d576201aa9fc8356` ادغام شد و وضعیت پس از PRهای #986 تا #988 را در مستندات ثبت کرد.
- PR #990 با commit `5fce6c5464c771f23e0b8e45f56cda9c869689dc` ادغام شد.
  - تست regression برای `discover_task_handlers` اضافه شد تا وقتی `base_url` صریح به تابع داده می‌شود، مقدار قدیمی `base_url_env` نتواند endpoint ماژول را به origin دیگری هدایت کند.
  - workflow تست‌ها طوری تغییر کرد که تغییر در `tests/test_module_http_integration.py` تست‌های startup و versioned HTTP integration را اجرا کند.
  - تست Host startup و HTTP integration، تست‌های هدفمند عمومی، Independent Module Tests، Module Isolation Audit، CodeQL و Dependency Audit روی exact-head موفق شدند.
  - ماتریس Independent Module Tests در این PR تمام ۱۷ ماژول را به‌صورت موازی اجرا کرد؛ این انتخاب محافظه‌کارانه بود، چون فایل تست مشترک هنوز در mapping مالکیت تست‌ها دسته‌بندی نشده است. پوشش کاهش نیافت؛ بهینه‌سازی mapping باید در تغییر مستقل CI انجام شود.
- PR #925 بسته شد، نه به‌عنوان merged؛ اصلاح اصلی آن از قبل در main وجود داشت و تست regression آن در PR #990 اضافه شد. شاخه منبع حفظ شده و تغییرات دیگر آن merged تلقی نمی‌شوند.

### شواهد تست PR #990

| کنترل | نتیجه |
|---|---|
| Tests (شامل Host startup و versioned module HTTP integration) | موفق |
| Independent Module Tests — ماتریس ۱۷ ماژول | موفق |
| Module Isolation Audit | موفق |
| CodeQL Security Analysis | موفق |
| Dependency Audit | موفق |
| Full Test Suite لینوکس/ویندوز | اجرا نشد؛ طبق سیاست تعویق |

هیچ Full Test Suite یا Full Project Acceptance در این مرحله اجرا نشد.

### بررسی مجدد ۱۷ manifest

در HEAD پس از PR #990، هر ۱۷ فایل `app/modules/*/module.toml` خوانده شد. مقدار `standalone = false` در همه آن‌ها باقی است. همچنین هر ۱۷ ماژول در manifest مالکیت دیتابیس دارند؛ schema versionهای اعلام‌شده در manifestها برای ماژول‌هایی که نسخه مشخص کرده‌اند عبارت‌اند از:

| ماژول | Schema version |
|---|---:|
| ai_learning | 7 |
| cloud_quota | 2 |
| cloud_resources | 10 |
| experience | 7 |
| knowledge | 3 |
| learning | 6 |
| llm_runtime | 1 |
| platform_adapters | 0 |
| programming | 1 |
| quality | 1 |
| research | 1 |
| sandbox | 1 |
| self_improvement | 1 |

برای autonomous_engineering، chat، storage و task_runtime در manifest مقدار schema_version صریح گزارش نشده است؛ این موضوع به‌تنهایی به معنی نبود دیتابیس یا نبود migration نیست و باید از کد migration و آزمون fresh/upgrade استخراج شود.

**نتیجه:** موفقیت تست مستقل ۱۷ ماژول معیار کافی برای فعال‌کردن `standalone=true` نیست. هیچ ماژولی هنوز از دروازه پذیرش عملیاتی مستقل عبور نکرده است.

### فهرست کارهای باز — snapshot فعلی

1. **استقلال ماژول‌ها:** تکمیل clean-install خارج از checkout، نبود import از Host و siblingها، dependencyهای اختیاری، API مستقل، configuration، lifecycle، shutdown، telemetry، persistence و recovery برای تمام ۱۷ ماژول.
2. **تست مرز معماری:** برای تمام ماژول‌ها تست AST و contract boundary هم‌سطح ایجاد شود؛ در HEAD فعلی بعضی ماژول‌ها تست architecture صریح دارند و برخی هنوز ندارند.
3. **CI مبتنی بر دامنه تغییر:** نگاشت فایل‌های تست مشترک به مالک/مصرف‌کننده واقعی تکمیل شود تا یک تست محدودِ چندماژولی باعث اجرای غیرضروری ماتریس همه ۱۷ ماژول نشود؛ تغییرات workflow و مسیرهای واقعاً مشترک همچنان باید ماتریس کامل وابسته را اجرا کنند.
4. **Database ownership:** برای هر دیتابیس، نسخه schema، ترتیب migration، fresh install، upgrade از نسخه قبل، FK/integrity، backup، rollback و حفظ داده در failure با دیتابیس موقت تست شود.
5. **Task Runtime:** supervisor فعلی فقط threadهای همان process را مدیریت می‌کند؛ process restart، چندفرایندی، چند worker، lease expiry، retry، cancellation، fencing و shutdown کامل باقی است.
6. **PRهای قدیمی:** #914، #918، #919، #920، #921، #922 و #923 همچنان بر پایه شاخه قدیمی هستند. برای هرکدام باید فایل‌به‌فایل مشخص شود چه قابلیت‌هایی قبلاً در main جایگزین شده و چه delta منحصربه‌فردی هنوز لازم است. ادغام مستقیم ممنوع است.
7. **Issue #769:** بازسازی گزینشی کارهای باقی‌مانده از PRهای قدیمی بسته‌شده، شامل جلوگیری از حذف شواهد candidateهای Learning، سخت‌گیری URL/SSRF، validation شناسه API، ACL/Runner، lease fencing، Codex/Ollama context و API inventory.
8. **امنیت:** تکمیل بررسی مستقل مرز شبکه Ollama در Issue #52 و تست امنیتی SSRF، authentication، secret handling، sandbox و process boundaries.
9. **پذیرش UI:** تکمیل Issue #290 شامل فارسی/RTL، accessibility، responsive، keyboard/screen-reader و سناریوهای end-to-end.
10. **دامنه‌های محصول غایب:** طراحی و پیاده‌سازی مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در موجودی ۱۷ ماژول فعلی وجود ندارند.
11. **پذیرش نهایی:** فقط پس از تکمیل استقلال، ادغام همه ماژول‌ها در main و موفقیت تست‌های قراردادی/امنیتی/دیتابیس، Full Test Suite و Full Project Acceptance اجرا شوند.

### قاعده بدون تغییر

تا زمانی که همه ۱۷ ماژول مستقل نشده و تغییراتشان در main ادغام نشده‌اند، Full Test Suite اجرا نمی‌شود. تست‌های هدفمند ماژول، وابستگی مستقیم، قرارداد مشترک، migration و امنیت همچنان باید در هر PR مرتبط اجرا شوند.


---

## الحاقیه ۱۲ — وضعیت اجرایی پس از PRهای #992 تا #1002، 2026-12-19

### تغییرات ادغام‌شده در main

| PR | دامنه | نتیجهٔ کنترل‌های هدفمند |
|---|---|---|
| [#992](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/992) | Sandbox: تست مرز معماری و clean-install | ماتریس ایزولهٔ ۱۷ ماژول، Host compositionهای موجود، Windows regressions و کنترل‌های package موفق؛ Full acceptance و Full Suite skipped |
| [#993](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/993) | Storage: clean-install Linux/Windows و قراردادهای backup | تست‌های ایزوله، Host composition و Windows regressions موفق؛ Full Suite skipped |
| [#994](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/994) | Knowledge: جداسازی core از HTTP optional dependencies و import boundary | تست‌های Knowledge، packaging و migration موقت موفق؛ Full Suite skipped |
| [#995](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/995) | Learning: core مستقل، public imports، schema/migration و clean-install | تست‌های هدفمند، Host composition، Windows regressions و schema tests موفق؛ Full Suite skipped |
| [#997](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/997) | AI Learning: packaging، import boundary و clean-install | clean-install Linux/Windows، تست‌های ماژول، CodeQL و Dependency Audit موفق؛ Full Suite skipped |
| [#1000](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1000) | Task Runtime: clean-install Linux/Windows و تست‌های ایزوله | هر دو سیستم‌عامل، تست‌های هدفمند، CodeQL و Dependency Audit موفق؛ Full Suite skipped |
| [#1001](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1001) | Cloud Quota: sibling boundaries و پذیرش mainline | تست Cloud Quota و Cloud Resources، migration/registry مرتبط، Linux/Windows clean-install، CodeQL و Dependency Audit موفق؛ Full Suite skipped |
| [#1002](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1002) | Experience: clean-install مستقل Linux/Windows | workflow اختصاصی، تست‌های هدفمند، CodeQL، Dependency Audit، Module Isolation Audit و Browser E2E موفق؛ سپس PR در main ادغام شد |

تست‌های ایزولهٔ ۱۷ ماژول در برخی PRها به‌علت تغییرات مشترک/ownership mapping به‌صورت ماتریس محافظه‌کارانه اجرا شدند؛ این اجرا Full Test Suite نیست. Full Suite لینوکس/ویندوز و Full Project Acceptance در این PRها اجرا نشده‌اند.

### وضعیت دقیق پس از ادغام #1002

- آخرین commit ادغام‌شده: `2892b7b1fe8ad374a7ac36e4a1ec4fc0d39f079e`؛ PR #1002.
- در بررسی HEAD فعلی، ۱۷ پوشهٔ ماژول وجود دارد.
- هر ۱۷ فایل `app/modules/*/module.toml` همچنان `standalone = false` دارند؛ هیچ ماژولی نباید هنوز «استقلال عملیاتی کامل» تلقی شود.
- در زمان بررسی، هیچ PR بازی در مخزن باقی نمانده بود.
- برای PR #1002، تمام کنترل‌های ثبت‌شده روی exact head سبز بودند؛ merge با همان head SHA انجام شد.
- در PRهای #992 تا #1001، کنترل Full project acceptance و Full test suite عمداً skipped ماندند.

### جدول وضعیت ماژول‌ها

| ماژول | پیشرفت ثبت‌شده | مواردی که هنوز مانع standalone هستند |
|---|---|---|
| Sandbox | package boundary، clean-install و تست‌های ایزوله | پذیرش کامل شبکه/ACL/runner، lifecycle و Host cutover |
| Storage | import boundary، clean-install دو سیستم‌عامل، backup contract | مالکیت کامل persistence همه مصرف‌کنندگان، upgrade/rollback و بازیابی عملیاتی |
| Knowledge | core packaging، public API، import boundary | انتقال کامل داده/Schema legacy، قراردادهای Host و مصرف‌کنندگان |
| Learning | core packaging، public imports، migration و clean-install | Host task ownership، reviewer contract با Knowledge، cutover داده و lifecycle |
| AI Learning | core packaging، import boundary و clean-install | مالکیت داده/Schema، Host composition و پذیرش browser/runner عملیاتی |
| Task Runtime | thread supervisor قبلی و clean-install Linux/Windows | process-level recovery، multi-process workers، lease expiry/fencing، cancellation و shutdown کامل |
| Cloud Quota | جداسازی sibling boundary و clean-install Linux/Windows | provider failure/consent، lifecycle و قرارداد عملیاتی با Host |
| Experience | clean-install Linux/Windows و تست‌های ایزوله | پذیرش کامل UX، accessibility، telemetry و Host consumer lifecycle |
| Cloud Resources | clean-install و تست core قبلی | قراردادهای کامل Task Runtime/Research/Quota و Host API lifecycle |
| Autonomous Engineering | تست‌های ایزوله و Host composition موجود | runner lifecycle، process isolation، restart/rollback و وابستگی‌های عملیاتی |
| Chat | تست‌های ماتریسی | clean-install و API/lifecycle مستقل و Host contract |
| LLM Runtime | تست‌های ماتریسی | clean-install، provider lifecycle، network/security و failure contracts |
| Platform Adapters | تست‌های ماتریسی | clean-install و پذیرش مستقل provider/OS adapters |
| Programming | تست‌های ماتریسی | clean-install، ابزار/runner boundary و API مستقل |
| Quality | تست‌های ماتریسی | clean-install و قراردادهای کیفیت مستقل |
| Research | تست‌های ماتریسی و Host composition | clean-install، provider/security و lifecycle مستقل |
| Self Improvement | تست‌های ماتریسی و Host/GitHub composition | clean-install، approval/security و data lifecycle |

«تست ماتریسی موفق» فقط نشان می‌دهد تست‌های انتخاب‌شدهٔ آن ماژول در محیط CI پاس شده‌اند؛ جایگزین clean-install مستقل، اجرای خارج از checkout، قراردادهای API، مالکیت داده و آزمون عملیاتی نیست.

### اولویت بعدی

1. Autonomous Engineering و LLM Runtime: ابتدا مرزهای runner/provider، شبکه، secrets، process lifecycle و clean-install خارج از checkout.
2. Chat و Platform Adapters: جداسازی کامل API و OS/provider adapters از Host.
3. Programming و Research: اجرای مستقل ابزارها و providerها با محدودیت‌های امنیتی و قراردادهای قابل نسخه‌بندی.
4. Quality و Self Improvement: تثبیت قرارداد داده، approval و persistence مستقل.
5. تکمیل قراردادهای Host برای هشت ماژولی که clean-install اختصاصی یا تغییرات استقلالی اخیر گرفته‌اند.
6. تکمیل تست‌های DB: fresh install، upgrade از نسخه قبل، schema fingerprint، FK/integrity، backup/restore و rollback برای هر مالک schema روی DB موقت.
7. تکمیل issueهای امنیتی و UI، سپس بازبینی پذیرش محصول.

### قاعده Full Suite

تا وقتی هر ۱۷ ماژول تمام معیارهای استقلال عملیاتی را پاس نکرده و تغییرات نهایی آن‌ها در `main` ادغام نشده، Full Test Suite اجرا نشود. تست‌های هدفمند، migration، قراردادها، امنیت، clean-install و تست‌های سیستم‌عامل متناسب با تغییر همچنان اجباری هستند.


---

## الحاقیه ۱۳ — وضعیت پس از ادغام PR #1004، 2026-12-19

### نتیجه ادغام

- PR [#1004](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1004) با عنوان پذیرش clean-install مستقل Autonomous Engineering در Linux و Windows ادغام شد.
- SHA ادغام در `main`: `95135b116e787e292d298f01d4ed3f2775d0d158`.
- SHA دقیق head تأییدشده: `c26d48acd70cf4fa194f9d80368f5ab8e0fa8a68`.
- PR پس از سبزشدن کنترل‌های هدفمند ادغام شد.
- پس از ادغام #1004 هیچ PR کدنویسی بازی باقی نماند؛ سپس PR مستنداتی #1005 برای ثبت همین snapshot باز شد.
- PRهای قدیمی #914، #918، #919، #920، #921، #922، #923 و #925 بسته و ادغام‌نشده‌اند؛ branchهای آن‌ها نباید به‌عنوان تغییرات واردشده به main محسوب شوند. انتقال هر قابلیت منحصربه‌فرد باید به‌صورت گزینشی و روی branch تازه از main انجام شود.

### تغییرات PR #1004

1. وابستگی‌های تست ماژول تکمیل شد؛ pytest در test extra قرار گرفت و Workflow هر دو سیستم‌عامل، extraهای `http,test` را نصب می‌کند.
2. تست‌های broker setup، Public API و status adapters به importهای package-owned منتقل شدند و دیگر برای اجرای مستقل به مسیرهای `app.*` وابسته نیستند.
3. اجرای مستقیم POSIX State Broker برای source package، installed package و ZIP broker archive اصلاح شد؛ مسیر archive از zipimport loader به‌دست می‌آید و importهای داخلی به‌صورت static باقی مانده‌اند.
4. Workflow مستقل Linux/Windows و ownership آن در `scripts/module_migration/file_ownership.json` ثبت شد.
5. نصب مستقل خارج از checkout و smoke test برای Public API در هر دو سیستم‌عامل اجرا شد.

### شواهد exact-head CI

| کنترل | نتیجه |
|---|---|
| Autonomous Engineering clean-install Linux | ۲۳۳ موفق، ۵ ردشده |
| Autonomous Engineering clean-install Windows | ۲۱۴ موفق، ۲۴ ردشده |
| Public API clean-install Linux و Windows | موفق |
| Independent Module Tests | همه ۱۷ ماژول موفق |
| Host Compositionهای انتخاب‌شده | موفق |
| Module Isolation Audit | موفق |
| Dependency Audit | موفق |
| CodeQL | موفق |
| Browser E2E | موفق |
| تست‌های هدفمند عمومی | موفق |
| Windows Storage/Runtime regressions | موفق |
| تست تغییر دامنه و dependency scope | ۵ موفق |
| Full Test Suite و Full Project Acceptance | عمداً اجرا نشدند |

در تست‌های مستقل، کپی ماژول خارج از checkout ساخته شد و فقط خود Autonomous Engineering و dependencyهای اعلام‌شده نصب شدند. این آزمون، وابستگی پنهان به مخزن اصلی را بررسی می‌کند؛ اما به‌تنهایی استقلال عملیاتی کامل ماژول را ثابت نمی‌کند.

### رعایت سیاست Change-Based Testing

در PR #1004 مقدار انتخاب CI برابر `full=false` بود. به‌علت تغییر Workflow و ownership manifest، ماتریس محافظه‌کارانهٔ تست ۱۷ ماژول و قراردادهای Host اجرا شد؛ تست‌های Windows نیز به‌دلیل تغییرات حساس به سیستم‌عامل اجرا شدند. این اجرای گستردهٔ هدفمند، Full Test Suite نبود.

- تست Full Project Acceptance در CI با وضعیت skipped باقی ماند.
- Full Test Suite ویندوز skipped ماند.
- Full Suite لینوکس تا تکمیل پذیرش استقلال ماژول‌ها deferred ماند.
- تست‌های migration/restore ویندوز روی دیتابیس‌های موقت اجرا شدند؛ PR #1004 هیچ migration جدیدی به دیتابیس پروژه اضافه نکرد و دیتابیس حاوی دادهٔ کاربر تغییر نکرد.

### وضعیت ۱۷ ماژول پس از PR #1004

هر ۱۷ فایل `app/modules/*/module.toml` مجدداً بررسی شدند و مقدار `standalone = false` در همهٔ آن‌ها باقی است.

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering | بسته‌بندی/تست مستقل در دامنه‌های مشخص پذیرفته شده؛ استقلال عملیاتی کامل هنوز تأیید نشده است |
| نیازمند پذیرش clean-install اختصاصی و تکمیل مرزها | chat، llm_runtime، platform_adapters، programming، quality، research، self_improvement | کار مستقل‌سازی و پذیرش اختصاصی باقی است |

موفقیت ماتریس تست برای یک ماژول به معنی تکمیل clean-install، Public API، lifecycle، shutdown، configuration، telemetry، persistence، recovery، امنیت و Host cutover آن نیست.

### وضعیت دیتابیس

- برای هر ۱۷ ماژول، مالکیت دیتابیس در قراردادهای migration ثبت شده است و Module Isolation Audit موفق بوده است.
- نسخه‌های schema اعلام‌شده در manifestها: ai_learning=7، cloud_quota=2، cloud_resources=10، experience=7، knowledge=3، learning=6، llm_runtime=1، platform_adapters=0، programming=1، quality=1، research=1، sandbox=1 و self_improvement=1.
- در manifest ماژول‌های autonomous_engineering، chat، storage و task_runtime مقدار صریح `schema_version` گزارش نشده است. برای این چهار مورد باید نسخه واقعی schema از کد migration استخراج و در قرارداد مستند شود؛ نبود این مقدار به‌تنهایی اثبات نمی‌کند که migration وجود ندارد.
- برای هر ماژول باید fresh install، upgrade از نسخه قبل، checksum، FK/integrity، حفظ داده هنگام failure، backup/restore و rollback با دیتابیس موقت اجرا شود.
- هیچ دیتابیس دارای دادهٔ کاربر در PR #1004 تغییر نکرد.

### کارهای باز و مراجع پیگیری

| اولویت | کار باقی‌مانده | مرجع |
|---|---|---|
| P0 | تکمیل استقلال عملیاتی ۱۷ ماژول، clean-install خارج از checkout، lifecycle و Host cutover | برنامه استقلال ماژول‌ها |
| P1 | انتقال گزینشی قابلیت‌های منحصربه‌فرد PRهای قدیمی بسته‌شده؛ بدون merge مستقیم branchهای واگرا | Issue #769 |
| P1 | بررسی مستقل امنیت مرز شبکه Ollama و ثبت نظر reviewer مستقل | Issue #52 |
| P1 | تکمیل UI فارسی/RTL، accessibility، responsive و پذیرش end-to-end | Issue #290 |
| P1 | تکمیل تست‌های migration، schema compatibility، backup/restore و rollback برای تمام مالکیت‌های دیتابیس | قراردادهای دیتابیس |
| P2 | تکمیل process-level recovery، multi-worker، lease expiry/fencing، cancellation و shutdown در Task Runtime | معماری Task Runtime |
| P2 | clean-install و قراردادهای مستقل برای Chat، LLM Runtime، Platform Adapters، Programming، Quality، Research و Self Improvement | ماتریس استقلال |
| P2 | بازبینی موارد قدیمی Issue #769 شامل URL/SSRF، API identifier validation، ACL/Runner، lease fencing، Codex/Ollama context و API inventory | Issue #769 |
| P3 | افزودن دامنه‌های غایب Math، Language/NLP، Vision و Audio به معماری ماژولار مستقل | نقشهٔ محصول |

در پایان این بررسی سه Issue باز باقی مانده‌اند: #52، #290 و #769. هیچ‌یک نباید صرفاً به‌دلیل بسته‌شدن PRهای قدیمی بسته تلقی شوند.

### شرط اجرای Full Test Suite

تا وقتی تمام ۱۷ ماژول معیارهای استقلال عملیاتی را پاس نکرده‌اند و تغییرات نهایی آن‌ها در `main` ادغام نشده‌اند، Full Test Suite و Full Project Acceptance اجرا نشوند. تست‌های هدفمند ماژول، وابستگی مستقیم، قرارداد مشترک، migration، امنیت، clean-install و تست‌های سیستم‌عامل متناسب با تغییر همچنان الزامی هستند.


---

## الحاقیه ۱۴ — وضعیت پس از ادغام PR #1006، 2026-12-19

### تغییرات تکمیل‌شده

- PR #1006 با عنوان `ci(chat): add isolated clean-install acceptance` در `main` ادغام شد.
- Branch: `module/chat-clean-install-acceptance`.
- SHA دقیق بررسی‌شده: `c0cedfce6dd335b809017626a49e6688c1c6a3db`.
- Merge commit: `5067eb2d7bd008983c9669ae956d856236f65d54`.
- Workflow مستقل Chat، ماژول را خارج از checkout کپی می‌کند، تست‌های خودش را اجرا می‌کند و نصب پایه را بدون وابستگی‌های اختیاری HTTP/test اعتبارسنجی می‌کند.
- سه import وابسته به Host در تست‌های Chat به importهای package-owned اصلاح شدند.
- تست‌های Chat در Linux و Windows هرکدام ۴۱ مورد موفق داشتند.
- core smoke test در هر دو سیستم‌عامل موفق شد؛ ذخیره‌سازی conversation و audit نیز بررسی شد.
- Independent Module Tests برای هر ۱۷ ماژول و Host compositionهای منتخب موفق شدند.
- Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E و Windows Storage/Runtime regressions موفق شدند.
- Full Test Suite عمداً اجرا نشد؛ job کامل Windows skipped ماند.
- پس از ادغام، SHA شاخه main برابر `5067eb2d7bd008983c9669ae956d856236f65d54` تأیید شد و هیچ PR بازی باقی نماند.

### وضعیت به‌روزشده ۱۷ ماژول

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering، chat | تست نصب/اجرای مستقل در دامنه‌های مشخص ثبت شده؛ استقلال عملیاتی کامل هنوز تأیید نشده است |
| نیازمند پذیرش clean-install اختصاصی کامل یا تکمیل شواهد | llm_runtime، platform_adapters، programming، quality، research، self_improvement | باید پذیرش دقیق روی main جاری، مرزها، قرارداد مصرف‌کنندگان و lifecycle تکمیل شود |

**توضیح مهم:** برای LLM Runtime و Platform Adapters فایل workflow مستقل در مخزن وجود دارد؛ بنابراین این دو ماژول فاقد workflow نیستند. با این حال، وجود workflow یا تست‌های موفق تاریخی، به‌تنهایی پذیرش کامل روی head فعلی و استقلال عملیاتی را اثبات نمی‌کند. برای Programming، Quality، Research و Self Improvement نیز باید شواهد workflow و پوشش پذیرش فعلی مجدداً ارزیابی شود.

### وضعیت فعلی CI و ادغام

- PR #1006 تنها PR کدنویسی این مرحله بود و با CI هدفمند سبز ادغام شد.
- فهرست PRهای باز پس از ادغام خالی بود.
- Issueهای باز: #52 (بازبینی امنیت مستقل)، #290 (پذیرش محصول و UI)، #769 (انتقال گزینشی و بازآزمایی کارهای PRهای قدیمی).
- PRهای قدیمی بسته‌شده و ادغام‌نشده همچنان منبع احتمالی قابلیت‌های قابل انتقال‌اند؛ هیچ‌کدام نباید بدون استخراج diff منحصربه‌فرد و تست مجدد وارد main شوند.

### اولویت بعدی

1. تکمیل پذیرش و شواهد فعلی LLM Runtime و Platform Adapters، بدون تغییر `standalone = false` تا زمان اثبات همه معیارها.
2. تکمیل پذیرش Programming، Quality، Research و Self Improvement.
3. رفع وابستگی‌های مستقیم باقی‌مانده Host و مصرف‌کنندگان به پیاده‌سازی داخلی ماژول‌ها؛ جایگزینی با قرارداد نسخه‌دار و کلاینت مستقل.
4. تکمیل migration/schema ownership، lifecycle، shutdown، cancellation، telemetry، persistence و recovery برای همه ماژول‌ها.
5. انتقال گزینشی قابلیت‌های مفید Issue #769 در PRهای کوچک و مجزا.
6. بازبینی مستقل امنیتی Issue #52 و گیت‌های محصول Issue #290.

### سیاست تست بدون تغییر

تا زمان تکمیل استقلال عملیاتی تمام ۱۷ ماژول و ادغام تغییراتشان در `main`، Full Test Suite و Full Project Acceptance اجرا نمی‌شوند. تست‌های هدفمند هر تغییر، وابستگی‌های مستقیم، قراردادهای مشترک، migration، امنیت و سیستم‌عامل همچنان الزامی‌اند. دیتابیس‌های تستی می‌توانند برای آزمون fresh-install/upgrade/rollback استفاده شوند؛ هیچ migration یا داده‌ای نباید صرفاً برای سبز کردن تست، بدون قرارداد و آزمون سازگاری حذف شود.


---

## الحاقیه ۱۵ — وضعیت پس از ادغام PR #1008، 2026-12-19

### تغییرات تکمیل‌شده

- PR #1008 با عنوان `ci(programming): add isolated clean-install acceptance` در `main` ادغام شد.
- Branch: `module/programming-clean-install-acceptance`.
- SHA دقیق بررسی‌شده: `3817980b358ab4b78d078699d91dd01df8be9aca`.
- Merge commit: `5d8690bc3b38ba119135f7beb26a0463eedddb6f`.
- Workflow مستقل Programming روی Linux و Windows، ماژول را خارج از checkout نصب می‌کند، تست‌های متعلق به ماژول را اجرا می‌کند و smoke test نصب package را بدون importهای Host انجام می‌دهد.
- دو فایل تست Programming که از مسیرهای `app.modules.programming` استفاده می‌کردند به importهای package-owned اصلاح شدند.
- تست‌های Programming در Linux و Windows هرکدام ۴۰ مورد موفق داشتند و clean-install smoke test هر دو سیستم‌عامل موفق شد.
- Independent Module Tests برای هر ۱۷ ماژول و Host compositionهای منتخب موفق شدند.
- Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E، تست‌های هدفمند repository و Windows Storage/Runtime regressions موفق شدند.
- CI selector اجرای Full Test Suite را فعال نکرد؛ Full Test Suite و Full Project Acceptance همچنان عمداً اجرا نشده‌اند.
- `standalone = false` برای Programming حفظ شد؛ این PR فقط شواهد clean-install را اضافه می‌کند و ادعای استقلال عملیاتی کامل ندارد.

### وضعیت به‌روزشده ۱۷ ماژول

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering، chat، programming | پذیرش نصب/اجرای مستقل در دامنه‌های مشخص ثبت شده؛ استقلال عملیاتی کامل هیچ‌کدام صرفاً با این تست‌ها اثبات نمی‌شود |
| نیازمند تکمیل یا ارزیابی مجدد پذیرش اختصاصی | llm_runtime، platform_adapters، quality، research، self_improvement | workflowهای موجود و شواهد آن‌ها باید روی main جاری بررسی و شکاف‌های clean-install و قراردادها تکمیل شود |

**توضیح:** LLM Runtime و Platform Adapters از قبل workflow مستقل دارند؛ این موارد نباید به‌عنوان ماژول فاقد workflow گزارش شوند. برای Quality و Self Improvement نیز workflowهای محدود/ویندوزی وجود دارند، اما پذیرش کامل دو سیستم‌عامل و استقلال عملیاتی هنوز تأیید نشده است. برای Research پذیرش clean-install اختصاصی کامل همچنان باید ایجاد و اجرا شود.

### کارهای باقی‌مانده

1. تکمیل و بازبینی پذیرش clean-install و قراردادهای LLM Runtime و Platform Adapters روی main جاری.
2. افزودن/تکمیل پذیرش Linux و Windows برای Quality و Self Improvement.
3. ایجاد پذیرش clean-install اختصاصی Linux و Windows برای Research.
4. تکمیل معیارهای استقلال عملیاتی هر ۱۷ ماژول: API عمومی نسخه‌دار، نصب خارج از checkout، lifecycle، configuration، shutdown، cancellation، telemetry، persistence، recovery، امنیت و Host cutover.
5. استخراج و ثبت نسخه واقعی schema برای ماژول‌هایی که `schema_version` صریح ندارند و اجرای تست‌های fresh-install، upgrade، integrity، rollback و backup/restore.
6. انتقال گزینشی و بازآزمایی قابلیت‌های مفید PRهای قدیمی ذیل Issue #769؛ از ادغام مستقیم branchهای قدیمی خودداری شود.
7. بازبینی مستقل امنیتی Issue #52؛ موفقیت CodeQL جایگزین بازبینی مستقل نیست.
8. تکمیل پذیرش محصول، UI/UX، accessibility، resilience و ارزیابی کیفیت ذیل Issue #290.
9. بررسی workflow رویداد push در `.github/workflows/autonomous-codex-engineering.yml` که قبلاً در برخی اجراها بدون job پایان یافته است.

### سیاست Change-Based Testing و شرط Full Test Suite

- تغییر محدود به یک ماژول: تست‌های همان ماژول و وابستگی‌های مستقیم آن.
- تغییر قرارداد یا workflow مشترک: تست ماژول‌های وابسته، Host composition و ممیزی‌های جداسازی/وابستگی.
- تغییر دیتابیس: migration، سازگاری schema، integrity، rollback و backup/restore با دیتابیس موقت.
- تغییر امنیتی: تست‌های امنیتی متناسب با سطح تغییر و بازبینی مستقل در موارد لازم.
- تست‌های مستقل ماژول‌ها در صورت امکان موازی اجرا شوند.
- تا زمانی که استقلال عملیاتی تمام ۱۷ ماژول اثبات و تغییرات نهایی آن‌ها در `main` ادغام نشده‌اند، Full Test Suite و Full Project Acceptance اجرا نشوند.

PR #1008 هیچ migration تولیدی یا داده کاربری را تغییر نداد؛ تست‌های دیتابیس در محیط‌های موقت اجرا شدند.


---

## الحاقیه ۱۶ — وضعیت پس از ادغام PR #1010، 2026-12-19

### پذیرش Research تکمیل شد

- PR #1010 با عنوان `ci(research): add isolated clean-install acceptance` در `main` ادغام شد.
- Branch: `module/research-clean-install-acceptance`.
- SHA دقیق بررسی‌شده: `f2b80832f18f1a7b89ba2decf79ee9011510b7ed`.
- Merge commit: `ee570a0cf555c4d6baf89c89f1e8cdf5b5f2fa33`.
- چهار تست که از importهای وابسته به Host استفاده می‌کردند به importهای package-owned اصلاح شدند.
- extra تست در `pyproject.toml` شامل pytest و وابستگی TestClient شد.
- workflow اختصاصی Research روی Linux و Windows، کپی ماژول خارج از checkout، نصب تست، اجرای تست‌های خود ماژول و smoke نصب core را اجرا می‌کند.
- تست‌های اختصاصی Research: Linux **۱۰۵ passed** و Windows **۱۰۵ passed**.
- در هر دو سیستم‌عامل، core clean-install زیر `python -I -S` با دیتابیس SQLite موقت موفق شد؛ importهای Host و وابستگی‌های اختیاری در این smoke حاضر نبودند.
- Research Host composition و Research در Independent Module Tests موفق شدند.
- Independent Module Tests تمام ۱۷ ماژول و Host compositionهای مرتبط موفق شدند.
- Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E، تست‌های هدفمند repository و Windows Storage/Runtime regressions موفق شدند.
- CI selector مقدار `full=false` را انتخاب کرد؛ Full Test Suite و Full Project Acceptance اجرا نشدند.
- هیچ دیتابیس تولیدی یا داده کاربری تغییر نکرد؛ smoke از دیتابیس موقت runner استفاده کرد.
- `standalone = false` حفظ شد؛ پذیرش clean-install به‌تنهایی استقلال عملیاتی کامل را ثابت نمی‌کند.

### وضعیت پذیرش clean-install ماژول‌ها

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| دارای پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering، chat، programming، research | ۱۳ ماژول؛ استقلال عملیاتی کامل هنوز برای هیچ‌کدام صرفاً با این تست‌ها اثبات نشده است |
| نیازمند تکمیل/بازبینی پذیرش اختصاصی | llm_runtime، platform_adapters، quality، self_improvement | ۴ ماژول |

**جزئیات چهار مورد باقی‌مانده:**

- **LLM Runtime:** workflow مستقل Linux/Windows از قبل وجود دارد؛ اجرای پذیرش روی main جاری، بازبینی بسته‌بندی و تأیید smoke core و قراردادها باید به‌عنوان شواهد رسمی ثبت شود.
- **Platform Adapters:** workflow مستقل Linux/Windows از قبل وجود دارد؛ پذیرش نهایی و بررسی وابستگی‌ها/CLI و پایداری محیطی باید روی main جاری تأیید شود.
- **Quality:** workflow فعلی Windows-only است؛ پذیرش Linux و آزمون‌های نصب خارج از checkout و core package لازم است.
- **Self Improvement:** workflow فعلی Windows-only است؛ پذیرش Linux و بررسی core package و قراردادهای GitHub/Host لازم است.

### کارهای بعدی

1. تکمیل پذیرش نهایی LLM Runtime و Platform Adapters با اجرای exact-head workflowهای موجود روی تغییرات هدفمند و ثبت شواهد.
2. افزودن پذیرش Linux و تکمیل clean-install دو سیستم‌عامل برای Quality و Self Improvement.
3. پس از پذیرش clean-install تمام ۱۷ ماژول، اجرای ارزیابی استقلال عملیاتی کامل: lifecycle، configuration، shutdown، cancellation، telemetry، persistence، recovery، امنیت، versioned APIs و Host cutover.
4. بازبینی تناسب dependency metadata ماژول Research: README هسته را standard-library-only معرفی می‌کند، در حالی که `pyproject.toml` هنوز FastAPI، Pydantic و OpenTelemetry را در dependencies اجباری دارد. smoke core با `--no-deps` موفق است؛ اصلاح metadata باید با تفکیک صحیح extraهای HTTP و قرارداد `module.toml` در PR مستقل انجام شود.
5. تکمیل قراردادهای schema و migration، از جمله نسخه schema صریح برای ماژول‌هایی که در manifest فاقد آن هستند.
6. ادامه کارهای امنیتی Issue #52، پذیرش محصول Issue #290 و انتقال گزینشی موارد مفید Issue #769.

### سیاست تست بدون تغییر

تا زمان اثبات استقلال عملیاتی همه ۱۷ ماژول و ادغام تغییرات نهایی آن‌ها در `main`، Full Test Suite و Full Project Acceptance اجرا نمی‌شوند. تست‌های هدفمند ماژول و وابستگی مستقیم، قراردادهای مشترک، migration، امنیت و سیستم‌عامل متناسب با دامنه تغییر الزامی باقی می‌مانند. تغییر workflow و ownership manifest به‌عنوان تغییر مشترک، اجرای تمام ماتریس ماژول‌ها و Host compositionهای مربوط را فعال کرد؛ این اجرا Full Test Suite نبود.


---

## الحاقیه ۱۷ — وضعیت پس از ادغام PR #1012، 2026-12-19

### پذیرش Quality تکمیل شد

- PR #1012 با عنوان `ci(quality): add Linux and Windows clean-install acceptance` در `main` ادغام شد.
- Branch: `module/quality-linux-windows-acceptance`.
- SHA دقیق بررسی‌شده: `8576b7c2ff074b969f961cbfa145fb8f23d4828d`.
- Merge commit: `db7c3963cedd028135bc53f30251370e994b2325`.
- سه تست Quality که از importهای `app.modules.quality` استفاده می‌کردند به importهای package-owned `answer_quality` اصلاح شدند.
- extra تست در `pyproject.toml` اضافه شد و workflow standalone قبلی از Windows-only به Linux و Windows ارتقا یافت.
- تست‌های اختصاصی Quality: Linux **۶۷ passed** و Windows **۶۷ passed**.
- core clean-install زیر `python -I -S` در هر دو سیستم‌عامل موفق شد؛ بارگذاری benchmark و persistence دیتابیس خصوصی موقت بررسی شد و نبود Host/HTTP/test dependencies تأیید شد.
- workflow قدیمی `quality-windows.yml` نیز در PR اجرا و موفق شد؛ این workflow با workflow جدید هم‌پوشانی دارد و حذف/ادغام آن باید جداگانه بررسی شود تا تست تکراری باقی نماند.
- Independent Module Tests تمام ۱۷ ماژول و Host compositionهای مرتبط موفق شدند.
- Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E و تست‌های هدفمند repository موفق شدند.
- CI selector مقدار `full=false` و `windows=false` را انتخاب کرد؛ Windows Storage Regressions و Full Test Suite اجرا نشدند.
- هیچ دیتابیس تولیدی یا داده کاربری تغییر نکرد؛ تست‌های persistence از دیتابیس‌های موقت استفاده کردند.
- `standalone = false` حفظ شد؛ پذیرش clean-install معادل استقلال عملیاتی کامل نیست.

### وضعیت پذیرش clean-install ماژول‌ها

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| دارای پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering، chat، programming، research، quality | ۱۴ ماژول؛ استقلال عملیاتی کامل هنوز صرفاً با این تست‌ها اثبات نشده است |
| نیازمند تکمیل/بازبینی پذیرش اختصاصی | llm_runtime، platform_adapters، self_improvement | ۳ ماژول |

### کارهای بعدی

1. **Self Improvement:** افزودن پذیرش clean-install Linux در کنار workflow فعلی Windows، اجرای تست‌های package-owned و core smoke با Git/HTTP/Docker boundaryهای mock شده و تأیید قرارداد Host.
2. **LLM Runtime:** اجرای workflow Linux/Windows موجود روی main جاری، ثبت exact-head acceptance و بازبینی dependency/optional API boundaries و persistence.
3. **Platform Adapters:** اجرای workflow Linux/Windows موجود روی main جاری و ثبت پذیرش exact-head، CLI، hardware detection و نبود Host imports.
4. حذف یا ادغام workflow تکراری `.github/workflows/quality-windows.yml` پس از تأیید اینکه هیچ آزمون مستقل دیگری نسبت به workflow جدید Quality ندارد؛ سپس اصلاح ownership manifest.
5. اصلاح metadata ماژول Research: README هسته را standard-library-only معرفی می‌کند، اما `pyproject.toml` هنوز FastAPI، Pydantic و OpenTelemetry را در dependencies اجباری دارد؛ اصلاح در PR مستقل با تفکیک extraهای HTTP و قرارداد `module.toml` انجام شود.
6. پس از clean-install هر ۱۷ ماژول، ارزیابی استقلال عملیاتی: lifecycle، configuration، shutdown، cancellation، telemetry، persistence، recovery، امنیت، versioned APIs و Host cutover.
7. ادامه کارهای امنیتی Issue #52، پذیرش محصول Issue #290، انتقال گزینشی موارد مفید Issue #769 و تکمیل schema/migration contracts.

### سیاست تست بدون تغییر

Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی همه ۱۷ ماژول و ادغام تغییرات نهایی آن‌ها در `main` اجرا نمی‌شوند. تست‌های هدفمند هر ماژول و وابستگی‌های مستقیم، قراردادهای مشترک، migration، امنیت و سیستم‌عامل متناسب با تغییر همچنان الزامی هستند.


---

## الحاقیه ۱۸ — وضعیت پس از ادغام PR #1014، 2026-12-19

### پذیرش Self Improvement تکمیل شد

- PR #1014 با عنوان `ci(self-improvement): add Linux and Windows clean-install acceptance` در `main` ادغام شد.
- Branch: `module/self-improvement-linux-windows-acceptance`.
- SHA دقیق بررسی‌شده: `35a3542fb74fa248f59e28b7803f49b56e58fcc9`.
- Merge commit: `92db90c789ad7525737119345170e87a947b8356`.
- workflow قبلی Windows-only به پذیرش clean-install در Linux و Windows ارتقا یافت.
- test extra در `pyproject.toml` اضافه شد تا pytest و FastAPI route dependency صریح باشند.
- تست‌های اختصاصی Self Improvement: Linux **۲۲ passed** و Windows **۲۲ passed**.
- core clean-install زیر `python -I -S` در هر دو سیستم‌عامل موفق شد؛ migration دیتابیس خصوصی، اعتبارسنجی patch و نبود Host/HTTP/test dependencies بررسی شدند.
- Self Improvement در Independent Module Tests و Host composition مربوط به GitHub PR integration موفق شد.
- Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E و تست‌های هدفمند repository موفق شدند.
- CI selector مقدار `full=false` و `windows=false` را انتخاب کرد؛ Windows Storage Regressions و Full Test Suite اجرا نشدند.
- دیتابیس smoke در مسیر موقت runner بود؛ Docker اجرا نشد و تست‌ها fail-closed بودن مرز Sandbox را با mock بررسی کردند.
- `standalone = false` حفظ شد؛ استقلال عملیاتی کامل هنوز اثبات نشده است.

### وضعیت پذیرش clean-install ماژول‌ها

| گروه | ماژول‌ها | وضعیت |
|---|---|---|
| دارای پذیرش clean-install اختصاصی ثبت‌شده | sandbox، storage، knowledge، learning، ai_learning، task_runtime، cloud_quota، experience، cloud_resources، autonomous_engineering، chat، programming، research، quality، self_improvement | ۱۵ ماژول؛ استقلال عملیاتی کامل هنوز صرفاً با این تست‌ها اثبات نشده است |
| نیازمند تکمیل/بازبینی پذیرش اختصاصی | llm_runtime، platform_adapters | ۲ ماژول |

### کارهای بعدی

1. **LLM Runtime:** workflow Linux/Windows موجود را روی main جاری بازبینی و اجرا کن؛ clean-copy install، optional HTTP/Test dependencies، Ollama API contract، runtime state و Host composition را exact-head تأیید و مستند کن.
2. **Platform Adapters:** workflow Linux/Windows موجود را روی main جاری بازبینی و اجرا کن؛ import boundaries، adapter discovery، CLI/hardware contracts، optional dependencies و Host composition را exact-head تأیید و مستند کن.
3. حذف یا ادغام workflow تکراری `.github/workflows/quality-windows.yml` پس از تأیید نبود آزمون مستقل؛ سپس اصلاح ownership manifest.
4. اصلاح metadata ماژول Research: README هسته را standard-library-only معرفی می‌کند، اما `pyproject.toml` هنوز FastAPI، Pydantic و OpenTelemetry را در dependencies اجباری دارد؛ اصلاح در PR مستقل با تفکیک extraهای HTTP و قرارداد `module.toml` انجام شود.
5. پس از clean-install هر ۱۷ ماژول، ارزیابی استقلال عملیاتی: lifecycle، configuration، shutdown، cancellation، telemetry، persistence، recovery، امنیت، versioned APIs و Host cutover.
6. ادامه کارهای امنیتی Issue #52، پذیرش محصول Issue #290، انتقال گزینشی موارد مفید Issue #769 و تکمیل schema/migration contracts.

### سیاست تست بدون تغییر

تا اثبات استقلال عملیاتی تمام ۱۷ ماژول و ادغام تغییرات نهایی آن‌ها در `main`، Full Test Suite و Full Project Acceptance اجرا نمی‌شوند. تست‌های هدفمند هر ماژول و وابستگی‌های مستقیم، قراردادهای مشترک، migration، امنیت و سیستم‌عامل متناسب با تغییر الزامی باقی می‌مانند.


---

## الحاقیه ۱۹ — وضعیت پس از ادغام PR #1016، 2026-12-19

### پذیرش clean-install هر ۱۷ ماژول ثبت شد

- PR #1016 با عنوان `ci: run LLM Runtime and Platform Adapters acceptance on main` در `main` ادغام شد.
- Branch: `ci/enable-main-standalone-workflows`.
- SHA دقیق بررسی‌شده: `486871456aeab0bc5fd9ec2f5865421a7364f8df`.
- Merge commit: `2490618a5c29cc93fc2acdb3023566b49414abe1`.
- Push trigger دو workflow مستقل LLM Runtime و Platform Adapters علاوه بر integration branch به `main` نیز اضافه شد.
- LLM Runtime: Linux **۹۹ passed**، Windows **۹۹ passed**؛ core smoke بدون وابستگی‌های اختیاری و بدون Host imports در هر دو سیستم‌عامل موفق شد.
- Platform Adapters: Linux **۶۲ passed**، Windows **۶۲ passed**؛ core smoke و CLI entry point در هر دو سیستم‌عامل موفق شدند.
- CodeQL، Dependency Audit و تست‌های CI PR موفق شدند؛ Full Test Suite اجرا نشد.
- با این PR برای هر ۱۷ ماژول شواهد clean-install اختصاصی Linux/Windows یا پذیرش ثبت‌شده قبلی وجود دارد.

### تفکیک دو مفهوم مهم

**پذیرش clean-install برای ۱۷ ماژول تکمیل شده است؛ استقلال عملیاتی کامل هنوز تکمیل/اثبات نشده است.** مقدار `standalone = false` برای هر ۱۷ ماژول حفظ می‌شود. هیچ ماژولی صرفاً با داشتن تست نصب مستقل، مستقل عملیاتی اعلام نمی‌شود.

### وضعیت فعلی

| موضوع | وضعیت |
|---|---|
| clean-install acceptance اختصاصی | ۱۷ از ۱۷ ماژول دارای شواهد ثبت‌شده |
| استقلال عملیاتی کامل | در حال انجام؛ برای هیچ ماژولی صرفاً بر مبنای clean-install تأیید نشده |
| Full Test Suite / Full Project Acceptance | عمداً اجرا نشده؛ تا تکمیل استقلال عملیاتی همه ماژول‌ها به تعویق افتاده |
| CI مبتنی بر دامنه تغییر | PRهای ماژول‌محور تست ماژول و وابستگی‌های مستقیم را اجرا می‌کنند؛ تغییرات مشترک ماتریس قرارداد/ماژول‌ها را فعال می‌کنند |

### کارهای باقی‌مانده برای استقلال عملیاتی

1. تکمیل معیارهای lifecycle مستقل برای هر ماژول: initialize/start/stop/shutdown، cancellation، timeout و recovery.
2. تثبیت قراردادهای API نسخه‌دار و compatibility policy بین ماژول‌ها و Host.
3. اثبات configuration و secrets isolation، logging/telemetry و health/readiness بدون وابستگی به Host.
4. اثبات persistence ownership، migration، schema compatibility، backup/restore، rollback و recovery برای تمام دیتابیس‌های ماژولی.
5. تکمیل تست‌های امنیتی و مرزبندی مجوزها؛ Issue #52 همچنان نیازمند بازبینی مستقل امنیتی است و CodeQL جایگزین آن نیست.
6. تکمیل Host cutover و حذف وابستگی‌های legacy فقط پس از اثبات parity و قابلیت بازگشت.
7. رفع شکاف metadata Research: README هسته را standard-library-only معرفی می‌کند، اما `pyproject.toml` هنوز FastAPI، Pydantic و OpenTelemetry را در dependencies اجباری دارد؛ اصلاح در PR مستقل لازم است.
8. حذف یا ادغام workflow تکراری `.github/workflows/quality-windows.yml` پس از اثبات اینکه آزمون مستقلی نسبت به Quality Standalone ندارد.
9. تکمیل پذیرش محصول/UI/UX، resilience و ارزیابی کیفیت در Issue #290.
10. انتقال گزینشی و بازآزمایی قابلیت‌های مفید PRهای قدیمی ذیل Issue #769؛ PRهای قدیمی بسته‌شده به‌عنوان تغییر ادغام‌شده محسوب نمی‌شوند.
11. بررسی workflow رویداد push در `.github/workflows/autonomous-codex-engineering.yml` که قبلاً در برخی اجراها بدون job پایان یافته است.
12. تکمیل مستندات schema version برای ماژول‌هایی که در manifest نسخه صریح ندارند و بازبینی سازگاری migrationها.

### دروازه تست نهایی

تا زمانی که معیارهای استقلال عملیاتی تمام ۱۷ ماژول تکمیل و تغییرات مربوطه در `main` ادغام نشده‌اند، Full Test Suite و Full Project Acceptance اجرا نمی‌شوند. پس از آن، پیش از انتشار نهایی، Full Test Suite باید یک بار به‌عنوان دروازه release اجرا شود. تا آن زمان فقط Change-Based Testing اجرا می‌شود و این سیاست پوشش تست را کاهش نمی‌دهد.


---

## الحاقیه ۲۰ — وضعیت پس از PRهای #1018 تا #1020، 2026-12-19

### تغییرات ادغام‌شده

- **PR #1018** — [schema versions صریح برای manifestها](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1018)؛ merge commit: `38defe7266b5ed560c1992be768abb1ccca44723`.
  - برای هر ۱۷ ماژول `schema_version` صریح در بخش database ثبت شد.
  - Autonomous Engineering و Storage نسخه ۰ دارند؛ Task Runtime نسخه ۱ مطابق migration ثبت‌شده است.
  - تست‌های fresh-empty schema برای Autonomous Engineering و Storage اضافه شدند؛ Task Runtime migration tests موجود حفظ شدند.
  - Module Isolation Audit، Dependency Audit، CodeQL، Browser E2E، Independent Module Tests، تست‌های Storage/Task Runtime/Autonomous Engineering و Windows Storage/Runtime regressions موفق شدند.
  - Windows Storage/Runtime regressions به‌طور کامل موفق شد؛ Full Test Suite عمداً skipped ماند.
- **PR #1019** — [اختیاری‌کردن وابستگی‌های HTTP در Research](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1019)؛ merge commit: `d67b876c6d181f7a1c38e3bd4c385972e3bc4dc1`.
  - وابستگی‌های اجباری FastAPI/Pydantic/OpenTelemetry از core حذف شدند؛ FastAPI/Pydantic در extra اختیاری `http` و pytest/FastAPI/Pydantic/httpx2 در extra تست قرار گرفتند.
  - `module.toml` با core بدون external runtime dependency هم‌راستا شد؛ OpenTelemetry استفاده‌نشده از requirements حذف شد.
  - تست Research: Linux **۱۰۶ passed** و Windows **۱۰۶ passed**؛ core clean-install بدون optional dependencies و Host import در هر دو سیستم‌عامل موفق شد.
- **PR #1020** — [حذف workflow تکراری Quality Windows](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/1020)؛ merge commit: `1cac7255a5dec20044b24a5ff9754fb989bcc257`.
  - workflow تکراری `quality-windows.yml` حذف شد؛ path triggerهای دو compatibility script به Quality Standalone Linux/Windows منتقل شدند.
  - ownership entry فایل حذف‌شده از manifest برداشته شد.
  - Quality: Linux **۶۷ passed** و Windows **۶۷ passed**؛ core smoke در هر دو موفق شد.
  - تمام ۱۷ ماژول و Host compositionهای مرتبط در Independent Module Tests موفق شدند؛ Module Isolation Audit، Dependency Audit، CodeQL و Windows Storage/Runtime regressions موفق شدند.

### اصلاح وضعیت legacy schema registry

در snapshotهای قدیمی، blocker با عنوان «۴۰ fingerprint مشاهده‌شده در برابر ۳۸ مورد موردانتظار» ثبت شده بود. این مورد دیگر نباید به‌عنوان شکست CI جاری گزارش شود: در PR #1020، job مستقل **Legacy schema registry Host orchestration** موفق شد و `tests/test_schema_registry.py` را با **۳۰ تست موفق** اجرا کرد. تست‌ها fingerprint fixture، migration، backup، row preservation و schema integrity را پوشش می‌دهند.

این نتیجه، پذیرش خودکار repository-level را ثابت می‌کند؛ جایگزین اجرای migration روی نسخه کپی‌شده از دیتابیس واقعی یا بازبینی مستقل داده‌های عملیاتی نیست. هیچ دیتابیس عملیاتی در این PRها تغییر نکرد.

### وضعیت پذیرش ماژول‌ها

- هر ۱۷ ماژول شواهد clean-install اختصاصی Linux و Windows دارند.
- مقدار `standalone = false` برای هر ۱۷ ماژول حفظ شده است؛ clean-install با استقلال عملیاتی کامل یکسان نیست.
- schema_version اکنون برای هر ۱۷ manifest صریح است: ai_learning=7، autonomous_engineering=0، chat=2، cloud_quota=2، cloud_resources=10، experience=7، knowledge=3، learning=6، llm_runtime=1، platform_adapters=0، programming=1، quality=1، research=1، sandbox=1، self_improvement=1، storage=0، task_runtime=1.
- هیچ migration یا داده عملیاتی در PR #1018 تغییر نکرد؛ تست‌های schema از دیتابیس موقت استفاده کردند.

### موانع استقلال عملیاتی باقی‌مانده

| ماژول | وضعیت/مانع بعدی که باید با شواهد عملیاتی بسته شود |
|---|---|
| ai_learning | انتقال کامل legacy schema registry، Host route composition، Ollama/DNS-pinned contracts و browser worker lifecycle/recovery |
| autonomous_engineering | انتقال orchestration و state/checkpoint ownership از Host به ports و تأیید lifecycle واقعی GitHub/Codex/Ollama |
| chat | تکمیل انتقال legacy conversation schema و audit data به migration مالک ماژول و پذیرش Host composition |
| cloud_quota | رفتار واقعی CLI در حالت active/unavailable/timeout، Host consumers، rollback و loopback API security |
| cloud_resources | قراردادهای عملیاتی Task Runtime/Research/Cloud Quota، Host consumers و migration compatibility |
| experience | peer HTTP contracts، Sandbox consent/Docker integration، Host route registration و migration/rollback |
| knowledge | Host task ownership، انتقال/rollback داده factual قدیمی و DNS-pinned HTTPS/freshness integration |
| learning | Host legacy data/schema cutover، task ownership، Sandbox/Task Runtime injected ports و Learning reviewer HTTP contract |
| llm_runtime | بازبینی Host consumers مانند app.ollama/app.usage_metrics، legacy migration surface و provider security/integration واقعی |
| platform_adapters | بازبینی consumerهای app.hardware و اجرای واقعی PowerShell روی Windows، فراتر از mockها |
| programming | پذیرش Host consumer، LLM Runtime و Task Runtime contractها و تضمین مرز عدم اجرای کد تولیدشده |
| quality | پذیرش Host consumers و compatibility CLI wrappers/evaluation integration |
| research | Host composition و peer contracts، SSRF/DNS-pinning/redirect/TLS security review و failure handling واقعی |
| sandbox | Task Runtime lease/checkpoint contract، Host consent migration و consumer integration |
| self_improvement | Host UI composition، Sandbox consent و Docker subprocess operational acceptance |
| storage | backup/restore و migration integration روی دیتابیس‌های مصرف‌کننده، Host scheduler/consumer compatibility |
| task_runtime | process supervisor، multi-worker crash/restart، lease recovery و Host task-handler cutover |

### کارهای مشترک و release gates

1. تکمیل lifecycle مستقل initialize/start/stop/shutdown، cancellation، timeout و recovery برای هر ماژول.
2. تثبیت APIهای نسخه‌دار، compatibility policy، error mapping و authentication بین ماژول‌ها و Host.
3. اثبات configuration/secrets isolation، health/readiness، telemetry و logging بدون state خصوصی Host.
4. اثبات مالکیت داده، migration upgrade، integrity، backup/restore و rollback برای تمام DBهای ماژولی.
5. بازبینی مستقل امنیتی Issue #52؛ CodeQL به‌تنهایی جایگزین این بازبینی نیست.
6. تکمیل UI/UX، accessibility، resilience و benchmark انسانی ذیل Issue #290.
7. انتقال گزینشی تغییرات مفید Issue #769؛ PRهای قدیمی بسته‌شده به‌عنوان merge شده تلقی نمی‌شوند.
8. حذف dependency/importهای legacy و تکمیل Host cutover فقط با contract tests و rollback plan.

### سیاست تست

در PR #1020 به‌علت تغییر workflow و ownership manifest، ماتریس ۱۷ ماژول و Host composition اجرا شد؛ این اجرای محافظه‌کارانه Change-Based Testing بود و Full Test Suite نبود. Full Test Suite و Full Project Acceptance تا اثبات استقلال عملیاتی تمام ۱۷ ماژول و ادغام تغییرات مربوطه در `main` اجرا نمی‌شوند.

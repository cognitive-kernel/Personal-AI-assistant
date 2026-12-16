# الحاقیه وضعیت پروژه Personal AI Assistant — به‌روزرسانی پس از PR #971

تاریخ: 2026-12-16  
شاخه مبنا: `main`  
آخرین commit مبنا: `bfc32cacadafb50cc3c2832bfc260b77864031ce`

این سند مکمل `PROJECT_COMPLETION_STATUS_2026-12-16.fa.md` است و وضعیت جدیدتر را ثبت می‌کند؛ اطلاعات قبلی حذف یا بازنویسی نشده‌اند.

## تغییرات تکمیل‌شده در این نوبت

### PR #964 — اصلاح gate نهایی CI
- ادغام‌شده در `main` با commit `414d2463a58b13790ad0faee67cffd838d01a102`.
- Full project acceptance فقط پس از آماده‌شدن استقلال تمام ماژول‌ها و روی `main` قابل اجراست.
- تست‌های مستقل ماژول‌ها و کنترل‌های Host/schema اجرا می‌شوند؛ Full Suite در PRهای میانی اجرا نمی‌شود.
- اجرای دستی workflow پذیرش نیز به شاخه `main` و شرط آمادگی استقلال محدود شد.

### PR #965 — جداسازی وابستگی‌های اختیاری Experience
- [PR #965](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/965) با روش squash در `main` ادغام شد.
- commit ادغام: `e2961618d16ef9b680fa4dcd757755b3caf4c074`.
- FastAPI، Pydantic، Uvicorn و httpx2 از وابستگی‌های اجباری هسته Experience خارج شدند.
- قابلیت‌های HTTP/server/test به extras اختیاری منتقل شدند.
- package mapping برای نصب namespaceهای Experience خارج از Host اصلاح شد.
- تست بسته‌بندی core بدون وابستگی‌های HTTP و تست API با HTTP extra افزوده شد.
- `standalone=false` عمداً حفظ شد؛ این تغییر فقط یک مانع بسته‌بندی را برطرف می‌کند و پذیرش کامل استقلال را اثبات نمی‌کند.

### شواهد تست exact-head مربوط به PR #965
تمام کنترل‌های لازم برای این تغییر موفق شدند:
- Experience isolated: success
- Legacy schema registry / Host orchestration: success
- Tests workflow: success
- Module Isolation Audit: success
- CodeQL: success
- Dependency Audit و pip-audit: success
- Browser E2E dashboard smoke: success
- Full project acceptance suite: skipped
- Full Windows test suite: skipped

هیچ Full Test Suite پروژه اجرا نشده است.

### PR #967 — پذیرش مستقل Windows برای Quality
- [PR #967](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/967) با روش squash در `main` ادغام شد.
- commit ادغام: `2af6c9ad44449ba700dd4fc0ce76cc1d5f2fbf9d`.
- workflow جدید فقط بسته Quality را خارج از checkout کپی و نصب می‌کند؛ Host و sibling modules وارد محیط تست نمی‌شوند.
- تست‌های مستقل Quality در Windows: **۶۲ passed**؛ [run #49752596366](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49752596366).
- تناقض مستندات برطرف شد: شواهد قبلی Linux فقط ۵۲ تست را اثبات می‌کرد؛ Windows تا اجرای PR #967 تأییدشده نبود.
- Full Test Suite پروژه و Full Windows test suite در این PR اجرا نشدند.
- `standalone=false` حفظ شد؛ تست نصب مستقل به‌تنهایی پذیرش Host consumers و integration را ثابت نمی‌کند.

### PR #969 — انتقال Human Adjudication به بسته مستقل Quality
- [PR #969](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/969) با squash در main ادغام شد.
- commit ادغام: bfc32cacadafb50cc3c2832bfc260b77864031ce.
- ساخت worksheet و اعتبارسنجی report/dataset از اسکریپت Host به app/modules/quality/application/human_adjudication.py منتقل شد.
- CLI قابل‌نصب quality-adjudicate اضافه شد؛ scripts/create_human_adjudication.py فقط compatibility wrapper باقی ماند.
- کنترل‌های ورودی malformed، hash منبع و generation status تقویت شدند. CLI فقط summary چاپ می‌کند و prompt/answer یا متن exception را log نمی‌کند.
- Quality isolated: Linux **۶۷ passed**؛ Windows clean-install خارج از checkout **۶۷ passed**.
- ماتریس تست مستقل ۱۷ ماژول **۱۷/۱۷ موفق**؛ Host/schema checks، Module Isolation Audit، CodeQL، Dependency Audit و Browser smoke نیز موفق.
- Full project acceptance suite و Full Windows test suite هر دو skipped ماندند.
- standalone=false حفظ شد؛ استقلال عملیاتی و Host consumer acceptance هنوز تمام نشده است.

## وضعیت ۱۷ ماژول پس از ادغام

| ماژول | تغییر/قابلیت تثبیت‌شده در main | وضعیت باقی‌مانده |
|---|---|---|
| ai_learning | بسته و manifest و تست مستقل موجود | استقلال نصب/اجرا، داده، مرورگر و Host acceptance |
| autonomous_engineering | durable cleanup و قرارداد Task Runtime | پذیرش crash/restart و چند worker؛ تشخیص workflow failure بدون jobs |
| chat | API، تاریخچه، feedback و DB خصوصی | قرارداد مصرف‌کنندگان و پذیرش end-to-end |
| cloud_quota | جداسازی dependencyهای runtime/test | provider failure modes، consent و پذیرش عملیاتی |
| cloud_resources | اصلاح package mapping و clean-install | providerها، قراردادها و پذیرش عملیاتی |
| experience | core بدون وابستگی اجباری HTTP و extras اختیاری | integration، consent، lifecycle و پذیرش عملیاتی |
| knowledge | منابع، قطعات، FTS5 و ارزیابی شواهد | migration/ownership و انتقال گزینشی PR قدیمی |
| learning | curriculum، lesson و ارزیابی | migration/ownership و انتقال گزینشی PR قدیمی |
| llm_runtime | provider adapters و resource/context guards | آزمون provider واقعی و قرارداد/Host acceptance |
| platform_adapters | capability discovery و diagnostics | اعتبارسنجی روی میزبان‌های واقعی |
| programming | task contract و اتصال‌های نسخه‌دار | پذیرش end-to-end با runtime واقعی |
| quality | بسته مستقل، دو CLI، benchmark و DB خصوصی؛ Linux و Windows هرکدام ۶۷ تست موفق؛ worksheet داوری انسانی داخل package | Host consumer contract و پذیرش عملیاتی؛ manifest هنوز standalone=false |
| research | HTTPS discovery، SSRF/DNS checks و task APIs | آزمون امنیت شبکه و پذیرش عملیاتی |
| sandbox | runner محدود، consent و HTTP API اختیاری | clean-install و اجرای مستقل Linux/Windows و operational acceptance |
| self_improvement | proposal ledger و lifecycle کنترل تغییرات؛ اجرای Docker با سقف ترکیبی واقعی stdout/stderr، توقف process در overflow/timeout/revocation و clean-install مستقل Windows | پذیرش کامل قرارداد Sandbox فعال/غیرفعال، Host consumer، lifecycle/process isolation و اجرای عملیاتی |
| storage | migration، backup/restore و integrity | restore واقعی و پوشش کامل مالکیت storeها |
| task_runtime | queue پایدار، worker، lease، checkpoint و fencing؛ entrypoint مستقل worker با پیکربندی JSON و تست clean-install Linux/Windows | supervisor و restart policy، lifecycle نگهداری، crash/recovery چندپردازه و پذیرش عملیاتی |

**نتیجه معماری:** هیچ‌یک از ۱۷ ماژول صرفاً به‌دلیل وجود package یا تست مستقل، مستقلِ پذیرفته‌شده محسوب نمی‌شود. مقدار `standalone=false` باید تا عبور از تمام معیارهای پذیرش حفظ شود.

## وضعیت کلان انجام‌شده / در حال انجام / باقی‌مانده

### انجام‌شده و ادغام‌شده
- Change-Based Testing و اجرای موازی تست‌های مستقل.
- جلوگیری از Full Suite در چرخه توسعه میانی و gate کردن پذیرش نهایی.
- اصلاحات بسته‌بندی Sandbox، Cloud Resources، Cloud Quota، Storage، Experience؛ گیت clean-install ویندوز و انتقال human-adjudication به Quality.
- durable cleanup مبتنی بر Task Runtime در Autonomous Engineering.
- PR #973: launcher اجرای worker خارجی Task Runtime از Host جدا شد؛ entrypoint `task-runtime-worker`، پیکربندی صریح JSON، کنترل loopback و shutdown امن اضافه شد؛ clean-install/test در Linux و Windows موفق.
- تست‌های مستقل و کنترل‌های امنیتی/کیفی مرتبط با تغییرات فوق.

### در حال انجام
- تفکیک واقعی ۱۷ ماژول از Host و وابستگی مستقیم به siblingها.
- انتقال گزینشی تغییرات مفید PRهای قدیمی #914، #918–#923 و #925؛ ادغام مستقیم شاخه‌های واگرا ممنوع است.
- تکمیل مالکیت DB، migration، backup/restore و recovery هر ماژول.
- تکمیل قراردادهای HTTP نسخه‌دار، authentication، timeout، retry و error mapping.
- تکمیل supervisor و deployment مستقل Task Runtime؛ حالت embedded فعلی عمداً حفظ شده و external worker هنوز به پیکربندی صریح endpointها نیاز دارد.
- انتقال ownership مربوط به maintenance فعال Learning و Sandbox از Host lifespan loop (اجرای دوره‌ای هر ۶۰ ثانیه) به lifecycle متعلق به ماژول‌های مالک؛ Host فقط composition root باقی بماند.
- تکمیل تست‌های crash/restart، چند worker، lease expiry، cancellation و shutdown.
- بررسی workflow Autonomous Engineering که در بعضی اجراها failure بدون job گزارش کرده است.

### باقی‌مانده
- پذیرش مستقل clean-install و اجرای هر ماژول خارج از checkout و بدون Host.
- پذیرش عملیاتی Linux/Windows و بررسی providerهای واقعی.
- بازبینی امنیتی issue #52 و رفع یافته‌ها.
- تکمیل UI فارسی/RTL، accessibility، responsive و پذیرش انسانی issue #290.
- طراحی و پیاده‌سازی ماژول‌های مستقل Math، Language/NLP، Vision و Audio؛ این دامنه‌ها در فهرست فعلی ۱۷ ماژول نیستند.
- پذیرش نهایی و release readiness.

## سیاست تست لازم‌الاجرا
1. تغییر تک‌ماژولی: تست همان ماژول و وابستگی‌های مستقیم.
2. تغییر مشترک: تست تمام مصرف‌کنندگان و قراردادهای متأثر.
3. تغییر دیتابیس: migration، schema compatibility، integrity، upgrade و rollback روی دیتابیس موقت.
4. تغییر امنیتی: تست امنیتی مرتبط، CodeQL و dependency audit.
5. Full Test Suite فقط پس از تفکیک کامل و ادغام همه ماژول‌ها در `main` و در نقطه پذیرش نهایی اجرا شود.

تا قبل از تحقق شرط بند ۵، اجرای Full Test Suite ممنوع است. تست‌های هدفمند، قراردادها، امنیت و تست‌های مستقل همچنان باید اجرا شوند و پوشش کیفیت کاهش پیدا نکند.

## معیار پذیرش مستقل هر ماژول
- نصب clean در محیط جداگانه خارج از checkout.
- import و اجرای entrypoint بدون Host و sibling imports.
- مالکیت مستقل تنظیمات، دیتابیس، migration و lifecycle.
- ارتباط بین‌ماژولی فقط از قرارداد نسخه‌دار با timeout/auth/error semantics مشخص.
- unit، integration، contract، packaging، failure/restart و recovery tests.
- مستندات نصب، اجرا، ارتقا، backup و restore.
- پذیرش Linux و Windows در دامنه پشتیبانی اعلام‌شده.



## آخرین وضعیت main — ۲۰۲۶-۱۲-۱۶

- مبنای این الحاقیه پس از ادغام PR #969 به commit `bfc32cacadafb50cc3c2832bfc260b77864031ce` به‌روزرسانی شد.
- Quality از نظر بسته‌بندی و تست مستقل Linux/Windows تأیید شده است، اما هنوز standalone نیست.
- در زمان این ثبت، هر ۱۷ ماژول همچنان باید از نظر process isolation، lifecycle، قراردادهای فعال/غیرفعال، مالکیت داده و recovery پذیرش شوند؛ Full Test Suite اجرا نشده است.


## آخرین به‌روزرسانی پس از ادغام PR #971 — ۲۰۲۶-۱۲-۱۶

- [PR #971](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/971) با روش squash در `main` ادغام شد.
- commit ادغام: `636886b59f2578dbeb838b3ba8574616e0e7fea3`؛ head دقیق بررسی‌شده: `f78825b2c8ae5539ec90e33662228c2d6b29614a`.
- در `self_improvement.infrastructure.sandbox_client` خروجی stdout و stderr هم‌زمان drain می‌شود و هر دو از یک سقف byte مشترک استفاده می‌کنند؛ overflow باعث kill شدن process می‌شود و خروجی نگهداری‌شده از سقف عبور نمی‌کند.
- timeout و لغو/نامعتبرشدن consent حین اجرا نیز process را متوقف می‌کنند. در صورت خطای خواندن stream یا ناتمام‌ماندن reader، نتیجه به‌صورت fail-closed گزارش می‌شود.
- fixtureهای بسته‌بندی برای newline واقعی و قابل‌حمل اصلاح شدند.
- workflow ویندوز، فقط package مربوط به Self Improvement را خارج از checkout نصب می‌کند و تست‌های ماژول را اجرا می‌کند؛ job مربوطه موفق شد.
- در check-runs مربوط به head دقیق PR، ۳۳ check موفق و ۴ check به‌صورت skipped ثبت شدند؛ هیچ failure یا check ناتمام وجود نداشت. تست مستقل هر ۱۷ ماژول و Host compositionهای مرتبط موفق بودند.
- Full project acceptance suite و Full Windows test suite عمداً skipped ماندند؛ هیچ Full Test Suite اجرا نشد.
- این PR schema یا migration دیتابیس را تغییر نداد؛ مالکیت دیتابیس خصوصی Self Improvement بدون تغییر باقی ماند.
- `standalone=false` حفظ شد. نصب و تست package در Windows و موفقیت ماتریس CI به‌تنهایی پذیرش process/lifecycle، Host consumers و قرارداد عملیاتی فعال/غیرفعال را اثبات نمی‌کند.

### وضعیت جاری Self Improvement

**انجام‌شده:** بسته‌بندی مستقل، ledger و lifecycle proposal، client نسخه‌دار HTTP برای consent، اجرای Docker با محدودیت‌های امنیتی، سقف خروجی ترکیبی، توقف process در overflow/timeout/revocation، تست‌های هدفمند و clean-install/test در Windows.

**در حال انجام:** اثبات end-to-end ارتباط با Sandbox واقعی در حالت فعال و غیرفعال، پذیرش Host adapter و جداسازی کامل lifecycle اجرایی از Host.

**باقی‌مانده:** تست عملیاتی Docker و Sandbox در محیط پشتیبانی‌شده، سناریوهای crash/restart و shutdown، بررسی recovery و پذیرش نهایی تمام قراردادها. تا بسته‌شدن این موارد، `standalone=false` باقی می‌ماند.


## آخرین به‌روزرسانی پس از ادغام PR #973 — ۲۰۲۶-۱۲-۱۶

- [PR #973](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/973) با روش squash در `main` ادغام شد.
- commit ادغام: `6e1baebab5d02bd41334df894da5a13377d8454b`؛ head دقیق بررسی‌شده: `91fee47639e8cb2a4a31b034fad96f487c9b5803`.
- launcher قدیمی `scripts/run_external_workers.py` اکنون فقط compatibility wrapper است و هیچ import از `app.host` یا `app.modules.*` ندارد.
- entrypoint مستقل `task-runtime-worker` داخل package Task Runtime اضافه شد. پیکربندی worker فقط از `TASK_RUNTIME_TASK_LANES_JSON` یا `TASK_RUNTIME_TASK_HANDLERS_JSON` دریافت می‌شود؛ process خارجی دیگر registry ماژول‌های Host را import یا جست‌وجو نمی‌کند.
- bind فقط روی loopback مجاز است؛ port اعتبارسنجی می‌شود؛ workerها در پایان یا شکست server با timeout مشخص متوقف می‌شوند. حالت embedded و default فعلی Host تغییر نکرد.
- تست‌های AST boundary، loopback، port و چرخه start/serve/stop و توقف worker هنگام خطای server اضافه شدند.
- CI روی head دقیق: تست مستقل ۱۷ ماژول **۱۷/۱۷ موفق**؛ Host compositionهای مرتبط موفق؛ Task Runtime clean-install/test در Linux و Windows موفق؛ Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق.
- Full Test Suite ویندوز و Full Project Acceptance Suite عمداً skipped ماندند. هیچ Full Test Suite اجرا نشد.
- هیچ schema یا migration دیتابیسی در PR #973 تغییر نکرد.
- `standalone=false` برای Task Runtime و همه ۱۷ ماژول حفظ شد؛ این PR فقط مرز process خارجی را بهبود می‌دهد و supervisor/deployment/restart acceptance را کامل نمی‌کند.

## وضعیت PRهای باز و انتقال گزینشی

| PR | وضعیت در زمان بازبینی | اقدام لازم |
|---|---|---|
| #914 Storage | draft؛ شاخه بر مبنای `refactor/independent-module-layout` | فقط تغییرات مفید پس از مقایسه با main به PR تازه منتقل شود |
| #918 Sandbox | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #919 Cloud Resources | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #920 Cloud Quota | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #921 Knowledge | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #922 Learning | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #923 AI Learning | draft؛ شاخه واگرا | انتقال گزینشی؛ ادغام مستقیم ممنوع |
| #925 Integration routing | باز و غیر draft؛ base آن `refactor/independent-module-layout` است و mergeable نبود | بازبینی diff و انتقال تغییرات مفید به PR تازه روی main |

## گیت‌های باز سراسری

- Issue [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52): review مستقل امنیتی هنوز لازم است؛ دامنه شامل loopback/DNS/redirect/proxy در Ollama، SSRF و DNS pinning در Research، Docker Sandbox و consent، bypassهای task registry، secret/diagnostic redaction و security headers است. پیاده‌سازی و تست‌های موجود جایگزین ارزیابی مستقل نیستند.
- Issue [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290): برنامه پذیرش نهایی هنوز باز است؛ شامل dashboard فارسی/RTL و accessible، parity عملکردی و browser tests، API/architecture contracts، کیفیت و provenance یادگیری، اثبات persistent learning، crash/restart و backup/restore، review امنیتی #52، ارزیابی انسانی/مدلی و مستندات release.
- Workflow مربوط به Autonomous Engineering در pushهای شاخه feature همچنان یک run با نتیجه failure و بدون job ثبت‌شده نشان داده است؛ نمونه ثبت‌شده [run #49766256712](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49766256712). این run جزو checkهای لازم PR #973 نبود و نیازمند بررسی مستقل trigger/job admission است.
- چرخه عمر Task Runtime هنوز supervisor عملیاتی، health-based restart، Windows service registration، crash/restart چندپردازه، lease expiry، cancellation و shutdown acceptance کامل ندارد.
- maintenance مربوط به Sandbox با PR #975 به lifecycle متعلق به خود Sandbox منتقل شد؛ maintenance مربوط به Learning هنوز در Host lifespan loop هر ۶۰ ثانیه اجرا می‌شود و انتقال ownership آن باقی است.


## آخرین به‌روزرسانی پس از ادغام PR #975 — ۲۰۲۶-۱۲-۱۶

- [PR #975](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/975) با روش squash در `main` ادغام شد.
- commit ادغام: `6de3cbf0e9b0fe7742a333bd6351e66d6825aeb8`؛ head دقیق بررسی‌شده: `27dfafbd8f67f5628cfe413e576a2efdee173a30`.
- زمان‌بندی cleanup کانتینرهای terminal از Host maintenance loop خارج و به `app/modules/sandbox/application/lifecycle.py` منتقل شد.
- lifecycle متعلق به Sandbox اجرای فوری در شروع، تکرار پیش‌فرض هر ۶۰ ثانیه، retry پس از خطا، اعتبارسنجی interval و shutdown محدودشده دارد.
- FastAPI standalone Sandbox lifecycle را در lifespan خود start/stop می‌کند. در Host، `SANDBOX_MAINTENANCE_MODE=embedded` (پیش‌فرض) lifecycle ماژول را start/stop می‌کند؛ مقدار `external` مالکیت را به process مستقل Sandbox می‌سپارد تا scheduler تکراری اجرا نشود.
- Host periodic maintenance دیگر `cleanup_terminal_containers` را فراخوانی نمی‌کند؛ Host هنوز فقط composition و start/stop lifecycle را انجام می‌دهد.
- CI مبتنی بر تغییرات، تست‌های Sandbox package و Host startup/lifecycle را اجرا کرد؛ ماتریس مستقل ۱۷ ماژول **۱۷/۱۷ موفق**، Sandbox real-Docker integration، Host startup tests، Windows regressions، Browser smoke، CodeQL، Module Isolation Audit و Dependency Audit موفق شدند.
- Full Test Suite و Full Project Acceptance Suite عمداً skipped ماندند. هیچ تست کامل پروژه اجرا نشد.
- هیچ دیتابیس، schema یا migration در PR #975 تغییر نکرد.
- `standalone=false` برای Sandbox و تمام ۱۷ ماژول حفظ شد؛ این تغییر فقط مالکیت cleanup scheduling را منتقل می‌کند و supervisor عملیاتی، process crash/restart و پذیرش کامل Sandbox را اثبات نمی‌کند.

### وضعیت جاری lifecycleها

- **انجام‌شده:** Sandbox مالک scheduler cleanup است؛ Host در حالت embedded فقط lifecycle عمومی ماژول را مدیریت می‌کند.
- **در حال انجام:** انتقال maintenance مربوط به Learning از Host؛ وظایف این چرخه باید بر اساس مالکیت واقعی بین Learning، Knowledge و AI Learning تفکیک شوند.
- **باقی‌مانده:** supervisor و health-based restart برای Task Runtime، deployment مستقل Linux/Windows، crash/recovery چندپردازه، lease expiry، cancellation، backup/restore عملیاتی و پذیرش end-to-end تمام task familyها.

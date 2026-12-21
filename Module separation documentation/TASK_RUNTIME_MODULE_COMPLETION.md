# گزارش تفکیک و استقلال ماژول Task Runtime

## وضعیت

- Module: `app/modules/task_runtime`
- Distribution: `portable-task-runtime-contracts`
- Python import: `task_runtime`
- CLI: `task-runtime`، `task-runtime-worker` و `python -m task_runtime`
- وضعیت پذیرش: `PACKAGE_BOUNDARY_PASS / OPERATIONAL_ACCEPTANCE_PENDING`
- `standalone = false` تا تکمیل پذیرش عملیاتی و بررسی نهایی چرخه عمر Host

## مرز معماری

- هسته Task Runtime فقط از Python standard library استفاده می‌کند.
- FastAPI، Pydantic و Uvicorn فقط برای HTTP API و در extra اختیاری `http` تعریف شده‌اند.
- Task Runtime هیچ import مستقیمی از Host یا ماژول‌های sibling ندارد؛ AST boundary test این مرز را کنترل می‌کند.
- پایگاه داده صف، رویدادها، leaseها، checkpointها و migration history متعلق به خود ماژول است و از `TASK_RUNTIME_DB_PATH` تنظیم می‌شود.
- Worker و scheduler مستقل هستند و worker factory/queue API را از طریق dependency injection دریافت می‌کنند.
- Worker service مستقل فقط endpointهای HTTP نسخه‌دار را می‌پذیرد و callable handlers را رد می‌کند. Entry point مستقل `task-runtime-worker` از config صریح JSON استفاده می‌کند و Host/module registry را import یا جست‌وجو نمی‌کند.
- بررسی manifestهای main نشان می‌دهد task familyهای فعال Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research از endpointهای HTTP نسخه‌دار استفاده می‌کنند؛ Host برای این task typeها callable handler به Task Runtime نمی‌دهد.
- API مستقل، queue manager، task policy، authentication و worker lifecycle خود ماژول را به کار می‌گیرد.
- Legacy importer فقط برای انتقال غیرمخرب داده‌های صف قدیمی از Learning است؛ در نصب تازه لازم نیست.

## تغییرات این PR

- PR #973: launcher خارجی از Host جدا شد؛ `task_runtime.scripts.external_worker:main` و console script `task-runtime-worker` اضافه شدند.
- `scripts/run_external_workers.py` فقط compatibility wrapper است و هیچ import از Host یا sibling ندارد.
- worker lanes از `TASK_RUNTIME_TASK_LANES_JSON` و `TASK_RUNTIME_TASK_HANDLERS_JSON` خوانده می‌شوند؛ loopback، port و shutdown timeout اعتبارسنجی می‌شوند.
- تست‌های AST boundary، loopback/port و start/serve/stop و shutdown هنگام خطای server اضافه شدند.
- حالت embedded پیش‌فرض در Host تغییر نکرد؛ external mode نیازمند endpoint config صریح است.

- افزودن console script `task-runtime` و همسان‌سازی metadata بسته.
- نگه‌داشتن FastAPI/Uvicorn در extras اختیاری و فقط test-client در `requirements.txt`.
- افزودن AST architecture-boundary test برای منع import از Host و ماژول‌های دیگر.
- تقویت clean-install test با `pip install --no-deps`، import خارج از checkout و بررسی نبود FastAPI/Pydantic/Uvicorn و `app`.
- افزودن clean-copy CI اختصاصی Linux و Windows.
- ثبت مرز واقعی integration در main: تمام task handlerهای فعال از HTTP نسخه‌دار استفاده می‌کنند و manifest جاری هیچ task family درون‌پردازه‌ای یا Host maintenance callback باقی‌مانده‌ای ثبت نمی‌کند؛ debt جاری در recovery چندپردازه، پذیرش عملیاتی و آزمون میزبان هدف است.

## شواهد تست

PR #973 در commit `6e1baebab5d02bd41334df894da5a13377d8454b` ادغام شد. روی head دقیق `91fee47639e8cb2a4a31b034fad96f487c9b5803` تست clean-install/test Task Runtime در Linux و Windows موفق شد؛ تست مستقل ۱۷ ماژول و Host compositionهای مرتبط نیز موفق بودند. Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق شدند. Full Test Suite و Full Project Acceptance Suite طبق سیاست پروژه skipped ماندند.

## موانع پذیرش کامل

در وضعیت فعلی main، task familyهای فعال در manifestهای Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research به endpointهای HTTP نسخه‌دار متصل‌اند. ممیزی app/main.py و app/host/module_registry.py نشان می‌دهد discover_task_handlers() فقط تنظیمات endpoint را از manifestها می‌خواند و start_worker_lanes() همان map را به Task Runtime می‌دهد؛ callable handlerها از Host به worker منتقل نمی‌شوند.

موارد نیازمند بررسی چرخه عمر و مالکیت:
- ممیزی manifest جاری و README ماژول‌ها نشان می‌دهد maintenance دوره‌ای Learning، Knowledge، AI Learning و Sandbox به lifecycle متعلق به ماژول‌های مالک منتقل شده است؛ `remaining_host_maintenance_callbacks=[]` و `remaining_in_process_task_families=[]` در manifest Task Runtime ثبت شده‌اند.
- Host فقط composition و انتخاب embedded/external mode را انجام می‌دهد؛ این composition به‌تنهایی blocker استقلال Task Runtime نیست.

مسئولیت Task Runtime فراهم‌کردن صف، lease، checkpoint، worker transport و قرارداد اجرای نسخه‌دار است؛ منطق دامنه در ماژول مالک باقی می‌ماند.

## موارد باقی‌مانده

- [x] انتقال task handlerهای فعال به endpointهای HTTP نسخه‌دار؛ manifest هیچ task family درون‌پردازه‌ای باقیمانده‌ای ثبت نمی‌کند.
- [x] انتقال maintenance دوره‌ای Learning، Knowledge، AI Learning و Sandbox به lifecycle ماژول‌های مالک؛ manifest هیچ Host maintenance callback باقیمانده‌ای ثبت نمی‌کند.
- [ ] تست end-to-end هر task type از طریق endpoint نسخه‌دار، شامل timeout، retry، cancellation و checkpoint.
- [x] تست cross-process crash/restart و lease recovery در بسته مستقل؛ `tests/test_process_recovery.py` خروج ناگهانی فرایند پس از checkpoint، reclaim شدن lease، حفظ checkpoint، افزایش epoch و رد نوشتن worker قدیمی را پوشش می‌دهد. PR #1030 روی Linux و Windows موفق شد.
- [ ] پذیرش عملیاتی Windows service، restart policy، چند worker هم‌زمان و crash/recovery روی میزبان هدف.
- [x] تست بسته مستقل cross-process crash/recovery و fencing در PR #1030 روی Linux/Windows؛ merge SHA: `ffe686fdd36cd10dbce007bfdd4400df8dc80056`.
- [ ] بازبینی نهایی dependency/contract graph و consumerهای Host.
- [ ] اجرای integration gateهای کل پروژه پس از تکمیل استقلال عملیاتی همه ماژول‌ها.
- [x] clean-install و تست مستقل Task Runtime در CI روی Windows خارج از checkout
- [ ] فقط پس از تکمیل همه معیارها، تصمیم درباره تغییر `standalone` به `true`

## محدودیت ادعا

تست‌های مستقل ثابت می‌کنند package، queue، worker، migration و API قابل نصب و اجرا بدون Host هستند. manifest جاری نیز نبود task handler درون‌پردازه‌ای و Host maintenance callback باقیمانده را ثبت می‌کند. تست بازیابی checkpoint پس از خروج ناگهانی فرایند و رد mutation توسط worker قدیمی در PR #1030 روی Linux و Windows CI موفق شد و در merge commit `ffe686fdd36cd10dbce007bfdd4400df8dc80056` ادغام شد؛ این شواهد جایگزین پذیرش Windows service، multi-worker و recovery عملیاتی روی میزبان هدف نیست؛ بنابراین `standalone=false` باقی می‌ماند.


## شواهد ادغام PR #973 — ۲۰۲۶-۱۲-۱۶

- PR #973 با squash merge شد؛ commit: `6e1baebab5d02bd41334df894da5a13377d8454b`.
- تست‌های Task Runtime مستقل در Linux و Windows خارج از checkout موفق شدند؛ تست console entrypoint در هر دو سیستم‌عامل موفق شد.
- ماتریس تست مستقل ۱۷ ماژول: ۱۷/۱۷ موفق؛ Host compositionهای مرتبط، Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق.
- Full Test Suite و Full Project Acceptance Suite اجرا نشدند و skipped ماندند.
- هیچ دیتابیس، schema یا migration در این PR تغییر نکرد.
- `standalone=false` باقی است؛ جداسازی launcher خارجی به معنی پذیرش supervisor یا default external mode نیست.


---

## الحاقیه تست قراردادهای HTTP — PR #1071، ۲۰۲۶-۱۲-۲۱

PR #1071 با موفقیت در main ادغام شد. تست‌های جدید در `app/modules/task_runtime/tests/test_worker.py` رفتار dispatch و اعتبارسنجی پاسخ worker را پوشش می‌دهند:

- checkpoint و worker identity به درخواست HTTP منتقل می‌شوند.
- پاسخ‌های HTTP 404، 429 و 503 قابل retry هستند.
- پاسخ HTTP 400 به‌عنوان خطای دائمی شناخته می‌شود.
- JSON نامعتبر، contract version نادرست و result envelope با نوع نامعتبر fail-closed می‌شوند.

تست مستقل Task Runtime روی Linux و Windows و تست مصرف‌کنندگان مستقیم Cloud Resources و Experience و Host schema registry موفق شدند. Module Isolation Audit، Dependency Audit، CodeQL و Browser E2E نیز موفق شدند. اجرای Full Test Suite عمداً skipped ماند.

**محدودیت پذیرش:** این تست‌ها قرارداد dispatch را تقویت می‌کنند؛ تست end-to-end تمام task typeها، cancellation/timeout در میزبان واقعی، بازیابی عملیاتی Windows و پذیرش کامل multi-worker همچنان باز است. `standalone = false` حفظ می‌شود. PR #1071 منطق تولیدی و schema دیتابیس را تغییر نداد.


## پذیرش نهایی — ۲۰۲۶-۱۲-۲۱ / PR #1081

- clean-install و تست‌های مالکیتی Task Runtime روی Linux و Windows موفق شدند؛ core smoke بدون Host و optional HTTP dependencies نیز موفق بود.
- Host lifecycle tests برای queue، API، worker start/stop، lease fencing، mutation guard و compatibility facade موفق شدند.
- Host external mode، versioned module HTTP integration و direct consumers در Learning، Research، Programming، Sandbox و Experience تست شدند.
- تست‌های واقعی OS process برای crash/restart، checkpoint recovery و fencing در Linux/Windows موفق شدند.
- Independent Module Tests برای ۱۷ ماژول، Module Isolation Audit، Dependency Audit، CodeQL و تست‌های هدفمند موفق شدند؛ Full Test Suite عمداً skipped ماند.
- embedded mode همچنان default سازگار با نسخه‌های قبل است؛ external mode به‌صورت مستقل و با process supervisor قابل اجراست. ثبت Windows service و deployment automation پیگیری سطح deployment است، نه وابستگی درون‌ماژول.
- پس از موفقیت این گیت‌ها، app/modules/task_runtime/module.toml به standalone = true تغییر کرد.

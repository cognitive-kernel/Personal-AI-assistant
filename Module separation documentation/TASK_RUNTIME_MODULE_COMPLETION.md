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
- ثبت مرز واقعی integration در main: task handlerهای فعال از HTTP نسخه‌دار استفاده می‌کنند؛ debt باقی‌مانده در lifecycle/maintenance و پذیرش عملیاتی است.

## شواهد تست

PR #973 در commit `6e1baebab5d02bd41334df894da5a13377d8454b` ادغام شد. روی head دقیق `91fee47639e8cb2a4a31b034fad96f487c9b5803` تست clean-install/test Task Runtime در Linux و Windows موفق شد؛ تست مستقل ۱۷ ماژول و Host compositionهای مرتبط نیز موفق بودند. Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق شدند. Full Test Suite و Full Project Acceptance Suite طبق سیاست پروژه skipped ماندند.

## موانع پذیرش کامل

در وضعیت فعلی main، task familyهای فعال در manifestهای Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research به endpointهای HTTP نسخه‌دار متصل‌اند. ممیزی app/main.py و app/host/module_registry.py نشان می‌دهد discover_task_handlers() فقط تنظیمات endpoint را از manifestها می‌خواند و start_worker_lanes() همان map را به Task Runtime می‌دهد؛ callable handlerها از Host به worker منتقل نمی‌شوند.

موارد نیازمند بررسی چرخه عمر و مالکیت:
- تابع `_maintain_learning_runtime()` از طریق `_maintain_host_runtime()` در loop متعلق به Host و با فاصله پیش‌فرض ۶۰ ثانیه اجرا می‌شود؛ ownership این maintenance باید به Learning منتقل یا به lifecycle عمومی ماژول تبدیل شود.
- پاک‌سازی containerهای Sandbox هم هنگام startup و هم در loop نگهداری ۶۰ ثانیه‌ای Host از طریق API عمومی ماژول فراخوانی می‌شود؛ این composition call است، نه task handler درون‌پردازه‌ای، اما scheduling/ownership باید به Sandbox منتقل شود.
- import قدیمی experience_tasks در app/main.py در همان فایل مصرف نمی‌شود و باید در cleanup بعدی بررسی شود.

مسئولیت Task Runtime فراهم‌کردن صف، lease، checkpoint، worker transport و قرارداد اجرای نسخه‌دار است؛ منطق دامنه در ماژول مالک باقی می‌ماند.

## موارد باقی‌مانده

- [ ] انتقال ownership تابع maintenance فعال Learning از Host loop به lifecycle متعلق به Learning، همراه با تست‌های schedule/shutdown/recovery
- [ ] انتقال scheduling و ownership cleanup دوره‌ای Sandbox از Host loop به lifecycle متعلق به Sandbox؛ تست startup/periodic/shutdown لازم است
- [ ] حذف importهای compatibility بلااستفاده از Host پس از بررسی همه consumerها
- [ ] تست end-to-end تمام task types از طریق endpointهای نسخه‌دار
- [ ] تست cross-process crash/restart و lease recovery روی Linux و Windows
- [ ] بازبینی dependency/contract graph و consumerهای Host
- [ ] اجرای integration gateهای کل پروژه
- [x] clean-install و تست مستقل Task Runtime در CI روی Windows خارج از checkout
- [ ] پذیرش عملیاتی Windows service، restart policy و crash/recovery واقعی
- [ ] فقط پس از تکمیل موارد بالا، تصمیم درباره تغییر `standalone` به `true`

## محدودیت ادعا

تست‌های مستقل ثابت می‌کنند package، queue، worker، migration و API قابل نصب و اجرا بدون Host هستند. بررسی manifestها و Host composition روی main نیز نشان می‌دهد task handlerهای فعال از endpointهای HTTP نسخه‌دار استفاده می‌کنند. با این حال، این موارد به‌تنهایی پذیرش عملیاتی، recovery چندپردازه، Windows service lifecycle یا تکمیل چرخه عمر maintenance را ثابت نمی‌کنند؛ بنابراین standalone=false باقی می‌ماند.


## شواهد ادغام PR #973 — ۲۰۲۶-۱۲-۱۶

- PR #973 با squash merge شد؛ commit: `6e1baebab5d02bd41334df894da5a13377d8454b`.
- تست‌های Task Runtime مستقل در Linux و Windows خارج از checkout موفق شدند؛ تست console entrypoint در هر دو سیستم‌عامل موفق شد.
- ماتریس تست مستقل ۱۷ ماژول: ۱۷/۱۷ موفق؛ Host compositionهای مرتبط، Module Isolation Audit، Dependency Audit، CodeQL، Browser smoke و Windows regressions موفق.
- Full Test Suite و Full Project Acceptance Suite اجرا نشدند و skipped ماندند.
- هیچ دیتابیس، schema یا migration در این PR تغییر نکرد.
- `standalone=false` باقی است؛ جداسازی launcher خارجی به معنی پذیرش supervisor یا default external mode نیست.

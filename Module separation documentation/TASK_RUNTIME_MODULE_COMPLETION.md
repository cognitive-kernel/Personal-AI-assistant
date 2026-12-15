# گزارش تفکیک و استقلال ماژول Task Runtime

## وضعیت

- Module: `app/modules/task_runtime`
- Distribution: `portable-task-runtime-contracts`
- Python import: `task_runtime`
- CLI: `task-runtime` و `python -m task_runtime`
- وضعیت پذیرش: `PACKAGE_BOUNDARY_PASS / OPERATIONAL_ACCEPTANCE_PENDING`
- `standalone = false` تا تکمیل پذیرش عملیاتی و بررسی نهایی چرخه عمر Host

## مرز معماری

- هسته Task Runtime فقط از Python standard library استفاده می‌کند.
- FastAPI، Pydantic و Uvicorn فقط برای HTTP API و در extra اختیاری `http` تعریف شده‌اند.
- Task Runtime هیچ import مستقیمی از Host یا ماژول‌های sibling ندارد؛ AST boundary test این مرز را کنترل می‌کند.
- پایگاه داده صف، رویدادها، leaseها، checkpointها و migration history متعلق به خود ماژول است و از `TASK_RUNTIME_DB_PATH` تنظیم می‌شود.
- Worker و scheduler مستقل هستند و worker factory/queue API را از طریق dependency injection دریافت می‌کنند.
- Worker service مستقل فقط endpointهای HTTP نسخه‌دار را می‌پذیرد و callable handlers را رد می‌کند.
- بررسی manifestهای main نشان می‌دهد task familyهای فعال Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research از endpointهای HTTP نسخه‌دار استفاده می‌کنند؛ Host برای این task typeها callable handler به Task Runtime نمی‌دهد.
- API مستقل، queue manager، task policy، authentication و worker lifecycle خود ماژول را به کار می‌گیرد.
- Legacy importer فقط برای انتقال غیرمخرب داده‌های صف قدیمی از Learning است؛ در نصب تازه لازم نیست.

## تغییرات این PR

- افزودن console script `task-runtime` و همسان‌سازی metadata بسته.
- نگه‌داشتن FastAPI/Uvicorn در extras اختیاری و فقط test-client در `requirements.txt`.
- افزودن AST architecture-boundary test برای منع import از Host و ماژول‌های دیگر.
- تقویت clean-install test با `pip install --no-deps`، import خارج از checkout و بررسی نبود FastAPI/Pydantic/Uvicorn و `app`.
- افزودن clean-copy CI اختصاصی Linux و Windows.
- ثبت مرز واقعی integration در main: task handlerهای فعال از HTTP نسخه‌دار استفاده می‌کنند؛ debt باقی‌مانده در lifecycle/maintenance و پذیرش عملیاتی است.

## شواهد تست

تست‌های اختصاصی Linux و Windows در همین PR اجرا می‌شوند. تا دریافت نتیجه CI این تغییرات پذیرفته‌شده یا آماده ادغام محسوب نمی‌شوند.

## موانع پذیرش کامل

در وضعیت فعلی main، task familyهای فعال در manifestهای Learning، Knowledge، Sandbox، Experience، Cloud Resources، Programming و Research به endpointهای HTTP نسخه‌دار متصل‌اند. ممیزی app/main.py و app/host/module_registry.py نشان می‌دهد discover_task_handlers() فقط تنظیمات endpoint را از manifestها می‌خواند و start_worker_lanes() همان map را به Task Runtime می‌دهد؛ callable handlerها از Host به worker منتقل نمی‌شوند.

موارد نیازمند بررسی چرخه عمر و مالکیت:
- تابع _maintain_learning_runtime() در app/main.py تعریف شده و تست مستقیم دارد، اما در کد main هیچ فراخوانی زمان‌بندی‌شده‌ای برای آن پیدا نشد؛ باید درباره حذف یا انتقال آن به Learning تصمیم‌گیری شود.
- پاک‌سازی containerهای Sandbox هنگام startup از طریق API عمومی ماژول فراخوانی می‌شود؛ این composition call است، نه task handler درون‌پردازه‌ای.
- import قدیمی experience_tasks در app/main.py در همان فایل مصرف نمی‌شود و باید در cleanup بعدی بررسی شود.

مسئولیت Task Runtime فراهم‌کردن صف، lease، checkpoint، worker transport و قرارداد اجرای نسخه‌دار است؛ منطق دامنه در ماژول مالک باقی می‌ماند.

## موارد باقی‌مانده

- [ ] تعیین تکلیف تابع maintenance بلااستفاده/زمان‌بندی‌نشده Learning در Host و انتقال یا حذف آن با تست‌های مربوط
- [ ] تعیین قرارداد lifecycle برای cleanup دوره‌ای Sandbox؛ در حال حاضر فقط cleanup زمان startup دیده شد
- [ ] حذف importهای compatibility بلااستفاده از Host پس از بررسی همه consumerها
- [ ] تست end-to-end تمام task types از طریق endpointهای نسخه‌دار
- [ ] تست cross-process crash/restart و lease recovery روی Linux و Windows
- [ ] بازبینی dependency/contract graph و consumerهای Host
- [ ] اجرای integration gateهای کل پروژه
- [ ] اعتبارسنجی محلی Windows
- [ ] فقط پس از تکمیل موارد بالا، تصمیم درباره تغییر `standalone` به `true`

## محدودیت ادعا

تست‌های مستقل ثابت می‌کنند package، queue، worker، migration و API قابل نصب و اجرا بدون Host هستند. بررسی manifestها و Host composition روی main نیز نشان می‌دهد task handlerهای فعال از endpointهای HTTP نسخه‌دار استفاده می‌کنند. با این حال، این موارد به‌تنهایی پذیرش عملیاتی، recovery چندپردازه، Windows service lifecycle یا تکمیل چرخه عمر maintenance را ثابت نمی‌کنند؛ بنابراین standalone=false باقی می‌ماند.

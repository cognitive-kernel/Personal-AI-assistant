# گزارش تفکیک و استقلال ماژول Task Runtime

## وضعیت

- Module: `app/modules/task_runtime`
- Branch: `module/task-runtime-independence`
- Base: `refactor/independent-module-layout`
- Distribution: `portable-task-runtime-contracts`
- Python import: `task_runtime`
- CLI: `task-runtime` و `python -m task_runtime`
- وضعیت پذیرش: `PACKAGE_BOUNDARY_PASS / HOST_INTEGRATION_PENDING`
- `standalone = false` تا حذف handlerهای in-process و callbackهای Host از مسیر اجرای برنامه

## مرز معماری

- هسته Task Runtime فقط از Python standard library استفاده می‌کند.
- FastAPI، Pydantic و Uvicorn فقط برای HTTP API و در extra اختیاری `http` تعریف شده‌اند.
- Task Runtime هیچ import مستقیمی از Host یا ماژول‌های sibling ندارد؛ AST boundary test این مرز را کنترل می‌کند.
- پایگاه داده صف، رویدادها، leaseها، checkpointها و migration history متعلق به خود ماژول است و از `TASK_RUNTIME_DB_PATH` تنظیم می‌شود.
- Worker و scheduler مستقل هستند و worker factory/queue API را از طریق dependency injection دریافت می‌کنند.
- Worker service مستقل فقط endpointهای HTTP نسخه‌دار را می‌پذیرد و callable handlers را رد می‌کند.
- API مستقل، queue manager، task policy، authentication و worker lifecycle خود ماژول را به کار می‌گیرد.
- Legacy importer فقط برای انتقال غیرمخرب داده‌های صف قدیمی از Learning است؛ در نصب تازه لازم نیست.

## تغییرات انجام‌شده

- افزودن console script `task-runtime` و همسان‌سازی metadata بسته.
- نگه‌داشتن FastAPI/Uvicorn در extras اختیاری و فقط test-client در `requirements.txt`.
- افزودن AST architecture-boundary test برای منع import از Host و ماژول‌های دیگر.
- تقویت clean-install test با `pip install --no-deps`، import خارج از checkout و بررسی نبود FastAPI/Pydantic/Uvicorn و `app`.
- افزودن clean-copy CI اختصاصی Linux و Windows.
- مستندسازی دقیق مرز integration و handlerهای in-process باقی‌مانده در Host.

## شواهد تست

- Linux isolated job: **62 passed**.
- Linux core clean-install smoke test: **passed**.
- Windows isolated job: **62 passed**.
- Windows core clean-install smoke test: **passed**.
- Dedicated workflow run: [Task Runtime Standalone](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48114659627) — هر دو job موفق.

## موانع پذیرش کامل

برنامه Host هنوز برای بخشی از task types از callable handlerهای in-process استفاده می‌کند. این موارد باید در ماژول مالک خودشان به endpointهای HTTP/CLI نسخه‌دار منتقل شوند؛ Task Runtime نباید پیاده‌سازی آن ماژول‌ها را import کند:

- Learning job، curriculum، candidate review و sandbox review
- Knowledge validation و Learning knowledge-graph review
- Factual claim verification
- Host maintenance callbacks برای Learning runtime maintenance و sandbox language-runner cleanup

مسئولیت Task Runtime در این مرحله فراهم‌کردن قرارداد و worker transport مستقل است. مهاجرت منطق دامنه به endpointهای مالک باید در PRهای ماژول‌های Learning، Knowledge و سایر مالکان انجام شود.

## موارد باقی‌مانده

- [ ] انتقال تمام handlerهای in-process باقی‌مانده به endpointهای ماژول مالک
- [ ] جایگزینی maintenance callbacks با قرارداد lifecycle/HTTP مستقل
- [ ] حذف ثبت callable handlerها از Host composition برای مسیر standalone
- [ ] تست end-to-end تمام task types از طریق endpointهای نسخه‌دار
- [ ] تست cross-process crash/restart و lease recovery روی Linux و Windows
- [ ] بازبینی dependency/contract graph و consumerهای Host
- [ ] اجرای integration gateهای کل پروژه
- [ ] اعتبارسنجی محلی Windows
- [ ] فقط پس از تکمیل موارد بالا، تصمیم درباره تغییر `standalone` به `true`

## محدودیت ادعا

تست‌های مستقل ثابت می‌کنند package، queue، worker، migration و API قابل نصب و اجرا بدون Host هستند. این شواهد به‌تنهایی ثابت نمی‌کنند که تمام task handlerهای برنامه از Host جدا شده‌اند. تا تکمیل موارد بالا، Task Runtime یک package مستقلِ معتبر با integration ناتمام است، نه ماژول نهایی پذیرفته‌شده.

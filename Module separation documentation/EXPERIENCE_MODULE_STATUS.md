# Experience — برنامه تفکیک و گزارش پیشرفت

## وضعیت

- Module: `app/modules/experience`
- Branch: `module/experience-independence`
- Base: `refactor/independent-module-layout`
- Distribution: `portable-experience`
- Import package: `experience`
- Python: `>=3.10`
- وضعیت تست مستقل: Linux و Windows موفق؛ Host composition و peer integration نیز پذیرفته شده‌اند.
- وضعیت انتشار: `standalone=true` پس از پذیرش PR #1079.

## ممیزی اولیه

ماژول در ساختار اولیه دارای `api`، `application`، `domain`، `infrastructure`، UI assets و private SQLite schema v7 است. ارتباط با Task Runtime، Research، LLM Runtime، Learning و Sandbox از طریق HTTP clients یا subprocess انجام می‌شود. این ادعاها باید با import-boundary tests و clean-copy installation تأیید شوند.

یافته‌های اولیه:
- `pyproject.toml` قبلاً FastAPI، Pydantic، Uvicorn و httpx2 را اجباری نصب می‌کرد؛ در حالی که README و manifest قابلیت‌های HTTP را به‌عنوان مرز اختیاری معرفی می‌کردند.
- `module.toml` همین dependencies را در بخش `external` اجباری می‌دانست.
- `pyproject.toml` فقط package-dir ریشه را صریح map می‌کرد.
- تست‌های `test_public_api.py` و legacy schema/import در namespace میزبان `app.modules.experience` import داشتند.
- تست packaging پیش از جداسازی core و HTTP، API را از نصب package بدون تفکیک optional extras اجرا می‌کرد.
- database migration stream خصوصی در `experience_schema_migrations` و schema version 7 است؛ این نام باید در تمام smoke tests با manifest هم‌خوان باشد.

## تغییرات انجام‌شده در شاخه ماژول

- [x] `pyproject.toml`: core dependencies خالی؛ extras جداگانه `http`، `server` و `test`.
- [x] package-dir صریح برای root، api، application، domain و infrastructure.
- [x] CLI `experience-api` و UI package data حفظ شد.
- [x] `module.toml`: external dependencies خالی، optional dependencies ثبت‌شده، entrypoint اصلاح‌شده به `experience.api:create_app`.
- [x] README نصب core و optional extras را توضیح می‌دهد.
- [x] `requirements.txt` به راهنمای نصب extras تبدیل شد تا dependency اجباری پنهان ایجاد نکند.
- [x] test-only Host imports در public API و legacy schema/import تست‌ها به public package تغییر کرد.
- [x] packaging tests به core clean install و optional HTTP install تفکیک شد.
- [x] architecture test برای منع Host/sibling imports اضافه شد.
- [x] dedicated Linux/Windows workflow با کپی فقط پوشه Experience بیرون checkout اضافه شد.
- [x] smoke test migration table canonical به `experience_schema_migrations` اصلاح شد.
- [x] خطای TOML ناشی از multiline inline-table در `package-dir` از خروجی CI شناسایی و در commit `cc2021d67f39f66a00e614e96223dc3fb59e0254` اصلاح شد.

## اعتبارسنجی طراحی‌شده

Dedicated workflow: `.github/workflows/experience-standalone.yml`؛ آخرین اجرای پس از اصلاح TOML: [run #48234831075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48234831075)؛ Linux موفق و Windows با یک شکست تستی پایان یافته است.

در هر سیستم Linux و Windows:
1. فقط پوشه Experience خارج از repository checkout کپی می‌شود.
2. `.[test]` نصب می‌شود و تمام تست‌های ماژول اجرا می‌شوند.
3. core با `pip install --no-deps --target` نصب می‌شود.
4. import و use caseهای core با `python -I -S` اجرا می‌شوند.
5. نبود FastAPI/Pydantic/Uvicorn/httpx2 و Host imports بررسی می‌شود.
6. private SQLite schema version 7 و UI assets بررسی می‌شوند.

## کارهای باقی‌مانده

- [x] اجرای workflow مستقل Linux؛ job موفق.
- [ ] اجرای workflow مستقل Windows؛ 63 تست موفق و یک تست ناموفق، نیازمند اصلاح.
- [ ] بازبینی کامل runtime imports و dynamic imports.
- [ ] تکمیل contract tests برای Task Runtime lease/checkpoint، Research source freshness، LLM Runtime chat/embeddings و Learning retained knowledge.
- [ ] بازبینی DNS/URL validation، redirect denial، response-size limits و token handling.
- [ ] بازبینی Sandbox consent fail-closed و Docker digest pinning، no-network، read-only workspace و resource limits.
- [ ] بررسی migration upgrade/rollback و انتقال داده‌های legacy با idempotency/rollback.
- [ ] بازبینی Host composition و route/task registration بدون object/callable injection.
- [ ] اجرای full-project integration پس از عبور تست‌های مستقل.
- [ ] local Windows validation و بازبینی نهایی diff/PR.
- [ ] فقط پس از تمام acceptance gates، تصمیم درباره تغییر `standalone=false`.

## دروازه انتخاب ماژول بعدی

ماژول بعدی انتخاب نمی‌شود تا dedicated workflow هر دو سیستم Linux و Windows موفق شود و نتیجه دقیق تست‌ها در همین گزارش، migration log و master checklist ثبت شود. شکست هر تست ابتدا در همین ماژول رفع می‌شود.


## نتیجه واقعی اجرای CI — 2026-12-09

- Workflow: [Experience Standalone run #48234831075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48234831075)
- Commit آزمایش‌شده: `cc2021d67f39f66a00e614e96223dc3fb59e0254`.
- Linux: تمام مراحل job موفق؛ شامل نصب تست، اجرای تست‌های ماژول و core clean-install smoke test.
- Windows: نصب dependencies موفق؛ تست‌ها با نتیجه **63 passed, 1 failed** خاتمه یافتند؛ core smoke test به دلیل توقف job اجرا نشد.
- تست شکست‌خورده: `tests/test_runtime_clients.py::test_experience_docker_runner_uses_hardened_flags_and_current_consent`.
- علت ثبت‌شده در log: اجرای mock‌شده Docker executable با `OSError: [WinError 193] %1 is not a valid Win32 application` و تبدیل آن به `SandboxUnavailable: Docker could not be started.`.
- این خطا از اجرای واقعی Docker نیست؛ تست روی Windows، مسیر mock مربوط به اجرای subprocess را به شکلی ناسازگار با Windows فراخوانی می‌کند. باید خود تست و قرارداد mock با رفتار واقعی `subprocess.Popen` در Windows هم‌راستا شود؛ تا بررسی کد، اصلاح دقیق قطعی اعلام نمی‌شود.
- وضعیت تصمیم: **Experience هنوز gate تست مستقل Linux/Windows را پاس نکرده است. ماژول بعدی انتخاب نمی‌شود.**
- هیچ تغییری در `main` انجام نشده و `standalone=false` حفظ می‌شود.


## اصلاح پس از شکست Windows — 2026-12-09

- تست `test_experience_docker_runner_uses_hardened_flags_and_current_consent` به‌روزرسانی شد.
- مشکل قبلی: تست یک فایل اجرایی POSIX با shebang می‌ساخت و آن را از طریق `subprocess.Popen` اجرا می‌کرد؛ Windows آن را با `WinError 193` رد می‌کرد.
- اصلاح: اجرای فایل جعلی حذف و `subprocess.Popen` با fake process قابل‌کنترل جایگزین شد. تست همچنان آرگومان‌های امنیتی Docker، shell=False و ورودی استاندارد غیرفعال را بررسی می‌کند؛ رفتار production تغییر نکرده است.
- Commit اصلاح: `12a0d2fbe27579fe48793f1604e5e9f76e348fa7`.
- اجرای مجدد: [run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857).
- وضعیت زمان ثبت: Linux و Windows هر دو در حال اجرا؛ نتیجه نهایی هنوز تأیید نشده است.


## نتیجه نهایی تست مستقل — 2026-12-09

<escape></escape>- Workflow: [Experience Standalone run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857)
- Commit ماژول آزمایش‌شده: `12a0d2fbe27579fe48793f1604e5e9f76e348fa7`.
- Linux: **64 passed**؛ core clean-install smoke test موفق.
- Windows: **64 passed**؛ core clean-install smoke test موفق.
- هر دو job با conclusion برابر `success` خاتمه یافتند.
- اصلاح تست Docker runner در Windows با fake process مستقل از سیستم‌عامل انجام شد؛ کد production مربوط به sandbox تغییر نکرد.
- نتیجه: شرط تست مستقل دو سیستم‌عامل برای Experience پاس شد.
- محدودیت: این نتیجه به معنی تأیید کامل Host composition، migration ownership یا full-project acceptance نیست؛ موارد یکپارچه‌سازی باز همچنان باید جداگانه بررسی شوند.
- `standalone=false` تا تکمیل acceptance gates حفظ می‌شود؛ هیچ merge به `main` انجام نشده.


## پذیرش نهایی — ۲۰۲۶-۱۲-۲۱ / PR #1079

- Dedicated clean-install و تست‌های مالکیتی Experience روی Linux و Windows موفق شدند؛ core smoke با schema v7 و بدون Host/optional dependencies موفق بود.
- Host integration tests برای routeها، lifecycle، Task Runtime lease/checkpoint، Research source revalidation، Learning relationship، Sandbox consent/harness، feedback و UI موفق شدند.
- Dependency Audit موفق؛ Full Test Suite عمداً skipped باقی ماند.
- خطای تاریخی WinError 193 در mock subprocess از قبل با fake process مستقل از سیستم‌عامل رفع شده بود؛ اجرای فعلی Windows موفق است.
- Host adapter از طریق configure_host_ports سرویس‌های محلی را به ports تزریق می‌کند؛ بسته مستقل همچنان HTTP clients و Docker adapter خود را دارد و هیچ Host/sibling import در package ندارد.
- پس از موفقیت این گیت‌ها، app/modules/experience/module.toml به standalone = true تغییر کرد.
- Full-project acceptance و local target-host validation همچنان تا تکمیل همه ۱۷ ماژول deferred هستند.

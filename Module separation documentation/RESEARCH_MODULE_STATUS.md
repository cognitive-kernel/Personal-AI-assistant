# Research Module Independence — Status and Work Plan

## انتخاب ماژول

- تاریخ انتخاب: 2026-12-09
- شرط ورود: Experience dedicated workflow در Linux و Windows هر دو موفق شد.
- شواهد: [Experience Standalone run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857)
  - Linux: 64 passed و core clean-install smoke test موفق.
  - Windows: 64 passed و core clean-install smoke test موفق.
- ماژول انتخاب‌شده: `research`.
- شاخه کاری: `module/research-independence`.
- شاخه پایه: `refactor/independent-module-layout`.
- وضعیت: فقط branch ایجاد شده؛ هنوز هیچ تغییری در سورس Research انجام نشده است.

## دلیل انتخاب Research

ممیزی اولیه فایل‌های `module.toml`، `pyproject.toml` و README نشان داد:

1. README ادعا می‌کند core فقط از standard library استفاده می‌کند، اما `pyproject.toml` در حال حاضر FastAPI، Pydantic و OpenTelemetry را به dependencies اجباری تبدیل کرده است.
2. HTTP API به‌عنوان قابلیت اختیاری معرفی شده، اما فقط extra ناقص `http` تعریف شده و OpenTelemetry هنوز در core اجباری است.
3. ماژول چند peer contract نسخه‌دار با Knowledge، Chat، Experience، Ollama و Task Runtime دارد؛ باید import graph و مرزهای HTTP در کد واقعی بررسی شوند، نه اینکه صرفاً به manifest اعتماد شود.
4. ماژول شامل source discovery با DNS-pinned HTTP، کنترل SSRF، planning، task execution، persistence خصوصی SQLite، API و تست‌های مستقل است؛ بنابراین هم مرزهای امنیتی و هم مالکیت داده نیازمند تست مستقل‌اند.

## هدف استقلال

- توزیع مستقل قابل نصب و import package پایدار.
- core بدون وابستگی اجباری third-party؛ هر قابلیت خارجی فقط در extra متناسب.
- جداسازی لایه‌های domain/application/adapters/infrastructure/api و منع import مستقیم Host یا sibling modules.
- مالکیت کامل دیتابیس SQLite، schema migrations، checksum و rollback.
- peer integrationها فقط از قرارداد HTTP نسخه‌دار و با fail-closed behavior.
- حفظ DNS pinning، جلوگیری از SSRF/redirect bypass و محدودیت پاسخ/زمان.
- اجرای API مستقل با loopback authentication و optional bearer token.
- نصب و اجرای تست در clean-copy خارج از repository در Linux و Windows.
- اثبات core clean-install بدون extras در هر دو سیستم.

## مراحل کار

1. ممیزی کامل dependency/import graph، package metadata، entrypoints، tests و assets.
2. تعیین package contract و تفکیک core از HTTP/server/test extras.
3. اصلاح imports و حذف Host/sibling Python coupling از runtime و tests.
4. بررسی migration ownership، schema upgrade/rollback و private DB path.
5. بررسی peer HTTP clients، token handling، timeout، retries و unavailable behavior.
6. بررسی SSRF، DNS pinning، redirect handling، TLS، response limits و security tests.
7. افزودن architecture tests و packaging tests برای core و optional extras.
8. افزودن workflow مستقل clean-copy برای Linux و Windows.
9. اجرای تست‌ها؛ رفع هر شکست و تکرار CI تا هر دو سیستم سبز شوند.
10. ثبت شواهد و موانع در همین گزارش و migration log.

## Gates و قواعد

- تا موفقیت تست مستقل Linux و Windows، ماژول بعدی انتخاب نمی‌شود.
- پس از موفقیت تست مستقل، فقط انتخاب ماژول بعدی مجاز می‌شود؛ این به معنی `standalone=true` نیست.
- Host composition، migration ownership، security integration و full-project acceptance جداگانه gate هستند.
- `standalone=false` تا عبور همه acceptance gates حفظ می‌شود.
- هیچ merge به `main` بدون درخواست صریح کاربر انجام نمی‌شود.

## وضعیت فعلی

- [x] ثبت نتیجه موفق Experience و شواهد آن.
- [x] انتخاب Research پس از سبز شدن Linux/Windows Experience.
- [x] ایجاد شاخه کاری Research از base تعیین‌شده.
- [ ] تکمیل ممیزی Research.
- [ ] اجرای تغییرات استقلال.
- [ ] Linux isolated tests و core clean-install.
- [ ] Windows isolated tests و core clean-install.
- [ ] ثبت نتیجه نهایی و انتخاب ماژول بعدی.


## پیشرفت پیاده‌سازی — 2026-12-09

### تغییرات انجام‌شده در شاخه `module/research-independence`

- [x] تبدیل dependencies اجباری در `pyproject.toml` به `dependencies = []`.
- [x] تعریف extras مستقل `http`، `server`، `observability` و `test`.
- [x] اصلاح package mapping به TOML معتبر تک‌خطی برای `package-dir`.
- [x] تبدیل `requirements.txt` به راهنمای نصب extras تا نصب core وابستگی اضافه تحمیل نکند.
- [x] بازنویسی README برای تفکیک core و API اختیاری و توضیح entrypoints و نصب.
- [x] بازنویسی `tests/test_packaging.py`:
  - نصب core با `--no-deps` در target مستقل.
  - اجرای core probe با `python -I -S`.
  - بررسی عدم حضور FastAPI/Pydantic/Uvicorn/OpenTelemetry در محیط core.
  - استفاده از private SQLite history و بررسی API اختیاری با test dependencies.
- [x] افزودن `tests/test_architecture.py` برای منع import مستقیم Host و sibling modules و الزام core dependency خالی.
- [x] افزودن `.github/workflows/research-standalone.yml` با clean-copy خارج از checkout و jobهای Linux/Windows.
- [x] اصلاح smoke test workflow برای استفاده از public core API و جدول migration واقعی `module_schema_migrations` نسخه 1.

### Commitها

- `e846918b8370be1c57898854c827a8410f99dcca` — optional dependency extras
- `091d6cf421129f83401893acf5380dad969a3e25` — TOML package mapping fix
- `5b167068bd045f7d631274b6066819d843339483` — packaging tests
- `f7a39c05f632e6a5ab0df9f16acd07116d3e70dc` — architecture tests
- `59c7e012add0a23b15d5cfd383c8ad0c5ed4a542` — isolated workflow
- `c5f5c9622e4c2144ce0041f727cd1795d705a9c8` — workflow smoke-test correction

### CI

- [Research Standalone run #48249873741](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48249873741)
- وضعیت زمان ثبت: `pending`; نتیجه تست Linux/Windows هنوز موجود نیست.
- هیچ ادعایی درباره موفقیت تست‌های Research ثبت نمی‌شود تا نتیجه واقعی هر دو job دریافت شود.

### ممیزی‌های باقی‌مانده

- [ ] تأیید dependency/import graph واقعی؛ به‌خصوص بررسی نیاز احتمالی کد به OpenTelemetry خارج از core.
- [ ] بررسی تمام test imports و API contracts.
- [ ] تست کامل private DB migration، checksum، corruption و rollback.
- [ ] بررسی SSRF/DNS pinning/redirect/TLS/response-size/timeout boundaries.
- [ ] بررسی HTTP peer clients و خطاهای unavailable/retry/auth.
- [ ] رفع شکست‌های احتمالی CI و تکرار تا Linux و Windows سبز شوند.
- [ ] بررسی Host composition و full-project acceptance.

**وضعیت فعلی:** پیاده‌سازی اولیه package boundary و workflow انجام شده؛ استقلال Research هنوز تأیید نشده است. تا سبز شدن هر دو سیستم، ماژول دیگری انتخاب نمی‌شود و `standalone=false` باقی می‌ماند.


### تکمیل ممیزی importهای runtime — 2026-12-09

- فایل‌های اصلی source acquisition، application orchestration و peer clients بررسی شدند.
- importهای شبکه و source acquisition بر پایه standard library هستند: `urllib`، `http.client`، `socket`، `ipaddress` و `ssl`/transportهای مرتبط.
- peer clients برای Chat، Experience، Knowledge، Ollama و Task Runtime از HTTP clientهای متعلق به خود Research و standard library استفاده می‌کنند.
- در فایل‌های runtime بررسی‌شده، import مستقیم Host یا sibling module مشاهده نشد؛ architecture test کل درخت Python شامل tests را enforce می‌کند.
- OpenTelemetry در importهای runtime بررسی‌شده استفاده نشده؛ در `module.toml` نیز به‌عنوان قابلیت optional و نه dependency اجباری ثبت شد.
- `module.toml` اکنون `external = []) دارد و third-party HTTP/server packages را optional اعلام می‌کند.
- توجه: ممیزی این مرحله، جایگزین تست‌های security و integration کامل نیست.

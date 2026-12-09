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

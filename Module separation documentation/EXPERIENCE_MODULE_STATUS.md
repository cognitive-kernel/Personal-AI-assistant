# Experience — برنامه تفکیک و گزارش پیشرفت

## وضعیت

- Module: `app/modules/experience`
- Branch: `module/experience-independence`
- Base: `refactor/independent-module-layout`
- Distribution: `portable-experience`
- Import package: `experience`
- Python: `>=3.10`
- وضعیت تست مستقل: در انتظار اجرای GitHub Actions
- وضعیت انتشار: `standalone=false`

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

Dedicated workflow: `.github/workflows/experience-standalone.yml`؛ آخرین اجرای پس از اصلاح TOML در انتظار/در حال اجرا است: [run #48234831075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48234831075).

در هر سیستم Linux و Windows:
1. فقط پوشه Experience خارج از repository checkout کپی می‌شود.
2. `.[test]` نصب می‌شود و تمام تست‌های ماژول اجرا می‌شوند.
3. core با `pip install --no-deps --target` نصب می‌شود.
4. import و use caseهای core با `python -I -S` اجرا می‌شوند.
5. نبود FastAPI/Pydantic/Uvicorn/httpx2 و Host imports بررسی می‌شود.
6. private SQLite schema version 7 و UI assets بررسی می‌شوند.

## کارهای باقی‌مانده

- [ ] اجرای workflow و رفع خطاهای Linux.
- [ ] اجرای workflow و رفع خطاهای Windows.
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

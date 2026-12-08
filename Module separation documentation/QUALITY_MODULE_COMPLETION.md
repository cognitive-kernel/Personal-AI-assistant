# گزارش تکمیل ماژول Quality

**ماژول هدف:** `app/modules/quality`  
**شاخه کاری:** `module/quality-independence`  
**شاخه مبنا:** `refactor/independent-module-layout`  
**دامنه:** فقط Quality؛ هیچ ماژول دیگری در این تغییرات ویرایش نشده است.

## دلیل انتخاب

Quality نسبت به ماژول‌های orchestration و runtime سطح دامنه محدودتری دارد، دیتاست نسخه‌دار، API عمومی، runner، دیتابیس خصوصی و تست‌های مستقل موجود دارد. بنابراین امکان تکمیل مرزهای بسته‌بندی و ارتباط بیرونی آن با ریسک محدودتر فراهم است.

## تغییرات پیاده‌سازی‌شده

1. اضافه شدن `adapters/http_json.py` با کلاینت HTTP/JSON مبتنی بر کتابخانه استاندارد Python.
2. تعریف قراردادهای بیرونی نسخه‌دار:
   - `quality.answer.v1`: ارسال prompt و دریافت answer.
   - `quality.audit.v1`: دریافت metadata ممیزی؛ اختیاری و قابل غیرفعال‌سازی.
   - `quality.models.v1`: دریافت فهرست مدل‌ها.
3. اضافه شدن CLI مستقل `quality-evaluate` در `cli.py` و ثبت آن در `pyproject.toml`.
4. افزودن adapters به فهرست packageهای قابل نصب و نگهداری دیتاست benchmark در بسته.
5. مستندسازی نصب، اجرا، timeout، سقف پاسخ، حریم خصوصی و قراردادهای HTTP در README ماژول.
6. افزودن تست مرز معماری برای جلوگیری از import شدن Host یا scripts از کد اجرایی بسته.
7. افزودن تست‌های adapter برای قراردادها، پاسخ نامعتبر و اعتبارسنجی endpoint/timeout.
8. تقویت تست نصب در محیط ایزوله برای import بسته، CLI، adapter و persistence بدون بارگذاری `app`.

## مرز معماری نهایی

- وابستگی‌های Python زمان اجرا: فقط کتابخانه استاندارد؛ `dependencies = []`.
- دیتابیس: SQLite اختصاصی Quality با `QUALITY_DB_PATH` و migration checksummed.
- ارتباط با سرویس‌های بیرونی: HTTP/JSON نسخه‌دار؛ هیچ import مستقیم از Host/Chat/Ollama یا ماژول داخلی دیگر در بسته مجاز نیست.
- audit اختیاری است؛ در نبود آن benchmark می‌تواند بدون audit ادامه دهد.
- گزارش ذخیره‌شده redacted است و prompt/answer خام از history حذف می‌شوند.
- خروجی lexical diagnostics تأیید factual یا semantic نیست و quality score محسوب نمی‌شود.

## وضعیت پذیرش

| معیار | وضعیت | شاهد |
|---|---|---|
| manifest و بسته‌بندی مستقل | پیاده‌سازی شد؛ CI لازم است | `module.toml`, `pyproject.toml` |
| runtime dependencies | بدون وابستگی ثالث | `requirements.txt`, `pyproject.toml` |
| public API و benchmark data | موجود | `answer_quality`, `benchmarks/v1/cases.jsonl` |
| ارتباط بیرونی نسخه‌دار | پیاده‌سازی شد؛ تست CI لازم است | `adapters/http_json.py`, `cli.py` |
| DB خصوصی و migration | موجود؛ تست CI لازم است | `infrastructure/database.py`, `schema.py`, `repository.py` |
| منع import داخلی Host | تست معماری موفق؛ نصب ایزوله بدون import app | `tests/test_architecture_boundary.py` |
| نصب clean environment و import بیرون مخزن | تست نصب ایزوله موفق | `tests/test_packaging.py` |
| تست مستقل ماژول | **۵۲ passed** روی commit ce0ab264 | `app/modules/quality/tests` |
| Windows clean install | هنوز تأیید نشده | گزارش CI و تست محلی |
| `standalone = true` | عمداً هنوز تنظیم نشده | فقط پس از موفقیت همه گیت‌ها تغییر می‌کند |

## نکته درباره سازگاری قدیمی

اسکریپت قدیمی `scripts/run_answer_quality_eval.py` هنوز یک adapter سطح مخزن است و از Host، Chat و Ollama استفاده می‌کند. CLI جدید ماژول مسیر مستقل و قراردادمحور را فراهم می‌کند؛ اسکریپت قدیمی تا زمان مهاجرت/حذف کنترل‌شده به‌عنوان مسیر legacy باقی می‌ماند. به همین دلیل، تا زمان اجرای تست‌های CI و تعیین تکلیف مسیر legacy، manifest به‌صورت محافظه‌کارانه `standalone = false` باقی می‌ماند.

## دستورات اعتبارسنجی

از مسیر `app/modules/quality`:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

برای اعتبارسنجی یکپارچه، تست‌های ماژول در CI شاخه `module/quality-independence` باید روی commit نهایی اجرا شوند. سبز بودن تست‌های ماژول به‌تنهایی مجوز تغییر manifest به standalone نیست؛ legacy integration و Windows validation نیز باید تعیین تکلیف شوند.

## نتیجه

مرز بسته‌بندی و مسیر مستقل HTTP/CLI برای Quality پیاده‌سازی شده و تست‌های لازم اضافه شده‌اند. وضعیت «استقلال تأییدشده» هنوز اعلام نمی‌شود تا CI روی HEAD نهایی موفق شود و مسیر legacy و اعتبارسنجی ویندوز بسته شوند.


## شواهد CI روی HEAD

- تست مستقل ماژول Quality: **۵۲ passed** روی commit `ce0ab2642b1472d50028f834f6a1a0775b78e906`.
- Dependency Audit: موفق.
- Workflow کلی Independent Module Tests: ناموفق، اما job خود Quality موفق بود؛ job جداگانه `Legacy schema registry Host orchestration` به‌علت دو خطای خارج از محدوده Quality در `tests/test_schema_registry.py` (fingerprintهای Learning و مالکیت جدول Self Improvement) شکست خورد.
- Full-project acceptance به‌دلیل بسته‌نشدن گیت standalone اجرا نشد.
- Windows clean install هنوز تأیید نشده است.

## تصمیم نهایی فعلی

بسته‌بندی، CLI مستقل و قراردادهای بیرونی Quality پیاده‌سازی شده و تست‌های مستقل آن سبز است؛ اما استقلال نهایی هنوز تأیید نمی‌شود. اسکریپت legacy `scripts/run_answer_quality_eval.py` همچنان Host/Chat/Ollama را import می‌کند و Windows packaging باید تأیید شود. بنابراین `standalone=false` حفظ شده و ماژول بعدی شروع نمی‌شود.

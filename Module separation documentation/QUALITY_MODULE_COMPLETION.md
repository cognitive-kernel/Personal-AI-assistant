# گزارش تکمیل ماژول Quality

**ماژول هدف:** `app/modules/quality`  
**شاخه کاری:** `module/quality-independence`  
**شاخه مبنا:** `refactor/independent-module-layout`  
**دامنه:** فقط Quality؛ هیچ ماژول دیگری در این تغییرات ویرایش نشده است.

## مرز استقلال

ماژول Quality اکنون به‌عنوان بسته‌ای مستقل تعریف شده است:

- نام توزیع: `portable-answer-quality-primitives`
- ورودی CLI: `quality-evaluate`
- حداقل نسخه Python: 3.10
- وابستگی زمان اجرا: فقط کتابخانه استاندارد؛ بدون dependency ثالث
- ارتباط بیرونی: قراردادهای HTTP/JSON نسخه‌دار
- دیتابیس: SQLite اختصاصی با مسیر قابل تنظیم `QUALITY_DB_PATH`
- داده benchmark: همراه بسته نصب می‌شود.
- بسته هیچ import مستقیمی از Host، Chat، Ollama یا ماژول‌های داخلی مخزن ندارد.

## تغییرات پیاده‌سازی

1. افزودن HTTP/JSON adapters مبتنی بر کتابخانه استاندارد Python.
2. قراردادهای بیرونی نسخه‌دار:
   - `quality.answer.v1`
   - `quality.audit.v1` (اختیاری)
   - `quality.models.v1`
3. CLI مستقل و entry point نصب‌پذیر `quality-evaluate`.
4. افزودن adapters و benchmark data به wheel.
5. دیتابیس خصوصی، migration checksummed و ذخیره‌سازی گزارش redacted.
6. تست architecture boundary برای جلوگیری از import شدن Host/repository internals.
7. تست isolated install که API، CLI، HTTP adapter، benchmark data و persistence را بدون بارگذاری `app` بررسی می‌کند.
8. مستندسازی نصب، اجرا، privacy، timeout، response cap و قراردادهای بیرونی.

## مرز Host و سازگاری قدیمی

`scripts/run_answer_quality_eval.py` یک ورودی orchestration متعلق به لایهٔ Host است که برای سازگاری با pipeline زندهٔ Research و فرآیند human adjudication نگه داشته شده است. این اسکریپت جزو توزیع Quality نیست، از داخل بسته import نمی‌شود و بخشی از dependency graph بسته مستقل نیست. مصرف‌کنندگان جدید باید از بسته نصب‌پذیر و HTTP contracts استفاده کنند. این تفکیک در README و تست معماری enforce شده است.

## معیارهای پذیرش

| معیار | وضعیت |
|---|---|
| manifest مستقل | `standalone = true` |
| وابستگی زمان اجرا | فقط standard library |
| wheel و نصب ایزوله | تست خودکار دارد |
| benchmark data در بسته | تست خودکار دارد |
| CLI مستقل | entry point ثبت شده و تست می‌شود |
| HTTP integration contracts | تست adapter دارد |
| Host/import boundary | تست AST و isolated import دارد |
| دیتابیس خصوصی و redacted history | تست repository/database دارد |
| Windows clean install | نتیجهٔ workflow جاری باید تأیید شود |
| کل تست‌های Host مخزن | خارج از معیار استقلال بسته؛ به‌صورت جداگانه پیگیری می‌شود |

## دستورات تست

از مسیر `app/modules/quality`:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

تست بسته‌بندی، نصب را در target ایزوله انجام می‌دهد و سپس با Python isolated mode ماژول را import و اجرا می‌کند. تست architecture نیز هرگونه import مستقیم Host یا پوشه scripts را در کد اجرایی ماژول رد می‌کند.

## نتیجه

مرز بسته‌بندی مستقل و مسیر اجرایی مستقل Quality پیاده‌سازی شده است و manifest به `standalone = true` تغییر کرده است. این وضعیت به معنی سبز بودن تمام تست‌های کل مخزن نیست؛ شکست‌های Host در سایر ماژول‌ها معیار وابستگی بسته Quality نیستند و نباید با تغییر کد Quality پنهان شوند. تأیید نهایی سازگاری Windows و CI روی آخرین commit باید از اجرای workflow استخراج شود.


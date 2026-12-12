# گزارش تکمیل ماژول Quality

**ماژول هدف:** `app/modules/quality`  
**شاخه کاری:** `module/quality-independence`  
**PR:** [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913)  
**شاخه مبنا:** `refactor/independent-module-layout`  
**دامنه:** فقط Quality و تست/CI مختص آن؛ هیچ ماژول دامنه‌ای دیگری تغییر نکرده است.

## مرز استقلال

ماژول Quality به‌عنوان بسته‌ای مستقل تعریف شده است:

- نام توزیع: `portable-answer-quality-primitives`
- نام import: `answer_quality`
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
9. افزودن workflow مستقل Windows برای نصب بسته، اجرای تست‌های خود ماژول از یک کپی خارج از checkout و smoke test از مسیر خارج از مخزن.

## مرز Host و سازگاری قدیمی

`scripts/run_answer_quality_eval.py` یک ورودی orchestration متعلق به لایهٔ Host است که برای سازگاری با pipeline زندهٔ Research و فرآیند human adjudication نگه داشته شده است. این اسکریپت جزو توزیع Quality نیست، از داخل بسته import نمی‌شود و بخشی از dependency graph بسته مستقل نیست. این رابطه، وابستگی معکوس ماژول به Host محسوب نمی‌شود؛ Host می‌تواند از public API ماژول استفاده کند. مصرف‌کنندگان جدید باید از بسته نصب‌پذیر و HTTP contracts استفاده کنند.

## معیارهای پذیرش

| معیار | وضعیت |
|---|---|
| manifest و metadata بسته مستقل | موجود؛ `standalone = true` |
| وابستگی زمان اجرا | فقط standard library |
| wheel و نصب ایزوله | تست خودکار دارد |
| benchmark data در بسته | تست خودکار دارد |
| CLI مستقل | entry point ثبت شده و تست می‌شود |
| HTTP integration contracts | تست adapter دارد |
| Host/import boundary | تست AST و isolated import دارد |
| دیتابیس خصوصی و redacted history | تست repository/database دارد |
| تست مستقل روی Ubuntu | ۵۳ تست موفق روی SHA `269e8bbb700efca415651c8788a96ba9375d78ef` |
| Dependency Audit | موفق روی همان SHA |
| Windows clean install | workflow مستقل اضافه شده؛ اجرای آن هنوز تأیید نشده است |
| تست کامل Host مخزن | خارج از معیار استقلال بسته؛ شکست‌های آن جداگانه پیگیری می‌شود |

## دستورات تست

از مسیر `app/modules/quality`:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

تست بسته‌بندی، نصب را در target ایزوله انجام می‌دهد و سپس با Python isolated mode ماژول را import و اجرا می‌کند. تست architecture هرگونه import مستقیم Host یا پوشه scripts را در کد اجرایی ماژول رد می‌کند.

## وضعیت CI و موارد باز

- job مستقل Quality روی SHA `269e8bbb700efca415651c8788a96ba9375d78ef`: **۵۳ passed**.
- Dependency Audit روی همان SHA: **success**.
- workflow کلی Independent Module Tests شکست خورد، اما job مستقل Quality موفق بود؛ job جداگانه Legacy schema registry Host orchestration خارج از محدوده Quality شکست خورد.
- تست‌های کامل Linux و Windows مخزن نیز به‌علت خطاهای مربوط به Schema Registry، Self Improvement، Storage و Task/Learning شکست خوردند؛ این شکست‌ها به‌تنهایی نشانه نقص بسته Quality نیستند.
- workflow مستقل Windows در commit `0e7e16410865001819fe0a047a74620350324de1` افزوده شده است؛ تا دریافت نتیجه اجرای همان workflow، سازگاری Windows تأییدشده محسوب نمی‌شود.

## نتیجه

مرز بسته‌بندی و اجرای مستقل Quality پیاده‌سازی شده و آزمون مستقل Ubuntu و Dependency Audit موفق‌اند. runner قدیمی یک adapter متعلق به Host است و blocker استقلال بسته نیست. **باقی‌مانده پذیرش این ماژول، اجرای موفق workflow مستقل Windows روی آخرین SHA و بازبینی نهایی آن است.** تا ثبت آن نتیجه، استقلال چندسکویی به‌طور کامل تأیید نمی‌شود و PR #913 نباید صرفاً بر اساس تست Ubuntu ادغام شود.

# گزارش تکمیل ماژول Quality

**ماژول:** `app/modules/quality`  
**PR پیاده‌سازی:** [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913)  
**شاخه:** `module/quality-independence`  
**مقصد:** `refactor/independent-module-layout` (PR فعال #905)  
**محدوده:** فقط Quality؛ هیچ ماژول دیگری تغییر نکرده است.

## دلیل انتخاب

Quality دارای دامنه محدودتر، دیتاست نسخه‌دار فارسی/انگلیسی، runner، API عمومی و دیتابیس خصوصی است؛ بنابراین گزینه مناسبی برای اولین تکمیل عمودی بود.

## تغییرات انجام‌شده

1. اضافه شدن `adapters/http_json.py` با HTTP client مبتنی بر کتابخانه استاندارد Python، timeout محدود و سقف پاسخ ۲ مگابایت.
2. تعریف قراردادهای بیرونی:
   - `quality.answer.v1`: POST با `prompt` و پاسخ `answer`.
   - `quality.audit.v1`: POST با `question` و پاسخ metadata یا JSON null؛ اختیاری.
   - `quality.models.v1`: GET inventory مدل با header نسخه قرارداد.
3. اضافه شدن CLI مستقل `quality-evaluate` و ثبت console entry point در `pyproject.toml`.
4. افزودن adapters به wheel و حفظ benchmark dataset به‌عنوان package data.
5. مستندسازی نصب، اجرا، timeout، حریم خصوصی، قراردادها و مسئولیت endpoint provider در README ماژول.
6. افزودن تست architecture boundary برای جلوگیری از import مستقیم `app` و `scripts` در کد اجرایی ماژول.
7. افزودن تست قرارداد HTTP و تقویت تست نصب ایزوله؛ تست نصب بررسی می‌کند CLI و adapter از بسته نصب‌شده قابل import باشند و هیچ `app` در `sys.modules` بارگذاری نشده باشد.

## مالکیت و وابستگی‌ها

- Runtime dependencies: فقط Python standard library؛ `dependencies=[]`.
- Persistence: SQLite خصوصی با `QUALITY_DB_PATH`، migration checksummed و repository متعلق به Quality.
- External services: فقط HTTP/JSON قراردادمحور؛ ماژول نباید Host، Chat یا Ollama را import کند.
- Audit اختیاری است؛ در نبود endpoint اجرای benchmark ادامه می‌یابد.
- گزارش ذخیره‌شده redacted است و prompt/answer خام از run history حذف می‌شوند.
- lexical diagnostics به‌هیچ‌وجه تأیید factual/semantic یا model-quality score نیست.

## وضعیت پذیرش در زمان ثبت

| معیار | وضعیت |
|---|---|
| ساختار بسته و public API | موجود در شاخه مبنا؛ بررسی تکمیلی در PR |
| CLI و قراردادهای HTTP نسخه‌دار | پیاده‌سازی شد؛ CI در انتظار |
| بسته‌بندی adapters و dataset | پیاده‌سازی شد؛ clean install در CI در انتظار |
| تست boundary و HTTP contract | اضافه شد؛ نتیجه CI در انتظار |
| تست نصب ایزوله بدون Host | تقویت شد؛ نتیجه CI در انتظار |
| دیتابیس و migration اختصاصی | در شاخه مبنا موجود؛ تست‌های قبلی نیازمند اجرای مجدد روی HEAD |
| Windows clean install/package data | موفق؛ PR #967: ۶۲ تست و PR #969: **۶۷ تست موفق** در نصب خارج از checkout؛ [PR #969 Windows run](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49754172246) |
| مسیر legacy runner | باز؛ `scripts/run_answer_quality_eval.py` هنوز Host/Chat/Ollama را import می‌کند |
| `standalone=true` | انجام نشد؛ `false` حفظ شد تا گیت‌ها پاس شوند |

## دستورات نصب و اجرا

از مسیر `app/modules/quality`:

```bash
python -m pip install .
quality-evaluate --help
python -m pytest tests
```

نمونه اجرا:

```bash
quality-evaluate --answer-endpoint http://127.0.0.1:8082/v1/quality/answer --models-endpoint http://127.0.0.1:11434/api/tags --model local-model --redact-answers
```

## گیت نهایی

PR #913 به‌صورت draft ساخته شد و سپس برای اجرای CI آماده بازبینی شد؛ مقصد آن PR #905 است و به `main` اشاره نمی‌کند. در snapshot اولیه، Dependency Audit موفق بود و تست مستقل Quality و تست‌های کامل Linux/Windows در حال اجرا بودند. نتیجه سبز تا مشاهده نتیجه نهایی اعلام نمی‌شود.

پس از موفقیت تست‌های ماژول، بررسی Windows و تعیین تکلیف legacy runner، manifest می‌تواند در تغییر جداگانه به `standalone=true` تغییر کند. تا آن زمان Quality در وضعیت `IN_PROGRESS` می‌ماند و شروع ماژول بعدی متوقف است.


## شواهد CI روی HEAD

- تست مستقل ماژول Quality: **۵۲ passed** روی commit `ce0ab2642b1472d50028f834f6a1a0775b78e906`.
- Dependency Audit: موفق.
- Workflow کلی Independent Module Tests: ناموفق، اما job خود Quality موفق بود؛ job جداگانه `Legacy schema registry Host orchestration` به‌علت دو خطای خارج از محدوده Quality در `tests/test_schema_registry.py` (fingerprintهای Learning و مالکیت جدول Self Improvement) شکست خورد.
- Full-project acceptance به‌دلیل بسته‌نشدن گیت standalone اجرا نشد.
- Windows clean install و اجرای کامل تست‌های مالکیتی Quality: **۶۲ passed** روی PR #967؛ بسته فقط در workspace کپی‌شده خارج از checkout نصب شد و Host/siblingها نصب نشدند.

## تصمیم نهایی فعلی

بسته‌بندی، CLI مستقل، قراردادهای بیرونی و clean-install/test روی Linux و Windows تأیید شده‌اند. استقلال نهایی هنوز تأیید نمی‌شود: اسکریپت orchestration زنده `scripts/run_answer_quality_eval.py` یک Host adapter است و مصرف‌کنندگان Host، قراردادهای عملیاتی و integration باید جداگانه پذیرفته شوند. بنابراین `standalone=false` حفظ می‌شود.


## به‌روزرسانی exact-head — ۲۰۲۶-۱۲-۱۶ پس از PR #967

- PR #967 در `main` ادغام شد: [ci(quality): verify isolated clean install on Windows](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/967).
- Merge commit: `2af6c9ad44449ba700dd4fc0ce76cc1d5f2fbf9d`.
- Workflow جدید فقط پوشه `app/modules/quality` را به workspace موقت خارج از checkout کپی می‌کند، فقط distribution Quality و pytest را نصب می‌کند و تست‌های خود ماژول را اجرا می‌کند.
- نتیجه Windows: **۶۲ passed**؛ [GitHub Actions run](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/49752596366).
- Full Test Suite پروژه و Full Windows test suite هر دو `skipped` ماندند.
- این نتیجه فقط گیت Windows package/install/test را می‌بندد؛ `standalone=false` به‌دلیل گیت‌های Host consumer و operational integration حفظ می‌شود.


## به‌روزرسانی exact-head — PR #969، ۲۰۲۶-۱۲-۱۶

- PR [#969](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/969) با squash در `main` ادغام شد؛ merge commit: `bfc32cacadafb50cc3c2832bfc260b77864031ce`.
- منطق ساخت worksheet داوری انسانی به `application/human_adjudication.py` منتقل شد و CLI قابل‌نصب `quality-adjudicate` به distribution اضافه شد.
- `scripts/create_human_adjudication.py` فقط compatibility wrapper است؛ import مستقیم از `app.answer_quality_dataset` حذف شد.
- تست‌های Quality در Linux: **۶۷ passed**؛ Windows clean-install خارج از checkout: **۶۷ passed**.
- ماتریس تست مستقل ۱۷ ماژول: **۱۷ از ۱۷ موفق**؛ Host composition و schema checks نیز موفق شدند. Module Isolation Audit، CodeQL، Dependency Audit و Browser smoke موفق بودند.
- Full project acceptance suite و Full Windows test suite هر دو `skipped` ماندند.
- `standalone=false` حفظ شد؛ پذیرش Host consumers، process/lifecycle و integration عملیاتی هنوز باقی است.


## پذیرش نهایی — ۲۰۲۶-۱۲-۲۱ / PR #1078

- PR #1078 گیت Host orchestration را اضافه کرد.
- تست Host runner برای scripts/run_answer_quality_eval.py و اتصال‌های Chat/Ollama موفق شد.
- تست clean-install و تمام تست‌های مالکیتی Quality روی Linux و Windows موفق شدند؛ core smoke بدون Host و optional dependencies نیز موفق بود.
- Dependency Audit موفق؛ Full Test Suite عمداً skipped باقی ماند.
- پس از موفقیت این گیت‌ها، app/modules/quality/module.toml به standalone = true تغییر کرد.
- Human adjudication worksheet و Host runner مسئولیت‌های جدا هستند؛ worksheet امتیاز کیفیت محاسبه نمی‌کند و runner فقط orchestration مربوط به Host است.
- Quality مستقل و آماده merge به main است؛ این ادعا به معنی تکمیل integration کل پروژه نیست.

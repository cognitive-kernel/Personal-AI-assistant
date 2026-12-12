# LLM Runtime — گزارش استقلال ماژول

تاریخ ثبت: ۲۰۲۶-۱۲-۰۸

## محدودهٔ بسته

- مسیر مالکیت: `app/modules/llm_runtime/`
- نام بستهٔ نصب: `portable-llm-runtime`
- نام import: `llm_runtime`
- Python: `>=3.10`
- نصب هسته: بدون وابستگی ثالث runtime
- CLI: `portable-llm-runtime`
- API مستقل: `/api/llm/v1`
- پایگاه داده: SQLite اختصاصی با مسیر `LLM_RUNTIME_DB_PATH`
- تاریخچهٔ migration: جدول اختصاصی `module_schema_migrations` با checksum
- قراردادهای بیرونی: Ollama Native API v1 و OpenAI-compatible Chat Completions v1؛ API داخلی ماژول نسخهٔ 1 دارد.

## اجزای منتقل‌شده/تحت مالکیت ماژول

- مدل‌ها، metadata و سیاست انتخاب context window
- clientهای مستقل Ollama و OpenAI-compatible
- اعتبارسنجی URL و transport محدودشدهٔ HTTP
- برآورد حافظه و adapterهای سخت‌افزاری مختص ماژول
- telemetry عددی token/duration بدون ذخیرهٔ prompt یا completion
- برآورد هزینه/انرژی فقط بر پایهٔ profile صریح پیکربندی‌شده
- پایگاه داده، migration، repository و validation اختصاصی
- API، security، CLI، اسکریپت‌های نگهداری و تست‌ها
- وابستگی‌های HTTP، server، hardware و test به‌صورت optional extras اعلام شده‌اند.

## مرز استقلال

- هستهٔ بسته از Host و سایر ماژول‌ها import نمی‌کند.
- تست معماری AST importهای Host و sibling modules را در سورس اجرایی بسته رد می‌کند.
- تست clean install پوشهٔ ماژول را خارج از checkout کپی می‌کند و بدون نصب Host نصب/اجرا می‌کند.
- تست core package نبود FastAPI، Pydantic، Uvicorn و psutil را هنگام نصب پایه بررسی می‌کند.
- persistence مستقل با مسیر قابل تنظیم و task ID صرفاً به‌عنوان external correlation value پیاده‌سازی شده است.
- ارتباط با سرویس‌های provider از adapterهای درون ماژول و قرارداد HTTP انجام می‌شود.

## شواهد تست تأییدشده

Workflow اختصاصی: [LLM Runtime Standalone](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48150297145)

| سیستم‌عامل | تست‌های ماژول | نصب core بدون optional dependencies | نتیجه |
|---|---:|---|---|
| Windows | 100 passed | موفق | موفق |
| Ubuntu Linux | 100 passed | موفق | موفق |

همچنین در ماتریس workflow عمومی استقلال ماژول‌ها، job مربوط به `llm_runtime (isolated)` موفق شد.

## محدودیت‌های پذیرش باقی‌مانده

- `standalone = false` باقی می‌ماند تا گیت‌های Host composition و full-project acceptance سبز شوند.
- Workflow عمومی PR در job مستقل LLM Runtime موفق است؛ همان workflow به‌دلیل شکست جداگانهٔ `Legacy schema registry Host orchestration` ناموفق گزارش شده است. این failure در job ماژول LLM Runtime رخ نداده است.
- Full project acceptance در این اجرا به‌دلیل برقرار نبودن گیت استقلال همهٔ ماژول‌ها skip شده است.
- این تغییرات هنوز merge نشده‌اند و PR شمارهٔ 917 برای بازبینی باز است.

## وضعیت

بستهٔ LLM Runtime از نظر نصب تمیز و تست‌های ایزولهٔ خودش روی Windows و Linux تأیید شده است. این نتیجه به‌تنهایی به معنی سبز بودن کل مخزن یا مجوز تغییر `standalone = true` نیست.

# LLM Runtime — گزارش استقلال ماژول

## محدوده

- مسیر مالکیت: `app/modules/llm_runtime/`
- بستهٔ نصب: `portable-llm-runtime`
- نام import: `llm_runtime`
- Python: `>=3.10`
- نصب پایه: بدون وابستگی runtime ثالث
- API مستقل: `/api/llm/v1`
- پایگاه داده: SQLite اختصاصی با مسیر `LLM_RUNTIME_DB_PATH`
- migration history: جدول اختصاصی با checksum

## مرزهای معماری

- سورس اجرایی ماژول نباید Host یا sibling moduleها را import کند.
- تست AST این مرز را بررسی می‌کند.
- workflow مستقل فقط پوشهٔ ماژول را خارج از checkout کپی می‌کند، نصب و تست می‌کند.
- نصب پایه باید بدون FastAPI، Pydantic، Uvicorn و psutil کار کند.
- Task ID فقط شناسهٔ همبستگی خارجی است و نباید FK به دیتابیس ماژول دیگر داشته باشد.
- ارتباط providerها از طریق adapterهای درون ماژول انجام می‌شود.

## قابلیت‌های تحت مالکیت ماژول

- metadata مدل و انتخاب context window
- clientهای Ollama و OpenAI-compatible
- اعتبارسنجی URL و transport محدودشده
- برآورد حافظه و adapterهای سخت‌افزاری
- telemetry عددی token/duration بدون ذخیره prompt/completion
- برآورد هزینه فقط بر اساس نرخ‌های صریح تنظیم‌شده
- SQLite، migration، repository و validation اختصاصی
- API نسخه‌دار، امنیت، CLI و تست‌ها

## وضعیت پذیرش

`standalone = false` عمداً باقی می‌ماند. سبز بودن تست‌های بستهٔ مستقل به‌تنهایی استقلال عملیاتی، Host composition، crash recovery یا پذیرش کامل پروژه را اثبات نمی‌کند. فعال‌سازی این flag فقط پس از موفقیت همهٔ گیت‌های CI و تست عملیاتی مجاز است.

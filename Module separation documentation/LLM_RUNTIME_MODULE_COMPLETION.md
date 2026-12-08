# گزارش تفکیک و استقلال ماژول LLM Runtime

## وضعیت فعلی

- Module: `app/modules/llm_runtime`
- Branch: `module/llm-runtime-independence`
- PR: [#917](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/917)
- Base: `refactor/independent-module-layout`
- Distribution: `portable-llm-runtime`
- Import package: `llm_runtime`
- CLI/server command: `portable-llm-runtime`
- Python: `>=3.10`
- Core runtime dependencies: none
- Optional extras: `hardware`, `http`, `server`, `test`
- API contract: `/api/llm/v1`, version 1
- Private database: SQLite schema version 1; table `model_usage_events`
- وضعیت پذیرش: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`
- `standalone=false` تا تکمیل بازبینی consumerها و integration gates

## مرز مسئولیت

LLM Runtime مالک این قابلیت‌هاست:
- اتصال محدود و امن به Ollama و OpenAI-compatible HTTPS providers.
- انتخاب context window و ارزیابی سازگاری مدل با ابزارها.
- تخمین حافظه مدل و بودجه RAM/VRAM.
- resource guard و hardware telemetry داخلی.
- ثبت numeric usage telemetry بدون ذخیره prompt/completion text.
- تخمین cost/energy فقط بر اساس profileهای صریح administrator.
- API نسخه‌دار برای health، model inventory/details، chat، embeddings و runtime diagnostics.
- SQLite اختصاصی، migration checksums و export نسخه‌دار usage events.

تنظیمات از طریق snapshot ساده داده یا environment variables دریافت می‌شوند؛ module هیچ callback یا import از Host دریافت نمی‌کند. Ollama و OpenAI-compatible services از طریق HTTP مصرف می‌شوند. اتصال به task ID فقط correlation ID خارجی است و foreign key یا join به دیتابیس Task Runtime/Learning وجود ندارد.

## وابستگی‌ها و نصب

- Core runtime فقط Python standard library است.
- `psutil` در extra اختیاری `hardware` است؛ بدون آن health و inventory در دسترس می‌مانند و inference بدون resource telemetry لازم fail-closed می‌شود.
- extra `http` برای HTTP API و تست قراردادهای FastAPI استفاده می‌شود.
- extra `server` شامل FastAPI، Pydantic، Uvicorn و psutil برای اجرای سرویس است.
- extra `test` وابستگی‌های تست ماژول را نصب می‌کند.
- command مستقل `portable-llm-runtime` فقط با extra `server` اجرا می‌شود.
- binding پیش‌فرض روی `127.0.0.1:8014` است؛ remote binding فقط با `LLM_RUNTIME_ALLOW_REMOTE=1` و token حداقل ۳۲ کاراکتری در `LLM_RUNTIME_API_TOKEN` مجاز است.

## تغییرات انجام‌شده

- اصلاح test import مربوط به migration fragment قدیمی از Host path به public package.
- افزودن AST architecture test برای منع import از Host و sibling modules.
- روشن‌کردن اختیاری‌بودن psutil در manifest.
- افزودن HTTP extra مطابق قرارداد shared isolated module test runner.
- تقویت clean-install test با بررسی نبود import از `app` و نبود FastAPI/Pydantic/Uvicorn/psutil در core.
- تقویت test برای server extra و console entrypoint.
- افزودن dedicated clean-copy CI برای Linux و Windows.
- حفظ compatibility shims و Host adapters خارج از بسته مستقل.

## Legacy migration compatibility

فایل `api/learning_legacy_schema.py` فقط یک migration fragment برای انتقال backward-compatible از schema مشترک قدیمی Learning است. Runtime مستقل LLM Runtime از این schema مشترک استفاده نمی‌کند و این fragment در startup دیتابیس خصوصی اجرا نمی‌شود؛ Host composition آن را برای upgrade دیتابیس قدیمی اعمال می‌کند. این مورد باید در integration review به‌عنوان migration compatibility surface باقی بماند، نه dependency اجرایی LLM Runtime.

## شواهد تست

- Dedicated workflow: [LLM Runtime Standalone run #48118556849](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556849)
- Linux: **100 passed**؛ core clean-install smoke test موفق.
- Windows: **100 passed**؛ core clean-install smoke test موفق.
- در هر دو سیستم‌عامل package خارج از checkout و بدون optional dependencies نصب و import شده است؛ import از `app` انجام نشده است.
- Dedicated workflow شامل تست نصب server extra و بررسی API factory/console entrypoint است.
- Independent Module Tests: job `llm_runtime (isolated)` موفق با **100 passed** در [run #48118556821](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556821).
- Dependency Audit موفق در [run #48118556750](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556750).
- در همان Independent Module Tests، job جداگانه Legacy schema registry Host orchestration شکست خورده است: 40 fingerprint یکتای Learning در برابر انتظار 38، و باقی‌ماندن جدول `self_improvement_proposals` در schema Learning. این خطاها خارج از job مستقل LLM Runtime هستند.
- Full-project acceptance suite به علت شکست gate جداگانه Legacy schema registry اجرا نشده است.

## موارد باقی‌مانده

- [ ] بازبینی consumerهای واقعی Host و compatibility adapters، به‌ویژه `app.ollama` و `app.usage_metrics`.
- [ ] تأیید تمام consumerها که از public API یا HTTP contract استفاده می‌کنند و به private implementation وابسته نیستند.
- [ ] بازبینی migration fragment قدیمی Learning و ترتیب اجرای آن در Host.
- [ ] بررسی امنیت API remote و provider transport در integration واقعی.
- [ ] full-project integration suite پس از رفع blockerهای Learning schema registry.
- [ ] local Windows validation.
- [ ] بازبینی نهایی diff و PR.
- [ ] فقط پس از تکمیل معیارها، تصمیم درباره تغییر `standalone=false`.

## محدودیت ادعا

تست‌های مستقل Linux/Windows ثابت می‌کنند package بدون Host قابل نصب، import و تست است. این شواهد به‌تنهایی سازگاری تمام consumerهای Host یا پذیرش نهایی integration کل برنامه را اثبات نمی‌کند.

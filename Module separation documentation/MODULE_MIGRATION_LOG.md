# گزارش مهاجرت و تصمیم‌های تفکیک ماژول‌ها

## هدف
ثبت پیوسته تغییرات معماری و اجرایی از مرحله ممیزی PRها تا پایان استقلال ماژول‌ها. این فایل باید هم‌زمان با هر تغییر به‌روزرسانی شود.

## قواعد ثبت
هر رویداد باید شامل تاریخ، PR/ماژول، شرح اقدام، دلیل، فایل‌ها و commitها، تست اجراشده، نتیجه، وضعیت مشکل و گام بعدی باشد. پیشنهادها و اقدامات انجام‌شده از یکدیگر تفکیک شوند.

## Baseline اولیه بر اساس بررسی‌های قبلی

> این موارد خلاصه بررسی‌های قبلی گفتگو هستند و باید با وضعیت فعلی شاخه و commitها تطبیق داده شوند؛ آن‌ها را بدون بازبینی به‌عنوان وضعیت جاری مخزن در نظر نگیرید.

- در بررسی قبلی گزارش شد هر ۱۷ ماژول دارای `module.toml`، `pyproject.toml` و پوشه تست هستند؛ این موضوع به‌تنهایی استقلال را اثبات نمی‌کند.
- در همان بررسی، `standalone=false` برای همه ۱۷ ماژول گزارش شد.
- بسته توزیع ماژول `autonomous-engineering` برابر `portable-autonomous-engineering-primitives` و نام import آن `engineering_module` گزارش شده بود.
- نصب editable این ماژول در محیط محلی انجام شده بود.
- تست‌های انتخابی و سپس مجموعه تست‌های `autonomous-engineering` در اجرای گزارش‌شده پاس شده بودند؛ چند تست skip شده نیز وجود داشت.
- هشدارهای setuptools درباره package data مسیرهای `engineering_module.assets.ui` و `engineering_module.scripts.windows.bin` گزارش شده بود؛ باید بررسی و اصلاح یا مستند شوند.
- مستندات آن ماژول باقی‌ماندن orchestration سطح بالا، اتصال GitHub/Codex، بخشی از عملیات Ollama و Host lifecycle wiring را به‌عنوان کارهای انتقال‌نیافته به module-owned ports معرفی می‌کردند.

## گزارش اقدامات

| تاریخ | PR/ماژول | اقدام انجام‌شده | فایل/commit/شاهد | تست و نتیجه | موارد باز و گام بعدی |
|---|---|---|---|---|---|
| 2026-12-08 | `autonomous-engineering` | نصب editable و اجرای تست‌های انتخابی و کل تست‌ها طبق گزارش محلی | SHA و لینک CI باید ثبت شود | تست‌ها پاس؛ تعدادی skip گزارش شده | رفع هشدار package-data، تکمیل ports و تکرار clean install |

## تصمیم‌های معماری باز

- [ ] تعیین public API و سیاست versioning هر ماژول
- [ ] تعیین مالک قراردادهای مشترک
- [ ] تعیین policy برای runtime dependencies و extras
- [ ] تعیین الگوی پیکربندی و مدیریت secrets
- [ ] تعیین الگوی logging، telemetry و error handling
- [ ] تعیین lifecycle، startup و shutdown مستقل
- [ ] تعیین قرارداد persistence، migrations و ownership داده
- [ ] تعیین policy امنیتی sandbox و دسترسی به منابع
- [ ] تعیین سازگاری سیستم‌عامل و نسخه‌های Python پشتیبانی‌شده

## الگوی ثبت رویداد جدید

### YYYY-MM-DD — نام ماژول یا PR

- وضعیت: `PROPOSED` / `IN_PROGRESS` / `BLOCKED` / `DONE`
- هدف و شرح تغییر:
- دلیل فنی/معماری:
- فایل‌های تغییرکرده:
- branch و commit:
- PR مرتبط:
- تست‌ها و نتیجه:
- شواهد (CI، log یا لینک):
- مشکلات باز:
- گام بعدی:
- معیار خروج از این مرحله:

### 2026-12-08 — Quality / PR #913

- وضعیت: `MODULE_TESTS_PASS / FINAL_INTEGRATION_PENDING`
- شاخه: `module/quality-independence`؛ مقصد PR: `refactor/independent-module-layout`.
- تغییرات: HTTP/JSON adapters و قراردادهای `quality.answer.v1`، `quality.audit.v1` و `quality.models.v1`؛ CLI مستقل `quality-evaluate`؛ ثبت package entry point و adapters؛ تست‌های boundary، HTTP و isolated install.
- مستندات: [گزارش تکمیل Quality](QUALITY_MODULE_COMPLETION.md) و PR [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913).
- شواهد: تست مستقل Windows روی commit `13721509e23f74de01c2ec2aad579bc6a839a4d4` موفق؛ تست مستقل Linux با 53 passed؛ Dependency Audit موفق.
- تصمیم runner قدیمی: `scripts/run_answer_quality_eval.py` به‌عنوان Host compatibility/orchestration adapter خارج از distribution باقی می‌ماند؛ بسته Quality به آن وابسته نیست.
- موارد باز: بازبینی نهایی PR و integration gateهای کل پروژه. شکست‌های full-project قبلی در Host/ماژول‌های دیگر مشاهده شده‌اند و به‌عنوان شکست تست مستقل Quality ثبت نمی‌شوند.

### 2026-12-08 — Storage / PR #914

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / INTEGRATION_PENDING`
- شاخه: `module/storage-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت گزارش: `cea0e84604a603ba0b7dd951a5d9cf9726eb8a44`.
- Distribution: `portable-storage-primitives`؛ import: `storage`؛ CLI اختیاری: `portable-storage`.
- تغییرات: همسان‌سازی نام package در manifest و pyproject؛ حذف dependency اجباری OpenTelemetry استفاده‌نشده؛ نگه‌داشتن فقط test-client در `requirements.txt` و قرار دادن FastAPI/Pydantic/Uvicorn در extras؛ افزودن AST import-boundary test؛ الزام scheduler به manifest v3 با چهار role و metadata معتبر؛ افزودن Linux/Windows clean-copy workflow و core smoke test؛ هم‌ترازکردن Host scheduler regression fixtures با قرارداد v3.
- commitهای مهم: `25341cb525d808b8418034e41b0092dbca762f53` (metadata)، `2c9e67c31378d807326dd4fdca9a34577d601e05` (scheduler v3 validation)، `c0e832f11965618e719529366dcfa18967889890` (regression tests)، `df9e60fa06ecaf3e8eb8b5f9d037ada9e586cbcb` (Host fixtures)، `49b80c64f27dfac9654d40464a840895c67e7a8b` (requirements cleanup)، `cea0e84604a603ba0b7dd951a5d9cf9726eb8a44` (completion report).
- شواهد: [Storage Standalone run #48112964479](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48112964479)؛ Linux **31 passed** و core smoke موفق؛ Windows **31 passed** و core smoke موفق. [Independent Module Tests run #48112979946](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48112979946)؛ job مربوط به Storage موفق و **31 passed**.
- موارد باز: بازبینی diff؛ بررسی consumerهای فعلی و سازگاری؛ integration tests برای backup/restore و migrations؛ full-project integration؛ local Windows validation؛ تعیین نهایی standalone.
- گام بعدی: تکمیل بازبینی Storage و سپس انتخاب `task-runtime` طبق ترتیب پایه‌ها، با استخراج dependency graph واقعی پیش از تغییر.



### 2026-12-08 — Storage CI follow-up

- Storage isolated job در Independent Module Tests نیز موفق شد: **31 passed**.
- همان workflow یک job مستقل برای Legacy schema registry Host orchestration دارد که شکست خورد؛ دو assertion گزارش‌شده مربوط به migration fingerprints در Learning (40 مقدار یکتا در برابر انتظار 38) و باقی‌ماندن جدول `self_improvement_proposals` در schema Learning است.
- این دو شکست در مسیر Host/Schema Registry هستند؛ job خود Storage در همان اجرای CI موفق است و این خطاها به‌عنوان نقص Storage ثبت نمی‌شوند.
- تست کامل پروژه در زمان ثبت این یادداشت هنوز در حال اجرا بود؛ نتیجه نهایی آن جداگانه ثبت خواهد شد.


### 2026-12-08 — Task Runtime / PR #915

- وضعیت: `PACKAGE_BOUNDARY_PASS / HOST_INTEGRATION_PENDING`
- شاخه: `module/task-runtime-independence`؛ base: `refactor/independent-module-layout`.
- Distribution: `portable-task-runtime-contracts`؛ import: `task_runtime`؛ CLI: `task-runtime` و `python -m task_runtime`.
- تغییرات: افزودن console script؛ نگه‌داشتن FastAPI/Uvicorn در HTTP extra؛ test-client تنها dependency در `requirements.txt`؛ AST boundary test؛ تقویت clean-install test با `--no-deps` و `-I -S)؛ clean-copy CI اختصاصی Linux و Windows.
- شواهد اولیه روی commit `9f659dbfc6785e7cc1fbbe62b0555862bedb8c5d`: [Task Runtime Standalone run #48114659627](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48114659627)؛ Linux **62 passed** و core smoke موفق؛ Windows **62 passed** و core smoke موفق.
- موانع integration: Host هنوز Learning job/curriculum/review/sandbox-review، Knowledge validation، Learning knowledge-graph review و factual claim verification را با callable handlers اجرا می‌کند؛ Learning maintenance و sandbox cleanup نیز callbackهای Host هستند. این task handlers باید در ماژول مالک به endpointهای نسخه‌دار منتقل شوند.
- تصمیم: `standalone=false` باقی می‌ماند؛ Task Runtime package به‌تنهایی مستقل است، اما تمام task families برنامه هنوز از Host جدا نشده‌اند.
- PR [#915](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/915) باز و draft است؛ merge به `main` انجام نشده.


### 2026-12-08 — Platform Adapters / PR #916

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`.
- شاخه: `module/platform-adapters-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit کد/CI در این ثبت: `9733c35c1b9f122783bff07492cdd8577f3050cd`.
- Distribution: `portable-platform-adapters`؛ import: `platform_module`؛ CLI: `platform-adapters` و `python -m platform_module`.
- تغییرات: افزودن CLI تشخیصی JSON با contract `platform-adapters.diagnostics.v1`؛ افزودن schema_version=0 برای پایگاه داده بدون domain table؛ اختیاری‌کردن psutil در metrics extra؛ test extra؛ اصلاح test import از `app.modules...` به public package؛ AST boundary test؛ dedicated Linux/Windows clean-copy workflow و core smoke test.
- شواهد: [Platform Adapters Standalone run #48116488488](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488488)؛ Linux **62 passed** و Windows **62 passed**؛ در هر دو سیستم core clean-install و CLI entrypoint موفق.
- Independent Module Tests: job `platform_adapters (isolated)` موفق با **62 passed** در [run #48116488247](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488247).
- Dependency Audit موفق در [run #48116488412](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48116488412).
- شکست job جداگانه Legacy schema registry مربوط به Learning migration fingerprint و ownership جدول Self Improvement است؛ به‌عنوان نقص Platform Adapters ثبت نمی‌شود.
- موارد باز: بازبینی consumerهای `app.hardware` و compatibility aliases؛ اطمینان از عدم coupling با LLM Runtime؛ تست عملی PowerShell در Windows؛ full-project integration؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل Platform Adapters](PLATFORM_ADAPTERS_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند تا موارد integration/consumer review تکمیل شوند. PR #916 باز و draft است؛ merge به `main` انجام نشده.


### 2026-12-08 — LLM Runtime / PR #917

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`.
- شاخه: `module/llm-runtime-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت‌شده: `94e7c13a21cf26330d267f8d0c7fd97191c949fc`.
- Distribution: `portable-llm-runtime`؛ import: `llm_runtime`؛ server command: `portable-llm-runtime`.
- تغییرات: اصلاح test-only legacy schema import؛ AST boundary test؛ optional dependency metadata برای psutil؛ افزودن HTTP extra مطابق shared module test runner؛ clean-install smoke test برای نبود Host/optional packages؛ بررسی server extra و console entrypoint؛ dedicated Linux/Windows workflow.
- شواهد: [LLM Runtime Standalone run #48118556849](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556849)؛ Linux **100 passed** و Windows **100 passed**؛ core clean-install smoke test در هر دو موفق.
- Independent Module Tests: job `llm_runtime (isolated)` موفق با **100 passed** در [run #48118556821](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556821).
- Dependency Audit موفق در [run #48118556750](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48118556750).
- Migration compatibility: `api/learning_legacy_schema.py` فقط fragment نسخه‌دار برای Host upgrade از schema مشترک قدیمی Learning است؛ runtime مستقل LLM Runtime از آن استفاده نمی‌کند.
- شکست job جداگانه Legacy schema registry مربوط به Learning است: 40 fingerprint یکتا در برابر انتظار 38 و باقی‌ماندن جدول `self_improvement_proposals` در Learning schema. این شکست به job مستقل LLM Runtime مربوط نیست.
- موارد باز: بازبینی consumerهای `app.ollama` و `app.usage_metrics`؛ migration fragment قدیمی؛ remote API security/provider integration؛ full-project integration پس از رفع Learning schema؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل LLM Runtime](LLM_RUNTIME_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند. PR #917 باز و draft است؛ merge به `main` انجام نشده.


### 2026-12-08 — Sandbox / PR #918

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / REAL_DOCKER_PASS / HOST_INTEGRATION_REVIEW_PENDING`.
- شاخه: `module/sandbox-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت‌شده: `329697ff9225acd0903e4508e76849602a9ecddb`.
- Distribution: `portable-sandbox-runner`؛ import: `sandbox_runner`؛ server command: `sandbox-server`.
- تغییرات: حذف mandatory FastAPI/Pydantic/OpenTelemetry؛ تعریف HTTP/server/test extras؛ اصلاح Host-only test imports؛ افزودن AST boundary test؛ standalone FastAPI app factory و loopback-only server؛ core/http/server packaging tests؛ dedicated Linux/Windows clean-copy workflow.
- شواهد: [Sandbox Standalone run #48120908075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120908075)؛ Linux **65 passed** و Windows **65 passed**؛ core clean-install smoke test در هر دو موفق.
- Independent Module Tests: job `sandbox (isolated)` موفق با **65 passed** در [run #48120907969](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120907969).
- Real Docker integration CI موفق با digest-pinned official Python image در [run #48120907989](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120907989).
- Dependency Audit موفق در [run #48120908003](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48120908003).
- Migration compatibility: `api/legacy_schema.py` فقط fragment برای Host upgrade از Settings DB قدیمی است؛ runtime Sandbox آن را اجرا نمی‌کند.
- شکست job جداگانه Legacy schema registry مربوط به Learning migration fingerprint و ownership جدول Self Improvement است؛ به‌عنوان نقص Sandbox ثبت نمی‌شود.
- موارد باز: بازبینی consumerها؛ Task Runtime HTTP contract و lease/checkpoint؛ Settings consent migration؛ full-project integration؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل Sandbox](SANDBOX_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند. PR #918 باز و draft است؛ merge به `main` انجام نشده.

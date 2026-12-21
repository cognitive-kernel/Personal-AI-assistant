### 2026-12-08 — Knowledge / PR #921

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`.
- شاخه: `module/knowledge-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت‌شده: `1f52e03093907acc1f78426823b211a0980bd2ec`.
- Distribution: `portable-knowledge-primitives`؛ import: `knowledge`.
- تغییرات: حذف FastAPI/Pydantic/OpenTelemetry از mandatory core؛ optional HTTP/test extras؛ تکمیل package-dir mapping برای api و تمام لایه‌ها؛ اصلاح Host-only test imports؛ AST boundary test؛ core/http packaging tests؛ package-data benchmark assets.
- شواهد: [Knowledge Standalone run #48125787143](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787143)؛ Linux **95 passed** و Windows **95 passed**؛ core clean-install smoke test در هر دو موفق؛ acceptance benchmark **10/10**.
- Independent Module Tests: job `knowledge (isolated)` موفق در [run #48125787218](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787218).
- Dependency Audit موفق در [run #48125787081](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48125787081).
- شکست job جداگانه Legacy schema registry مربوط به Learning migration fingerprint و ownership جدول Self Improvement است؛ به‌عنوان نقص Knowledge isolated job ثبت نمی‌شود.
- موارد باز: legacy Learning factual-data transfer/rollback؛ Host task ownership cutover؛ Sandbox/Task Runtime ports؛ Learning reviewer HTTP contract؛ source-index DNS-pinned HTTPS/freshness؛ full-project integration؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل Knowledge](KNOWLEDGE_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند. PR #921 باز و draft است؛ merge به `main` انجام نشده.


### 2026-12-08 — Learning / PR #922

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_LEGACY_SCHEMA_GATE_BLOCKED`.
- شاخه: `module/learning-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت‌شده: `4b40c616c418623409e1860afccfa812693e02e1`.
- Distribution: `portable-learning`؛ import: `learning_module`.
- تغییرات: حذف FastAPI/Pydantic/OpenTelemetry از mandatory core؛ optional HTTP/test extras؛ اصلاح package-data و package-dir؛ اصلاح test-only Host imports در API، schema، legacy transfer، browser، candidate و task tests؛ اصلاح generated artifact CLI به public package command؛ AST boundary test؛ core/http packaging tests.
- شواهد: [Learning Standalone run #48128038723](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038723)؛ Linux **282 passed** و Windows **282 passed**؛ core clean-install smoke test در هر دو موفق.
- Independent Module Tests: job `learning (isolated)` موفق و Learning Host composition/review integration نیز موفق در [run #48128039261](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128039261).
- Dependency Audit موفق در [run #48128038721](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48128038721).
- Host legacy schema blocker: canonical fingerprint assertion مشاهده **40** مقدار یکتا در برابر انتظار **38**؛ همچنین `self_improvement_proposals` هنوز در Learning legacy schema است. انتقال و حذف این جدول باید با Self Improvement ownership migration انجام شود. Full project acceptance suite به علت این gate skip شده است.
- موارد باز: schema fingerprint baseline؛ Self Improvement legacy transfer/drop؛ Learning factual-data transfer/rollback؛ Host task ownership cutover؛ injected Sandbox/Task Runtime ports؛ Learning reviewer HTTP contract؛ full-project integration؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل Learning](LEARNING_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند. PR #922 باز و draft است؛ merge به `main` انجام نشده.


### 2026-12-09 — AI Learning

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / REPOSITORY_LEGACY_SCHEMA_GATE_BLOCKED`.
- شاخه: `module/ai-learning-independence`؛ base: `refactor/independent-module-layout`.
- Distribution: `portable-ai-learning`؛ import: `ai_learning`؛ schema: v7.
- تغییرات: core با `dependencies=[]`؛ extras مجزای http/server/test/browser/web؛ package-dir صریح برای تمام لایه‌ها؛ CLI entrypoint؛ package-data برای dashboard و browser extension؛ AST architecture boundary test؛ packaging tests برای core/http/server؛ README استقلال و پیکربندی مستقل.
- Dedicated workflow: [run #48220462690](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462690)؛ Linux **225 passed** و Windows **225 passed**؛ core clean-install smoke test در هر دو موفق.
- Independent Module Tests: `ai_learning (isolated)` موفق در [run #48220462696](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462696).
- Dependency Audit: موفق در [run #48220462627](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48220462627).
- کل مخزن هنوز سبز نیست: Legacy schema registry Host orchestration در run #48220462696 شکست خورده و full-project acceptance skip شده؛ general test run #48220462762 نیز روی Linux/Windows شکست دارد. این‌ها از dedicated module tests تفکیک می‌شوند.
- موارد باز: بررسی Host composition/route registration؛ Ollama HTTP و pinned network contracts؛ API security؛ migration upgrade/rollback؛ browser subprocess lifecycle؛ رفع legacy schema gate؛ full-project acceptance؛ final diff review و local Windows validation.
- مستندات: [گزارش تکمیل AI Learning](AI_LEARNING_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند؛ هیچ merge به `main` انجام نشده.


### انتخاب ماژول بعدی — Experience

- شرط انتخاب برقرار شد: AI Learning در dedicated workflow، Linux و Windows هرکدام **225 passed** و core clean-install smoke test موفق داشته‌اند.
- ماژول انتخاب‌شده: `experience`؛ شاخه جدید `module/experience-independence` از `refactor/independent-module-layout` ایجاد شد.
- دلیل اولویت: ماژول شامل domain/application/infrastructure/api، پایگاه داده خصوصی schema v7، UI، API و چند peer integration نسخه‌دار است؛ بنابراین برای بررسی استقلال و مرزهای ارتباط بین‌ماژولی گزینه مناسب بعدی است.
- ریسک اولیه قابل بررسی: `module.toml` فعلی FastAPI/Pydantic/Uvicorn/httpx2 را در `external` اجباری اعلام می‌کند، در حالی که README می‌گوید peerها با HTTP قراردادمحور و قابل غیرفعال‌سازی هستند. ابتدا dependency و import graph، packaging و تست‌های موجود ممیزی می‌شوند؛ هیچ فرضی درباره مستقل بودن کامل بر اساس README پذیرفته نیست.
- کار بعدی: package install/core extras، Host/sibling import boundary، migration ownership، peer HTTP contracts، Sandbox/Docker isolation، Linux/Windows clean-copy workflow و Host composition.
- قاعده: تا تکمیل تست مستقل Linux و Windows و ثبت شواهد، ماژول بعدی انتخاب نمی‌شود.


### 2026-12-09 — Experience CI checkpoint

- وضعیت: `LINUX_ISOLATED_PASS / WINDOWS_ISOLATED_TEST_FAILURE`.
- شاخه: `module/experience-independence`؛ base: `refactor/independent-module-layout`.
- Commit آزمایش‌شده: `cc2021d67f39f66a00e614e96223dc3fb59e0254`.
- شواهد: [Experience Standalone run #48234831075](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48234831075).
- Linux job: تمام مراحل موفق؛ شامل اجرای تست‌های Experience و core clean-install smoke test.
- Windows job: **63 passed, 1 failed**؛ نصب test extras موفق؛ شکست در `tests/test_runtime_clients.py::test_experience_docker_runner_uses_hardened_flags_and_current_consent`.
- علت: mock تست در Windows هنگام اجرای `subprocess.Popen` به `WinError 193` منتهی شده و runner آن را به `SandboxUnavailable` تبدیل کرده است. باید قرارداد mock و invocation تست برای Windows اصلاح و سپس همان workflow مجدداً اجرا شود.
- core smoke test ویندوز به دلیل fail شدن مرحله تست اجرا نشده است؛ بنابراین نتیجه clean-install ویندوز هنوز تأیید نشده.
- اقدام بعدی: اصلاح فقط همین تست/مسیر مرتبط پس از بازبینی کد و اجرای مجدد Linux/Windows.
- تصمیم: Experience هنوز gate را پاس نکرده؛ ماژول بعدی انتخاب نمی‌شود. `standalone=false) و عدم merge به `main` پابرجاست.


### 2026-12-09 — Experience Windows test correction

- علت شکست قبلی Windows در run #48234831075 بررسی شد: تست Docker runner یک فایل POSIX shebang را مستقیماً با `subprocess.Popen` اجرا می‌کرد؛ Windows خطای `WinError 193` می‌داد.
- تست اصلاح شد تا `Popen` را با fake process جایگزین کند و همچنان آرگومان‌های امنیتی Docker را اعتبارسنجی کند؛ production sandbox implementation دست‌نخورده ماند.
- Commit: `12a0d2fbe27579fe48793f1604e5e9f76e348fa7`.
- اجرای مجدد dedicated workflow: [run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857).
- وضعیت هنگام ثبت: هر دو job Linux و Windows در حال اجرا؛ هنوز هیچ نتیجه موفقیت نهایی ثبت نشده است.
- قاعده انتخاب ماژول بعدی بدون تغییر است: هر دو job باید کامل و سبز شوند.


### 2026-12-09 — Experience isolated test gate passed

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_ACCEPTANCE_PENDING`.
- Branch: `module/experience-independence`; tested commit: `12a0d2fbe27579fe48793f1604e5e9f76e348fa7`.
- Dedicated workflow: [run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857).
- Linux: **64 passed** و core clean-install smoke test موفق.
- Windows: **64 passed** و core clean-install smoke test موفق.
- Windows-safe mock اصلاح‌شده، تست Docker flags را بدون اجرای POSIX executable بررسی می‌کند.
- تصمیم: شرط انتخاب ماژول بعدی (تست مستقل Linux و Windows) برقرار شد.
- موارد باز Experience: Host composition، schema migration/rollback، peer HTTP contracts، Sandbox/Docker integration واقعی، full-project acceptance و local Windows validation.
- `standalone=false` باقی می‌ماند؛ PR/branch merge نشده و `main` تغییر نکرده.


### 2026-12-09 — انتخاب ماژول بعدی: Research

- شرط انتخاب برقرار شد: Experience در [run #48248876857](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48248876857) در Linux و Windows هرکدام **64 passed** و core clean-install smoke test موفق داشت.
- ماژول بعدی: `research`.
- شاخه کاری: `module/research-independence`؛ base: `refactor/independent-module-layout`.
- ممیزی اولیه: README core را standard-library-only معرفی می‌کند، اما `pyproject.toml` هنوز FastAPI، Pydantic و OpenTelemetry را اجباری کرده است. همچنین peer contracts نسخه‌دار با Knowledge، Chat، Experience، Ollama و Task Runtime و مسیرهای امنیتی SSRF/DNS-pinning باید در کد واقعی بررسی شوند.
- هدف: portable package با core بدون third-party dependencies، extras اختیاری، import boundary tests، private SQLite migration ownership، HTTP peer contracts، امنیت source acquisition و clean-copy Linux/Windows workflow.
- مستند انتخاب و برنامه: `RESEARCH_MODULE_STATUS.md`.
- وضعیت: فقط branch ایجاد شده و هنوز سورس Research تغییر نکرده است.
- قاعده: تا موفقیت تست مستقل Linux و Windows، ماژول دیگری انتخاب نمی‌شود؛ `standalone=false) و عدم merge به `main` پابرجاست.


### 2026-12-09 — Research initial implementation checkpoint

- Branch: `module/research-independence`; base: `refactor/independent-module-layout`.
- Core package dependencies set to empty; HTTP/server/observability/test dependencies moved to optional extras.
- README and requirements guide updated; package mapping corrected to valid TOML.
- Packaging tests now probe dependency-free core with `python -I -S`, private SQLite plan history and optional HTTP imports.
- AST architecture test added for Host/sibling import boundaries.
- Dedicated clean-copy Linux/Windows workflow added and smoke probes corrected to use Research public APIs and actual migration table.
- CI: [run #48249873741](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48249873741), pending at documentation time.
- Research remains in progress; no Linux/Windows pass is claimed yet.


### 2026-12-21 — اصلاح وضعیت گزارش قدیمی Host legacy schema registry

گزارش‌های تاریخی این دفتر دربارهٔ «۴۰ fingerprint در برابر ۳۸» و باقی‌ماندن جدول‌های `self_improvement_proposals`/`self_improvement_events` نباید به‌عنوان blocker جاری استفاده شوند. وضعیت کد فعلی در `main`:
- `tests/test_schema_registry.py` چهل fingerprint متمایز برای migrationهای Learning نسخهٔ ۱ تا ۴۰ را assert می‌کند.
- `app/host/schema_registry.py` مسیر پذیرش fingerprint نسخهٔ ۵۹ پس از Self Improvement cutover را تعریف می‌کند.
- `app/modules/self_improvement/infrastructure/repository.py` تابع حذف جدول‌های legacy متعلق به Self Improvement را ارائه می‌دهد.
- این شواهد کد و fixture هستند؛ جایگزین اجرای تست هدفمند Host schema registry روی SHA جاری و بررسی rollback روی دیتابیس disposable نیستند.

Full Test Suite همچنان تا استقلال و ادغام هر ۱۷ ماژول در `main` اجرا نمی‌شود.


## ۲۰۲۶-۱۲-۲۱ — Platform Adapters

- PR #1075 پذیرش عملیاتی ماژول را تکمیل کرد: تست مستقل Linux/Windows، نصب clean خارج از Host، CLI، PowerShell واقعی Windows و compatibility aliasهای Host.
- پس از موفقیت این گیت‌ها، manifest ماژول به `standalone = true` تغییر یافت.
- این وضعیت فقط برای Platform Adapters است؛ Full Test Suite همچنان تا استقلال و ادغام ۱۷/۱۷ اجرا نمی‌شود.


### 2026-12-21 — Cloud Quota / PR #1076

- پذیرش مستقل Linux/Windows، clean install بدون Host، Host compatibility facades، route/consent contracts و legacy database migration موفق شد.
- پس از موفقیت تست‌های دامنه تغییر، manifest به `standalone = true` تغییر یافت.
- Full Test Suite تا استقلال و ادغام همه ۱۷ ماژول deferred باقی می‌ماند.


### 2026-12-21 — Cloud Resources / PR #1077

- پذیرش مستقل Linux/Windows، Host composition، discovery lifecycle، Task Runtime lease/checkpoint، Research/Cloud Quota peer contracts، route contracts و migration tests موفق شد.
- پس از موفقیت تست‌های دامنه تغییر، manifest به `standalone = true` تغییر یافت.
- Full Test Suite تا استقلال و ادغام همه ۱۷ ماژول deferred باقی می‌ماند.


### 2026-12-21 — Quality / PR #1078

- Host answer-quality runner و Chat/Ollama adapter tests موفق شدند.
- Clean install و تست‌های مالکیتی Quality روی Linux و Windows و core smoke بدون Host/optional dependencies موفق شدند.
- پس از موفقیت گیت‌ها، manifest به standalone = true تغییر یافت.
- Full Test Suite همچنان تا استقلال و ادغام همه ۱۷ ماژول deferred است.


### 2026-12-21 — Experience / PR #1079

- Host routes/lifecycle, Task Runtime lease/checkpoint, Research, Learning relationship, Sandbox consent/harness, feedback and UI integration tests passed.
- Linux/Windows clean install, package tests and schema v7 core smoke passed.
- After acceptance, manifest was set to standalone = true.
- Full Test Suite remains deferred until all 17 modules are independent and merged.


### 2026-12-21 — Sandbox / PR #1080

- Host Sandbox routes, task ownership, Learning practical and Experience consumer tests passed.
- Linux/Windows clean install, package tests and core smoke passed.
- Real Docker integration with pinned official image is triggered by the manifest change and must pass before merge.
- After Host and isolated acceptance, manifest was set to standalone = true.
- Full Test Suite remains deferred until all 17 modules are independent and merged.


### 2026-12-21 — Task Runtime / PR #1081

- Linux/Windows clean install and package tests passed.
- Host queue/API/worker lifecycle, lease fencing, mutation guard, Host facade, external mode and versioned HTTP contracts passed.
- Direct Learning, Research, Programming, Sandbox and Experience consumer tests passed.
- Real OS process crash/restart, checkpoint recovery and fencing tests passed on Linux/Windows.
- Independent Module Tests for all 17 modules, Module Isolation Audit, Dependency Audit and CodeQL passed; Full Test Suite remained deferred.
- Manifest was set to standalone = true; Windows service registration and deployment automation remain deployment-level follow-up, not a package dependency.


### 2026-12-21 — LLM Runtime / PR #1082

- Linux/Windows clean install, core smoke and module-owned tests passed.
- Host settings bridge, provider security, usage telemetry privacy, schema registry and Programming HTTP consumer tests passed.
- Module Isolation Audit, Independent Module Tests, Dependency Audit and CodeQL passed; Full Test Suite remained deferred.
- PR #1082 merged to main: 699d08fe683f613692922414ab8307dad8075bfb; count at that point: 7/17.

### 2026-12-21 — Task Runtime / PR #1081

- Host lifecycle, external mode, direct consumer contracts, process recovery and Linux/Windows acceptance passed.
- Independent Module Tests for all 17 modules, Module Isolation Audit, Dependency Audit, CodeQL and focused tests passed.
- PR #1081 merged to main: 328275f4a571952cc68b239c7c8642fd4413a361; count: 8/17.

### 2026-12-21 — Programming / PR #1083

- Programming Linux/Windows clean install, package tests and core smoke passed.
- Host task handler, route registration, LLM Runtime HTTP, Task Runtime and optional Learning HTTP contracts passed.
- Module Isolation Audit, Dependency Audit, CodeQL and focused tests passed.
- PR #1083 merged to main: 3a2de81b3154ef0a4ede46218661d78f0cf2deef; count: 9/17.

### 2026-12-21 — Self Improvement / PR #1085

- Linux/Windows clean-copy install, module-owned tests and core smoke passed.
- Host proposal routes, review-only GitHub lifecycle, legacy Learning schema cutover and Sandbox consent/Docker adapter contracts passed.
- Module Isolation Audit passed after classifying the new module completion report as Host documentation.
- Manifest is standalone=true on the PR branch; CI and merge are pending. Full Test Suite remains deferred.


### 2026-12-21 — Self Improvement / PR #1086

- PR قبلی #1085 به‌دلیل قدیمی شدن base بسته شد؛ همان تغییرات روی main جاری بازاعمال و در PR #1086 بررسی شدند.
- Linux clean install و تست‌های مستقل، Windows clean install و تست‌های مستقل، Host routes، legacy migration و GitHub contracts موفق شدند.
- Module Isolation Audit، Independent Module Tests، Dependency Audit، CodeQL و تست‌های هدفمند workflow اصلی موفق شدند.
- PR #1086 با موفقیت در main ادغام شد؛ merge commit: `da14898e6bfebfe651868c116d83dc35c70fbef2`.
- `self_improvement/module.toml` در main برابر `standalone = true` است؛ شمارش مستقیم manifestها پس از merge برابر **۱۰/۱۷** است.
- Full Test Suite و Full Project Acceptance اجرا نشدند و تا استقلال/ادغام همه ۱۷ ماژول deferred باقی می‌مانند.
- در push مربوط به main، workflow خودکار Autonomous Engineering با failure و بدون job قابل مشاهده گزارش شد؛ علت ریشه‌ای هنوز تعیین نشده است.


### 2026-12-21 — Chat standalone acceptance / PR #1091

- [x] پذیرش مستقل Chat پس از موفقیت تست‌های clean-install و isolated در Linux و Windows و تست مصرف‌کنندگان Host/migration انجام شد.
- [x] `app/modules/chat/module.toml` در main برابر `standalone = true` است.
- [x] PR #1091 با merge SHA `10ae8e02f9615965a58dff4cec9765d7d4110c47` ادغام شد.
- [x] شمار ماژول‌های مستقل و ادغام‌شده به **۱۲/۱۷** رسید.
- [ ] پنج ماژول باقیمانده: ai_learning، autonomous_engineering، knowledge، learning و research.
- [ ] Full Test Suite اجرا نشد و تا ۱۷/۱۷ deferred می‌ماند.


### 2026-12-21 — Knowledge owner-side factual write fencing / PR #1094

- [x] Learning now forwards task ID, worker ID, lease epoch, expected task type, and expected payload over the versioned Knowledge persistence contract.
- [x] Knowledge owns the factual-write transaction and performs the final Task Runtime lease check before the transaction commits; lease loss rolls back the Knowledge transaction.
- [x] Removed Learning's separate-database transaction as a proxy guard for the Knowledge commit.
- [x] Knowledge and Learning clean-install tests passed on Linux/Windows; Learning Host integration, legacy schema registry Host orchestration, Module Isolation Audit, dashboard smoke, Dependency Audit, and CodeQL passed.
- [x] PR #1094 merged to main; merge SHA: `5819bf13ff2d13e47942002447f94cf5935015fb`.
- [ ] Knowledge remains `standalone = false`: legacy factual tables remain in Learning as rollback data; a versioned cleanup/cutover migration and rollback verification remain.
- [ ] Module count remains ۱۲/۱۷; Full Test Suite remains deferred until all 17 modules are independent and merged.


### 2026-12-21 — Chat standalone acceptance / PR #1091

- Chat clean-install، تست‌های مستقل Linux/Windows و Host consumer/migration tests موفق شدند.
- `app/modules/chat/module.toml` در main برابر `standalone = true` است.
- PR #1091 ادغام شد؛ merge SHA: `10ae8e02f9615965a58dff4cec9765d7d4110c47`؛ شمارش به ۱۲/۱۷ رسید.

### 2026-12-21 — Knowledge standalone acceptance / PR #1096

- Learning legacy factual data به DB مالک Knowledge منتقل شد؛ row count پیش و پس از انتقال بررسی شد.
- migration version 60 جداول factual قدیمی Learning را تنها پس از import موفق retire می‌کند؛ در شکست import، migration متوقف می‌شود و داده منبع برای retry حفظ می‌شود.
- backup تأییدشده پیش از migration برای rollback نگهداری می‌شود.
- تست‌های migration، retry/failure، Knowledge isolated، Learning/Host consumers، Module Isolation Audit، Dependency Audit، CodeQL، Windows storage regressions و dashboard smoke موفق شدند.
- PR #1096 در main ادغام شد؛ merge SHA: `806455313c315a802eec1a32788edd71664a921f`.
- `knowledge/module.toml` در main برابر `standalone = true` است؛ شمارش مستقیم manifestها: **۱۳/۱۷**.
- چهار ماژول باقی‌مانده: ai_learning، autonomous_engineering، learning و research.
- Full Test Suite و Full Project Acceptance اجرا نشدند و تا استقلال/ادغام همه ۱۷ ماژول deferred باقی می‌مانند.


### 2026-12-21 — Research standalone acceptance / PR #1104

- Research clean-install و تست‌های مستقل Linux/Windows موفق شدند.
- Host task composition، route/HTTP integration، Research planning، Chat audit و source-network security tests در Linux/Windows موفق شدند.
- AST boundary test، Module Isolation Audit، Dependency Audit و CodeQL موفق شدند.
- PR #1104 در main ادغام شد؛ merge SHA: `12019174b1ee4ed7639ebd79a05b978d7257c8f6`; `research/module.toml` برابر `standalone=true` شد.

### 2026-12-21 — Autonomous Engineering standalone acceptance / PR #1105

- Autonomous Engineering clean-install و تست‌های مستقل Linux/Windows موفق شدند.
- Host router, model-pull, broker setup, task ownership, workflow recovery, native runner provisioning و platform-import tests در Linux/Windows موفق شدند.
- Windows LocalService broker، named-pipe client، ACL، native recovery، PowerShell compatibility و package attestation regressions موفق شدند.
- Autonomous Engineering Host composition، Module Isolation Audit، Dependency Audit، CodeQL و legacy schema registry tests موفق شدند.
- PR #1105 در main ادغام شد؛ merge SHA: `78eb5d25442f9a0191e73704325bd2fb669bbf70`; `autonomous_engineering/module.toml` برابر `standalone=true` شد.

### 2026-12-21 — Final module count

- تمام ۱۷ manifest در main برابر `standalone=true` هستند؛ شمارش مستقیم: **۱۷/۱۷**.
- Full Project Acceptance Suite پس از عبور تمام ماژول‌ها از isolated/Host gates فعال شد و هنگام ثبت این بخش در حال اجرا بود.
- Issue #52 و #290 به‌عنوان gateهای سراسری امنیت و کیفیت محصول همچنان باز هستند.



### 2026-12-21 — Full Project Acceptance Suite passed after Knowledge/Learning test fixes

- اولین Full Suite پس از ۱۷/۱۷: ۲۵۵۵ passed، ۱۲ failed، ۱۷ skipped؛ خطاها فقط test fixtures قدیمی بودند (Learning-owned factual tables و top-level task-context kwargs).
- PR #1107: تست‌های factual از Knowledge-owned schema استفاده کردند؛ in-process HTTP adapter به nested `task` contract v1 تغییر کرد.
- PR #1108: fixture retrieval به‌جای Storage MigrationRunner از Knowledge-owned migration statements استفاده کرد؛ CI هدفمند Knowledge/Learning factual contracts در Linux/Windows افزوده شد؛ workflow به Host ownership registry اضافه شد.
- تست‌های هدفمند Knowledge/Learning factual contracts در Linux و Windows موفق شدند.
- Full Project Acceptance Suite مجدد روی main موفق شد: **۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected** در ۲۶۳٫۸۸ ثانیه.
- Learning artifacts، ۱۷۸ Markdown links، module import-cycle boundary، lexical retrieval benchmark و fail-closed claim-to-test coverage benchmark موفق شدند.
- Full Test Suite کامل Windows skipped باقی ماند؛ تست‌های هدفمند Windows موفق بودند.
- Issue #52 و #290 به‌عنوان gateهای سراسری محصول باز مانده‌اند.


---

## وضعیت مرجع نهایی پروژه — ۲۰۲۶-۱۲-۲۱ / مبنای main برابر `635db1263769127eb002936e0a26b33e2167aa9a`

این بخش آخرین وضعیت قابل اتکا است و تمام snapshotهای تاریخی بالاتر/پایین‌تر این سند را از نظر شمارش و وضعیت جاری جایگزین می‌کند.

### استقلال ماژول‌ها

**۱۷/۱۷ ماژول مستقل و در `main` ادغام شده‌اند.** هر ۱۷ فایل `app/modules/*/module.toml` مستقیماً از main بررسی شده و مقدار `standalone = true` دارد:

`ai_learning`، `autonomous_engineering`، `chat`، `cloud_quota`، `cloud_resources`، `experience`، `knowledge`، `learning`، `llm_runtime`، `platform_adapters`، `programming`، `quality`، `research`، `sandbox`، `self_improvement`، `storage` و `task_runtime`.

PRهای پذیرش نهایی #1099، #1100، #1104 و #1105 در main ادغام شده‌اند. هدف اصلی این پروژه ــ استقلال عملیاتی و ادغام همه ۱۷ ماژول ــ تکمیل شده است.

### تست‌ها و شواهد

- Full Project Acceptance Suite روی Linux پس از تکمیل ۱۷/۱۷ اجرا و موفق شد: **۲۵۶۷ passed، ۱۷ skipped، ۸ warnings، ۸۳ deselected**؛ مدت ۲۶۳٫۸۸ ثانیه.
- Learning artifact verification، بررسی لینک‌های Markdown برای ۱۷۸ فایل، import-cycle boundary، lexical retrieval benchmark و fail-closed claim-to-test coverage benchmark موفق شدند.
- تست‌های مستقل ماژول‌ها و Host integrationهای مرتبط در Linux/Windows برای پذیرش ماژول‌ها موفق شدند.
- روی main فعلی، CI تست هدفمند، Module Isolation Audit، Task Runtime Standalone، CodeQL و Dependency Audit موفق‌اند.
- **Full Test Suite کامل Windows هنوز اجرا نشده است**؛ اجرای اخیر آن را skipped کرده و تست‌های هدفمند Windows به‌جای آن اجرا شده‌اند. این مورد باید جداگانه تکمیل شود و نباید skipped را passed محسوب کرد.
- اجرای workflow `.github/workflows/autonomous-codex-engineering.yml` روی main با conclusion برابر failure و فهرست صفر job ثبت شده است. علت ریشه‌ای از metadata موجود هنوز اثبات نشده؛ این مورد باز است و نباید با حدس به یک خطای کد نسبت داده شود.
- Full Test Suite پس از رسیدن به ۱۷/۱۷ اجراپذیر شد؛ بنابراین اجرای Full Project Acceptance در این مرحله با قاعده کاربر مغایرت ندارد.

### وضعیت کارها

| وضعیت | موارد |
|---|---|
| انجام‌شده | استقلال و ادغام ۱۷/۱۷ ماژول؛ تست‌های هدفمند Linux/Windows؛ Full Project Acceptance در Linux؛ Module Isolation Audit؛ CodeQL؛ Dependency Audit؛ Change-Based CI |
| در حال انجام | بررسی و رفع علت workflow اختصاصی Autonomous Engineering با failure/zero-job؛ اجرای Full Test Suite کامل Windows؛ بررسی و تعیین تکلیف PR باز #1089 برای انتقال legacy Chat audit؛ جایگزینی مستندات snapshot قدیمی با وضعیت نهایی |
| باقی‌مانده | Issue #52: بازبینی مستقل امنیتی؛ Issue #290: پذیرش UI و دسترس‌پذیری، RTL/LTR، benchmark مدل نسخه‌دار و داوری انسانی؛ شواهد عملیاتی میزبان هدف، soak/load/recovery و تمرین staging restore/rollback؛ فعال‌سازی/راستی‌آزمایی Required Status Checks در تنظیمات مدیریتی GitHub |

### PRهای باز در زمان ممیزی

- #1089: تغییر کد برای انتقال migration داده‌های audit از Learning legacy به مالکیت Chat. این PR هنوز باز است و فایل migration پیشنهادی آن در main فعلی وجود ندارد؛ بنابراین باید diff و تست‌های آن بررسی و سپس یا اصلاح/ادغام شود یا با دلیل فنی بسته شود. این مورد را با استقلال manifest ماژول Chat اشتباه نگیرید.
- #1098: PR مستندات با snapshot قدیمی ۱۳/۱۷؛ پس از ثبت این وضعیت مرجع باید با main همگام یا بسته شود تا شمارش منسوخ در PR باز باقی نماند.

### سیاست تست از این نقطه به بعد

1. تغییر یک ماژول: تست همان ماژول، clean-install و وابستگی‌های مستقیم.
2. تغییر مشترک/قرارداد: تست مصرف‌کنندگان متأثر و contract/integration tests.
3. تغییر دیتابیس: migration، schema compatibility/fingerprint، integrity، rollback و integration مرتبط.
4. تغییر امنیتی: regression امنیتی مرز مربوط، به‌علاوه CodeQL/Dependency Audit در scope مرتبط.
5. Full Test Suite فقط برای نقطه کنترل نهایی یا انتشار و پس از تحقق شرط ۱۷/۱۷ اجرا شود؛ این شرط اکنون محقق شده است.
6. تست‌های مستقل فقط با fixture و منابع مستقل موازی شوند؛ تست‌های لازم از scope حذف نشوند.

هیچ تغییر دیتابیسی در این مرحله انجام نشده است. دیتابیس پروژه در این ممیزی دست‌کاری نشده است. شمار پیشرفت از این پس بر اساس تعداد ماژول‌ها گزارش نمی‌شود؛ هدف ۱۷/۱۷ بسته شده و گزارش پیشرفت باید بر اساس gateهای سراسری محصول و شواهد exact-SHA باشد.

# Autonomous Engineering — Backend Modularization Plan (2026-11-26)

## Current integration snapshot

- [PR #882](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/882) merged into `main` at `1ef997da03934d3983995fc75f6fd14b8807d8f3` on 2026-11-27.
- PRs #872 and #879 were superseded and closed without a direct merge. The extraction and regression tests are part of the consolidated baseline.
- [PR #895](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/895) merged at `1bcc9ac7` with retry, Runner test isolation and Broker readiness fixes. [PR #896](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/896) merged at `74c6ba3c` with a publication ownership check, clearer diagnostics and native Runner ownership evidence. Windows target-host acceptance remains pending.
- [PR #898](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/898) merged into `main` at `390427bc5472b8fdb209a76067edecc6eff7b875`. [PR #899](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/899) merged at `51c08a239061e779dfc26051e667bb3af64acfd9`; the six code/architecture fitness gates below are complete on its exact head.

### وضعیت روی main پس از ادغام #900

در #899 هر شش گیت معماری تکمیل شد. ثبت endpointها در `autonomous_engineering_routes.py` و ترکیب سرویس‌ها در Facade انجام می‌شود. در #900 رکورد مالک وظیفه به schema v2 رسید. کنترلر هنگام انتقال مالکیت، `lease_epoch` را افزایش می‌دهد و پیش از انتشار و پاک‌سازی اعتبار مالک و زمان انقضای lease را بررسی می‌کند. رکوردهای نسخهٔ یک همچنان خوانده می‌شوند. آزمون بازیابی Broker پس از توقف اجباری در Windows CI موفق شد. [PR #900](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/900)

آداپتر Native عملیات وضعیت را در فرایند برنامه اجرا می‌کند. آماده‌سازی مهاجرت یک نسخهٔ بررسی‌شده می‌سازد. #901 کنترل مالکیت نسخه در بررسی مجدد را اضافه کرد. انتقال اختیار نوشتن و ارسال وظیفه از داشبورد به Runner همان کاربر هنوز باز هستند. پذیرش روی ویندوز مقصد، اجرای زندهٔ Codex/Ollama و بازبینی مستقل امنیتی نیز شواهد جداگانه می‌خواهند. [PR #901](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/901)

## Historical progress before PR #899

1. The integration branch originally contained `app/autonomous_engineering.py` at 1,626 lines.
2. PR #877 extracted request contracts, structured API errors, GitHub adapters, PR preflight, progress projection, readiness, run history/log safety/log retrieval, and settings into dedicated modules. At that revision the facade contained 1,153 lines. Existing route names and compatibility seams were retained.
3. PR #878 found and fixed five duplicate top-level pytest function names in the State Broker suite. Python had silently shadowed the earlier function definitions during import. The original test bodies and assertions were retained, and a regression guard now rejects duplicate test names.
4. The current `tests/test_autonomous_engineering_module_boundaries.py` validates UI module load order, versioned browser contracts, selector consistency, fault isolation, and several backend single-owner delegation seams. It is not yet a complete Python architecture fitness suite.
5. At that revision the backend facade contained dispatch and run orchestration, state coordination, and compatibility exports. This was the pre-#899 baseline.

## Target module boundaries

| Module | Owns | Must not own |
|---|---|---|
| `autonomous_engineering_contracts.py` | request models and stable protocol constants | provider calls, persistence |
| `autonomous_engineering_errors.py` | structured API error envelopes and route error policy | workflow state |
| `autonomous_engineering_readiness.py` | readiness projection and pure status assembly | dispatch mutation, settings writes |
| `autonomous_engineering_settings.py` | settings validation/persistence and repository-variable adapter | workflow execution |
| `autonomous_engineering_github.py` | narrow GitHub CLI/API adapter | business policy and UI |
| `autonomous_engineering_run_history.py` | verified run history and diagnostics cache | dispatch ownership |
| `autonomous_engineering_run_logs.py` / `autonomous_engineering_run_log_safety.py` | log retrieval and sanitization | task/lease policy |
| `autonomous_engineering_pr_preflight.py` | open-PR preflight policy | GitHub transport implementation |
| `autonomous_engineering_progress_projection.py` | pure workflow-job to progress projection | subprocess or network access |
| `autonomous_engineering_dispatch.py` | dispatch admission, dispatch, Pause/Resume/Cancel orchestration | direct UI state, duplicate lock implementations |
| `autonomous_engineering_runs.py` | run listing, verified logs/diagnostics, cleanup orchestration | task ownership and lease policy |
| `autonomous_engineering.py` | FastAPI router composition and temporary backward-compatible exports | domain logic, mutable workflow state |

The existing progress, State Broker/native state, checkpoint, dispatch-lock, execution-lock, model-pull, and Ollama-context modules remain separate owners. No parallel state store or duplicate lock implementation is permitted.

## Dependency direction and required architecture fitness tests

```text
FastAPI facade/router
  -> feature route adapters
      -> application services
          -> domain policies/contracts
          -> persistence and provider ports
              -> State Broker / native state / GitHub / Ollama adapters
```

Required enforceable rules:

- The facade may compose feature routers; feature modules must never import the facade.
- No circular imports or hidden import-order dependency.
- No private cross-module imports except explicitly documented compatibility shims.
- Shared contracts remain dependency-light and perform no import-time external operations.
- Mutable caches, executors, locks, and task state have exactly one owner.
- Enforce dependency direction and ownership by executable tests, not only source-string assertions.
- Preserve all public HTTP contracts and current test monkeypatch seams until callers migrate deliberately.

## Native state runtime

ADR-025 defines the target design: one application-owned Python state adapter, OS-managed cross-process locks, same dynamically discovered interactive identity for UI and Runner, non-destructive legacy migration, and exact process/run ownership for stale-run recovery.

Implementation is incomplete:
- Windows C# Broker Service, named-pipe client, PowerShell provisioning, and machine-wide state configuration remain in the current runtime path.
- POSIX broker daemon/configuration also remains.
- Native Python state ownership has not yet replaced those paths.
- Migration must preserve current progress, events, history, pending task/PR records, lock files, and checkpoint bytes; ambiguous ownership must fail closed.
- Do not uninstall or mutate an existing user Broker/Runner/service/ACL as part of CI or automatic migration.

## Original implementation sequence (architecture steps 4 and 5 completed in #899)

1. Validate the exact SHA for each follow-up and obtain Windows target-host evidence before merge.
2. Complete the service-free native state adapter and same-user Runner lifecycle, or split the work into a narrowly scoped child PR with explicit dependency ordering. Do not merge a proposal-only ADR as an implementation.
3. Add non-destructive migration and cross-platform tests for clean startup, existing legacy state, active/stale/unknown owners, PID reuse, watcher locks, crash/restart, and checkpoint preservation.
4. Extract dispatch and run orchestration into dedicated modules one boundary at a time; retain compatibility shims only while needed.
5. Add Python architecture fitness tests for import cycles, dependency direction, facade imports, private cross-module access, and single-owner mutable state.
6. Run targeted tests after each extraction, then complete Linux/Windows suite, Browser E2E, CodeQL, and dependency audit on the final exact SHA.
7. Obtain Windows target-host acceptance before merging each relevant follow-up: non-admin startup, no mandatory PowerShell/Windows Service dependency, real Runner/Ollama/Codex dispatch, progress/PR evidence, Pause/Resume/Cancel, and crash/restart checkpoint recovery.

## Merge gate

A green CI run does not waive target-host acceptance. The completion gate for the native runtime requires:

- all required workflows are green on each final exact head;
- native state runtime and migration are implemented and verified;
- Python and UI architecture fitness tests pass;
- Windows target-host acceptance evidence is recorded;
- no active task/checkpoint/Runner state was altered during validation;
- PR description, project status, engineering log, ADR, and this plan agree on the final SHA and remaining risks.


## به‌روزرسانی ممیزی و اصلاحات — 2026-11-29

مبنای این بازبینی، شاخهٔ `main` با SHA برابر
`16cb830e5b45806ca12d0d85bb6a6cb93bb88974` است؛ گزارش‌های تاریخی بالا نباید
به‌عنوان توصیف کد فعلی خوانده شوند.

### تفکیک مسئولیت‌هایی که اکنون در کد وجود دارند

- عملیات Dispatch، پذیرش درخواست، Pause/Resume/Cancel و پاک‌سازی صف در
  `app/autonomous_engineering_control.py` پیاده‌سازی شده‌اند.
- تاریخچه و اعتبارسنجی Run در `app/autonomous_engineering_run_history.py`
  و دریافت Log/حذف Run در `app/autonomous_engineering_run_operations.py`
  قرار دارند.
- ماژول اصلی در مبنای این شاخه 607 خط بود و پس از انتقال cache progress به 590 خط رسیده است.
  منطق سیاست پاک‌سازی State به `autonomous_engineering_cleanup.py` و admission/اجرای
  مهاجرت Native به `autonomous_engineering_migration_service.py` منتقل شده‌اند؛
  Facade فقط adapterهای سازگاری و اتصال وابستگی‌ها را نگه می‌دارد.
  بااین‌حال status/readiness adapter، setup/status route handlers و بخشی از provider
  adapterها هنوز در Facade هستند؛ این مورد بعداً در #899 تکمیل شد.
- مالکیت cache تشخیص jobهای progress از Facade خارج و به
  `app/autonomous_engineering_progress_service.py` منتقل شده است. Facade
  فقط alias سازگاری `_RUN_PROGRESS_CACHE` را نگه می‌دارد.
- بررسی Context، metadata و tool probe مدل Ollama در
  `app/autonomous_engineering_ollama_adapter.py` قرار گرفته است؛ adapter از
  referenceهای ماژول‌های `ollama` و `ollama_context` استفاده می‌کند تا seamهای
  monkeypatch قبلی و تست‌های provider حفظ شوند.

### تست‌های Architecture Fitness افزوده‌شده

فایل `tests/test_autonomous_engineering_architecture_fitness.py` شامل این
قواعد اجرایی است:

1. هر singleton ثبت‌شده از Lock، Cache، Executor، Semaphore و thread-local
   باید فقط در ماژول مالک خودش ساخته شود.
2. Facade اجازهٔ ساخت cache/lock/executor جدید ندارد.
3. پیاده‌سازی state directory و OS file lock فقط در ماژول State در `app`
   مالکیت دارد؛ wrapperهای قدیمی `scripts` باید به implementation اصلی delegate کنند.
4. Dispatch، Run، Cleanup و Native Migration application serviceها مالک policy/
   implementation هستند و facade adapterهای مربوطه باید یک‌مرحله‌ای باقی بمانند.
5. همهٔ ماژول‌های `app/autonomous_engineering*.py` در فرایندهای تازه،
   در ترتیب الفبایی و ترتیب معکوس import می‌شوند تا وابستگی پنهان به import order
   شناسایی شود.

تست‌های قبلی `test_autonomous_engineering_module_boundaries.py` همچنان
گراف import بدون cycle، ممنوعیت import کردن Facade از feature modules،
قراردادهای مستقل و محدودیت private cross-module imports را بررسی می‌کنند.

### وضعیت Gateهای معماری و کد — نتیجهٔ نهایی PR #899

| مورد | وضعیت | شواهد |
|---|---|---|
| تفکیک Facade از منطق اجرا و State | تکمیل شد | `autonomous_engineering.py` از 607 به 338 خط رسید؛ تمام 16 endpoint به Route Factory منتقل شدند؛ Facade فقط composition، wiring و compatibility wrappers را نگه می‌دارد. |
| استخراج Dispatch و Run Orchestration | تکمیل شد | Dispatch/Pause/Resume/Cancel در `autonomous_engineering_control.py`؛ Run history در `autonomous_engineering_run_history.py`؛ دریافت log و حذف Run در `autonomous_engineering_run_operations.py`. |
| منع وابستگی featureها به Facade | تکمیل شد | تست import boundary و جهت وابستگی روی exact head موفق شد؛ ماژول Routes هیچ import معکوسی از Facade ندارد. |
| Circular Import و وابستگی به ترتیب import | تکمیل شد | تست گراف AST و import تمام backendها در subprocess تازه، هم به ترتیب forward و هم reverse موفق شد. |
| مالکیت یکتای Lock/Cache/Executor/State | تکمیل شد | تست inventory مالکیت، کشف خودکار singletonهای تکراری، منع ساخت State/lock در Facade و delegation از scripts موفق شد. |
| Architecture Fitness برای دامنهٔ این refactor | تکمیل شد | تست‌های مالکیت، مرز import، cleanup/migration admission، Runtime contracts و Route Factory به‌همراه تست کامل Linux/Windows موفق شدند. |

- شاخهٔ اصلاحی: `refactor/autonomous-engineering-architecture-fitness-20261129`.
- PR #899 در 2026-11-29 با Commit ادغام `51c08a239061e779dfc26051e667bb3af64acfd9` به `main` ادغام شد.
- exact head آزموده‌شده: `e524cf13a5fed341a15a44a9b3c47a4283c560be`.
- Tests workflow: [46243830040](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830040) — Linux: **2880 passed, 21 skipped, 83 deselected**؛ Windows: **2872 passed, 29 skipped, 83 deselected**؛ Windows Storage regressions و Broker package نیز موفق.
- Browser E2E: [46243830032](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830032) — موفق.
- CodeQL: [46243830034](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830034) — موفق.
- Dependency Audit: [46243830024](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830024) — موفق.

### Gateهای عملیاتی که هنوز باز هستند

موارد زیر جزو شش Gate کد/معماری بالا نیستند و از CI مخزن قابل اثبات نیستند؛ نباید به‌اشتباه تکمیل‌شده علامت بخورند:

- پذیرش روی Windows واقعی با حساب non-admin و تأیید startup بدون وابستگی اجباری به PowerShell یا Windows Service.
- پذیرش کامل Native Runner بدون چرخهٔ سرویس فعلی و اثبات lifecycle همان کاربر.
- اجرای واقعی و غیرمخرب Ollama/Codex/Runner و چرخهٔ dispatch، progress/PR، Pause/Resume/Cancel و crash/restart/checkpoint recovery روی میزبان مقصد.
- بررسی امنیتی مستقل.

مهاجرت Native همچنان فقط یک snapshot غیرمخرب و hash-verified آماده می‌کند؛ این refactor مرجع فعال State را جابه‌جا یا فعال‌سازی خودکار انجام نمی‌دهد.


### تکمیل دامنهٔ اصلاحات پس از استخراج progress

- سیاست پاک‌سازی و بررسی workflow فعال به `app/autonomous_engineering_cleanup.py` منتقل شد.
- آماده‌سازی مهاجرت Native، بررسی opt-in، تأیید Pause و remote idle به
  `app/autonomous_engineering_migration_service.py` منتقل شد.
- Facade فقط wrapperهای سازگاری و wiring وابستگی‌ها را نگه می‌دارد؛ تست fitness
  اکنون یک‌فراخوانی بودن wrapperهای Cleanup و Migration را enforce می‌کند.
- تست‌های مستقل fail-closed برای عدم opt-in، عدم تأیید Pause، اجرای فعال و مسیر
  Legacy/native پاک‌سازی اضافه شده‌اند.


- Adapter اختصاصی Ollama نیز از Facade جدا شد؛ منطق توصیهٔ Context و probe مدل
  در `app/autonomous_engineering_ollama_adapter.py` قرار دارد و تست‌های موجود
  برای `urllib.request.build_opener`، `ollama._request`، `psutil` و
  `ollama_context.select_context_window` سازگار نگه داشته شده‌اند.


- انتخاب مسیر Native/Legacy برای Runner status، وضعیت Codex، snapshot مخزن و خواندن
  pending-work در `app/autonomous_engineering_status_adapters.py` متمرکز شد.
  Facade فقط adapterهای سازگار با مصرف‌کنندگان و تست‌های قدیمی را نگه می‌دارد.


- انتقال Runtime: اعتبارسنجی repository، subprocess timeout/error handling، تشخیص Windows،
  تشخیص Context variant، مسیر runtime و احراز هویت GitHub به
  `app/autonomous_engineering_runtime.py` منتقل شدند. Facade فقط wrapperهای
  سازگاری را نگه می‌دارد و dependency seams تست‌ها را تزریق می‌کند.
- تصمیم مالکیت پاک‌سازی Broker/Native نیز به `autonomous_engineering_cleanup.py`
  انتقال یافت.


- انتقال Routeها: endpointهای Status، Broker Setup، Native Migration، Model Pull،
  Progress، Settings، Dispatch، Pause/Resume/Cancel، Run management و Cleanup
  به `app/autonomous_engineering_routes.py` منتقل شدند. Facade فقط Router را
  با route factory ترکیب می‌کند و exportهای compatibility را حفظ می‌کند.

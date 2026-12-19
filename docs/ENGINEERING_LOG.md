## 2026-12-19 — PR #1032: Storage backup/restore regression hardening

- ممیزی مجدد در شروع کار: `main` برابر `9c6e133d852939229a78148ee672c4041bef004f` بود؛ هیچ PR بازی وجود نداشت. ارجاع Storage به PR قدیمی #914 در master checklist به‌روز شد.
- تست‌های Storage برای سازگاری restore فرمت‌های v1/v2، tampering بایت backup و schema metadata، manifest با role/version نامعتبر، عدم overwrite، جلوگیری از restore داخل bundle، رد pathهای دیتابیس تکراری و cleanup شکست backup اضافه شدند.
- PR #1032، exact head نهایی `1b5d8cbdbdc1892998784ee383d0145cc586dc83`، در merge commit `fb0393eb1a2bf2659e28d656c04e3d3e810665f2` ادغام شد. Storage isolated **39 passed در Linux و 39 passed در Windows**؛ clean-install/core smoke در هر دو سیستم‌عامل موفق.
- Legacy Schema Registry Host orchestration، Windows storage regressions شامل SQLite migration/restore/staging cleanup، Change-Based tests، Browser Smoke، CodeQL، Dependency Audit و Module Isolation checks موفق شدند.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند. هیچ migration یا schema دیتابیس تغییر نکرد.
- Storage همچنان `standalone=false` است؛ تمرین staging restore/rollback روی میزبان هدف و integration مصرف‌کنندگان باقی است.

## 2026-12-19 — PR #1030: تست بازیابی crash چندفرایندی Task Runtime

- ممیزی main روی `85a9751eb2472a3e5486c789b63300e52552bcad` انجام شد؛ PR #1029 با exact head `74ddbe9309dd48013d7c907bf100a728049678a9` ادغام شده است.
- PR #1030 تست بسته مستقل Task Runtime را اضافه می‌کند: child process پس از ثبت checkpoint با `os._exit` خاتمه می‌یابد؛ process جایگزین پس از انقضای lease checkpoint را حفظ می‌کند، lease epoch را افزایش می‌دهد و نوشتن worker قدیمی را رد می‌کند.
- ساعت تست در هر دو process تزریق و deterministic شده است؛ نیازی به sleep واقعی برای انقضای lease نیست.
- مستندات Task Runtime اصلاح شدند: task handlerهای فعال از endpointهای نسخه‌دار استفاده می‌کنند و maintenance دوره‌ای در lifecycle ماژول‌های مالک اجرا می‌شود؛ `remaining_in_process_task_families=[]` و `remaining_host_maintenance_callbacks=[]`.
- PR #1030 با exact head `91be6ddafe2eb18dc99d5e545d9393b1c66b93d7` در merge commit `ffe686fdd36cd10dbce007bfdd4400df8dc80056` ادغام شد.
- CI exact-head موفق: Task Runtime مستقل Linux/Windows، task_runtime و وابستگی‌های مستقیم cloud_resources/experience و legacy schema registry، Change-Based tests، Windows storage regressions، Browser E2E، CodeQL، Dependency Audit و Module Isolation Audit.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند. هیچ migration یا schema دیتابیسی تغییر نکرد.
- Full Test Suite و Full Project Acceptance اجرا نشدند؛ تا استقلال عملیاتی همه ۱۷ ماژول و ادغام آن‌ها در main معوق می‌مانند.

---

## 2026-12-19 — PR #1028 ادغام شد و Issue #769 بسته شد

- PR #1028 با exact head `aaf255772a36819a0e1f3f63b0ee5173d79039e2` در merge commit `2501c7cb08d938e879ba385e8e5c6b1b02d57cc9` ادغام شد.
- تطبیق legacy PRها با main تکمیل شد: #738 و #745 API inventory، #752 response cap/Codex alias، #758 VerifyOnly، #730 adaptive context، #747 lease fencing، #766 Windows broker/ACL، #743 URL security و #744 candidate evidence preservation.
- Issue #769 با state reason `completed` بسته شد؛ پذیرش عملیاتی باقی‌مانده در #290 و independent security review در #52 ادامه دارد.
- PR #1027 تست `tests/test_api_contract_inventory.py` را به Change-Based CI هر PR اضافه کرد؛ اجرای آن در PR #1027 و #1028 موفق بود. در PR #1027 تست‌های مستقل هر ۱۷ ماژول و Host Compositionها نیز موفق شدند.
- Full Test Suite و Full Project Acceptance همچنان به بعد از استقلال عملیاتی همه ۱۷ ماژول موکول هستند.

---

## 2026-12-19 — نهایی‌سازی تطبیق Issue #769 با main

- #738: `tests/test_api_contract_inventory.py` حداقل مثبت همه integer path parameters را کنترل می‌کند؛ PR #1027 اجرای آن را به CI هر PR اضافه کرد.
- #752: سقف پاسخ ۸ MiB در Ollama/transport و regression مربوط به response size موجود است؛ legacy Codex context alias نیز در `tests/test_startup_model_preflight.py` تست شده است.
- #758: شاخه VerifyOnly در `verify_ollama_context.ps1` فقط metadata و allocation را می‌خواند؛ create/load/generate در شاخه غیر VerifyOnly است و `tests/test_codex_smoke_diagnostics.py` guard را بررسی می‌کند.
- #730: adaptive context از model metadata، loaded weights و KV cache استفاده می‌کند و `tests/test_ollama_context.py` و `tests/test_ollama_model_metadata.py` پوشش می‌دهند.
- #747: lease epoch/fencing و regressionهای stale worker موجودند؛ multi-worker crash/restart و recovery زنده در #290 باقی است.
- #766: Windows identity/provisioning و ACLهای کم‌دسترسی در ماژول Autonomous Engineering با تست‌های portability و broker پوشش داده شده‌اند؛ target-host acceptance در #290 باقی است.
- #743 و #744 و #745 نیز به‌ترتیب در PR #1025 و کد فعلی Learning و API contract inventory پوشش داده شده‌اند.
- نتیجه: تمام اقلام snapshot قدیمی #769 با main تطبیق داده شدند؛ gapهای کد مشخص‌شده اصلاح یا پوشش داده شده‌اند. پذیرش عملیاتی باقیمانده در #290 و independent security review در #52 پیگیری می‌شود؛ Issue #769 قابل بستن است.

---

## 2026-12-19 — تکمیل تطبیق #738 با API contract inventory

- بازبینی routeهای API ماژول‌ها نشان داد پارامترهای path عددی از `ApiPath(ge=1)` یا `Path(ge=1)` استفاده می‌کنند؛ شناسه‌های رشته‌ای مانند `model` و `backup_id` از این قاعده عددی مستثنا هستند.
- `tests/test_api_contract_inventory.py` در main جاری بررسی می‌کند که `integer_path_parameters_without_positive_minimum == 0` باشد؛ بنابراین قابلیت اصلی PR قدیمی #738 در سطح OpenAPI و inventory جاری پوشش داده شده است.
- تست HTTP runtime برای `0` و شناسه منفی می‌تواند پوشش تکمیلی باشد، اما #738 نباید به‌عنوان نقص قطعی implementation در backlog ثبت شود.

---

## 2026-12-19 — PR #1025 ادغام شد: hardening امنیت URL منابع AI Learning

- PR #1025 با exact head `8b302317dfe7b024dfeaa4787d2b3df86a9dd3fb` در `main` ادغام شد؛ merge SHA: `66d362991f508fc5009139a5c2ae54e5d1c8843a`.
- `app/modules/ai_learning/application/service.py`: رد URLهایی با userinfo خالی، پورت خالی و IPv6 zone identifier پیش از DNS resolution.
- خطاهای DNS/HTTP به‌جای متن خام exception با نام نوع exception ثبت می‌شوند؛ HTTPException نیز در مرز خطای درخواست پوشش داده شد.
- تست‌های regression در `app/modules/ai_learning/tests/test_source_url_security.py` قرار گرفتند تا در clean install مستقل خود ماژول اجرا شوند؛ ۲۴۶ تست در Linux و ۲۴۶ تست در Windows موفق شدند.
- مالکیت `docs/PROJECT_STATUS_2026-12-19.fa.md` در `scripts/module_migration/file_ownership.json` به Host اختصاص یافت؛ regression test مالکیت سند و test path ماژول اضافه شد.
- Module Isolation Audit موفق: ۱۸۰۰ tracked files، صفر tracked-unassigned، صفر parse errors، صفر cross-module candidate edges، صفر module boundary violations و ۱۷ database contracts با صفر failure.
- ۱۷ تست مستقل ماژول و Host Compositionهای انتخاب‌شده، Windows storage regressions، Browser E2E، CodeQL، Dependency Audit و Change-Based test job همگی موفق شدند.
- Full Test Suite و Full Project Acceptance عمداً skipped ماندند. این PR هیچ schema یا migration دیتابیسی تغییر نداد.
- تمام manifestها `standalone=false` باقی ماندند؛ Issue #52 همچنان نیازمند independent security review است.

---

## 2026-12-19 — PR #1023: وضعیت پروژه در main منتشر شد

- PR #1023 با عنوان `docs: publish current project status and acceptance backlog` پس از موفقیت CI دامنه مستندات ادغام شد.
- exact head: `8a65eba401d36b1c194ee4b6dd211cf71a85c1b5`؛ merge commit: `8e552c7673672b9725a0818d85ff9bba5d4d553b`.
- checkهای لازم: Dependency Audit، CodeQL، تست documentation-only، Markdown/link validation، import-cycle guard و Change-Based scope test همگی موفق.
- Full Test Suite اجرا نشد؛ package/bootstrap jobs که به docs-only تغییر مربوط نبودند skipped ماندند.
- وضعیت جاری مخزن هنگام ثبت: بدون PR باز؛ Issueهای #290، #52 و #769 باز و پذیرش‌های بیرونی/استقلال عملیاتی همچنان معوق‌اند.

---

## 2026-12-19 — PR #1022 ادغام شد: Task Runtime external process supervisor

- PR #1022 در main ادغام شد؛ merge SHA: `d13f0ec47667731a1d897d7d7ef9de52302ed969`.
- قابلیت‌ها: supervisor اختیاری برای worker خارجی، health/readiness نسخه‌دار، loopback-only health probe، proxy isolation، رد redirect، restart محدود با backoff، shutdown کنترل‌شده و reap فرایندهای فرزند.
- تغییر امنیتی مهم: health probe redirect را دنبال نمی‌کند؛ credential نباید به مقصد redirect‌شده خارج از loopback ارسال شود.
- تست‌ها: Task Runtime clean install و isolated tests در Linux و Windows موفق؛ تست‌های مستقل هر ۱۷ ماژول و Host Compositionهای انتخاب‌شده به‌دلیل تغییر workflow مشترک CI موفق؛ Windows storage regressions، Browser E2E، Dependency Audit، Module Isolation Audit و CodeQL موفق.
- Full Test Suite و Full Project Acceptance اجرا نشدند؛ طبق سیاست استقلال ماژول‌ها deferred هستند.
- این PR schema یا migration دیتابیس را تغییر نداد؛ process tests از فرایندها و SQLite موقت استفاده کردند.
- مرز پذیرش: supervisor هنوز به multi-worker crash/restart، lease/checkpoint recovery، Host handler cutover و پذیرش Windows target-host نیاز دارد. این ادغام به معنی استقلال نهایی Task Runtime یا تغییر `standalone=false` نیست.

---

## 2026-11-29 — Windows cmd.exe command errors are recoverable, not shell blockers

- Investigated autonomous recovery run [46263561115](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46263561115), exact main SHA `60a761218ded034eb9cd5ee70c9e92c38c9fcc98`. Codex's accepted blocked report quoted the actual Windows error `Invalid switch - \\ENGINEERING_LOG.md` while attempting repository file discovery.
- Root cause: a directory-listing command was given a path/switch form that cmd.exe rejected. This is a command-parser/usage error, not evidence of a denied workspace sandbox, missing shell, or filesystem permission.
- Added explicit Windows cmd.exe discovery/read examples to the autonomous task prompt and governing engineering prompt. The controller now recognizes common command-parser/usage errors in TASK_BLOCKED evidence and retries the same task rather than accepting a false terminal blocker.
- Added regression coverage for Invalid switch, syntax errors, unrecognized commands/options, true operational blockers, and same-task retry after a syntactically invalid directory-listing attempt.
- Exact-head CI and a subsequent live Ollama/Codex recovery run remain pending. No user-host state, task, checkpoint, Runner, Broker, ACL, secret, or model was changed by this repository-only correction.

---

## 2026-11-29 — PR #899 merged; Architecture Fitness gates completed

- PR [#899](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/899) merged into `main` at `51c08a239061e779dfc26051e667bb3af64acfd9`; exact validated source head: `e524cf13a5fed341a15a44a9b3c47a4283c560be`.
- Reduced `app/autonomous_engineering.py` from 607 to 338 lines. All 16 HTTP endpoints now live in the route factory; the facade retains router composition, dependency wiring and compatibility exports.
- Completed the six code/architecture items: facade decomposition, Dispatch/Run ownership, feature-to-facade prohibition, static and runtime circular-import checks, unique singleton/state ownership, and Architecture Fitness coverage for the backend modules.
- Exact-head Tests workflow [46243830040](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830040): Linux **2880 passed, 21 skipped, 83 deselected**; Windows **2872 passed, 29 skipped, 83 deselected**. Windows Storage regressions, Broker packaging, Python package and all managed-Python bootstrap jobs passed.
- Exact-head Browser E2E [46243830032](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830032), CodeQL [46243830034](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830034), and Dependency Audit [46243830024](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/46243830024) passed.
- Remaining operational acceptance is separate: real Windows/non-admin host acceptance; service-free same-user Native Runner lifecycle; live Ollama/Codex dispatch and Pause/Resume/Cancel; crash/restart/checkpoint restore; independent security review. The Native migration remains staged and non-activating.
- No active task/checkpoint, Runner/Broker state, service, ACL, secret, repository variable, user database or local model was changed.

---

- Route composition extraction: moved all FastAPI endpoint definitions into `app/autonomous_engineering_routes.py`. The application facade now builds and includes the feature router and re-exports handler aliases for legacy tests/integrations. The route module has no import dependency on the facade; a resolver closure preserves late-bound monkeypatch seams.
- Further runtime extraction: moved repository validation, shell-free subprocess execution/error normalization, platform/context checks, runtime path resolution and GitHub CLI authentication into `app/autonomous_engineering_runtime.py`. The Facade keeps one-call wrappers so current tests and integrations can still monkeypatch the historical seams. Broker cleanup-owner selection moved into the cleanup service.
- Further status-provider extraction: moved Codex readiness, native/legacy Runner selection, GitHub workflow snapshot and storage/pending-work projection into `app/autonomous_engineering_status_adapters.py`. The Facade now delegates these providers through compatibility wrappers while the shared status service retains executor/thread-local ownership.
- Further provider extraction: moved model metadata/context recommendation and capability probing into `app/autonomous_engineering_ollama_adapter.py`. The adapter resolves Ollama and context functions dynamically so existing tests that monkeypatch `ollama._request`, `ollama_context.select_context_window`, `urllib.request.build_opener` and `psutil.virtual_memory` continue to target the active implementations.
- Further extraction: moved state-cleanup policy and active-remote-run refusal into `app/autonomous_engineering_cleanup.py`; moved Native State migration opt-in, Pause and remote-idle admission into `app/autonomous_engineering_migration_service.py`. The Facade retains thin adapter wrappers to preserve route names and test monkeypatch seams.
- Expanded Architecture Fitness coverage for Cleanup/Migration single-owner services, native/legacy cleanup paths, fail-closed migration admission and automatic duplicate-singleton discovery. The exact final head still requires full Tests/Windows/Browser/CodeQL/Dependency Audit results.
## 2026-11-29 — Autonomous Engineering architecture fitness remediation

- Based the remediation on the latest `main` commit `16cb830e5b45806ca12d0d85bb6a6cb93bb88974`, not the stale November 26 architecture snapshot.
- Moved GitHub job-progress enrichment and its mutable cache into `app/autonomous_engineering_progress_service.py`. The Facade now delegates enrichment and retains only a compatibility alias to the service-owned cache, preserving current tests and callers.
- Added a dedicated architecture fitness suite covering mutable singleton ownership (Lock, Cache, Executor, Semaphore and thread-local), Facade state construction, canonical State/OS-lock ownership and compatibility delegation, dispatch/run service ownership, thin Facade adapters, and clean-process imports in forward/reverse order.
- Existing static tests still cover import-graph cycles, feature-to-Facade direction, contracts dependency limits and explicit private-import compatibility exceptions.
- Scope deliberately remains partial: the Facade still coordinates status/readiness, setup and migration routes, cleanup and provider adapters. Its full conversion to router composition is not claimed.
- Changes are isolated to branch `refactor/autonomous-engineering-architecture-fitness-20261129`. Exact-head CI has not yet validated the newly added tests. No active task/checkpoint/Runner/Broker, service, ACL, secret, repository variable, user database, model or host state was modified.

---

## 2026-11-26 — Engineering readiness, Broker permissions and Windows CI

- An incomplete status probe could display a setup instruction or reset saved form values using fallback data. The dashboard now marks the affected checks as unverified, preserves confirmed settings and run controls, blocks dispatch while required checks are unknown, and shows the correlation ID. The stylesheet honors hidden controls. Chromium checks the incomplete response and the recovery to a healthy response.
- GitHub run snapshots now retain suspended runs outside the five visible history rows. Readiness, dispatch, cancellation and recovery share the active-state list and the regression covers a suspended run at the end of the fetched results.
- The legacy POSIX broker publishes a root-owned, versioned Python ZIP application atomically. The service creates an owner-only socket for same-UID installs and grants group connect permission only when another configured UID needs it. Kernel peer authorization remains enforced. The Linux test starts the isolated bundle from outside the checkout and verifies socket modes and health. macOS cross-user service acceptance and exact-head CodeQL remain open.
- The preceding Windows CI run passed the live LocalService and named-pipe exercise in both PowerShell hosts, then failed because a workflow test passed the Python admission step to the PowerShell parser. Each workflow step is now validated with its declared interpreter. The mutex integration test precompiles its owner-thread helper and identifies the failing child phase if readiness times out.

## 2026-11-26 — Local Engineering console installation and settings

- A wheel built from PR #882 omitted the main static directory, which FastAPI requires at import time. The wheel now packages the console and its shared dashboard assets. An isolated wheel installation returned HTTP 200 for the local console, JavaScript and CSS.
- A status refresh previously replaced unsaved model, execution mode and interval values after those fields lost focus. The console now preserves outstanding edits across refreshes and clears only edits acknowledged by a successful settings save. The Chromium regression refreshes status before saving and checks the values sent to the API. All 22 Engineering browser cases passed on the Linux workspace with disposable application databases.
- On Linux, systemd now creates an owned runtime socket directory on every start, including after reboot. On macOS, the installer prepares the directory and rejects a symlink or unsafe existing permissions. Both paths grant group traversal. The installed Python package retains group read access for module discovery.
- Browser coverage uses controlled integration responses for mutations. The live Linux status endpoint responded, with Ollama, Runner and durable state unavailable in this workspace. Actual target-host Runner/Codex/Ollama execution, crash recovery and exact-head CI acceptance remain open.

## 2026-11-26 — PR #882 consolidated engineering remediation (in progress)

- All changes are on `fix/engineering-consolidated-20261126`; PR #882 is draft. No merge, local host operation, service removal, repository variable change, or state activation was performed.
- Backend façade split into control, readiness, run operations, state store and task owner/lifecycle modules. Compatibility façades remain; complete import/architecture isolation is not yet accepted.
- Native transport is opt-in. Native remote dispatch is deliberately blocked pending replacement of the service-based Runner lifecycle and remaining PowerShell workflow stages.
- Native recovery reconciles exact run/attempt and process ownership under shared locks. Migration creates a hash-verified staged copy only; the existing authority is not switched. A staged marker prevents accidental live use. Full crash/restart and real-host recovery acceptance remain open.
- GitHub CLI acquisition now uses scoped Python download, official release checksum verification, exact archive-member extraction, and executable/capability checks. Windows x64 automatic acquisition is scoped to this capability; Codex, Ollama, Python and Runner end-to-end provisioning and UI coverage remain incomplete.
- Security: legacy POSIX broker socket restricted to owner/group and authenticated peer UID, installed package restricted to owner/group. CodeQL still reported two new high-severity permission findings on 873a11ec72bf8e350b13b2c012ec25ca98f3190f. Do not dismiss or mark resolved; exact-head analysis and least-privilege legacy design review are required. Intermediate Linux/browser/dependency checks passed, but final Windows/full CI and comprehensive UI scenarios remain open.
- Prior active-PR descriptions below are historical. Current evidence is PR #882 and its exact-head checks. Do not increase completion score or claim Gate A–J complete. No reliable labor-hour measurement was collected.

## 2026-11-26 — mandatory minimal-dependency and automatic prerequisite policy

- Both master engineering prompts now explicitly prohibit unnecessary dependencies on external software, shells, services, package managers, exact versions, fixed identities, and fixed paths.
- Application code, existing libraries, bundled helpers, and native OS APIs are mandatory first choices. PowerShell is explicitly forbidden in startup, Broker communication, state ownership/locking, process inspection, and other paths that native/application code can implement; it is allowed only for a proven PowerShell-specific capability or explicit owner approval for that scope.
- For an approved, genuinely required external prerequisite, the application must discover actual capabilities and compatible versions, acquire the artifact from its official source, verify signature/digest where available, install/cache it in an application/job-scoped location, verify it, and then continue. Missing/incompatible prerequisites must trigger this flow when authorized rather than fail due to an assumed preinstalled version.
- Privileged machine-wide changes, global PATH changes, services, account/group/ACL changes, untrusted downloads, and silent privilege escalation remain prohibited. If safe installation cannot proceed, only the dependent capability is blocked and the exact blocker is exposed.
- Added mandatory regression coverage requirements for clean/missing/incompatible tools, native no-tool paths, interrupted/invalid downloads, partial installs, permissions, offline mode, cache reuse, concurrency, retries, and isolation of unrelated features.
- Updated source prompt branches: UI prompt bdddae3cb55398ea72d4e60c09a739660b7dc5c2; master prompt fe21ebb45ef0eaae120e907ba0a208a50f0af234. Applied the same binding policy to the active engineering branch prompts: UI 2b72ec46b678d40bf274eb69953a28ddb92ff4e4; master 5ad5b5575631fb04614fe589e15bea78f0ca1505.
- This policy does not itself remove the current PowerShell/Windows Service implementation; it makes that architecture a documented non-conformance that must be replaced or justified by a narrowly scoped, explicitly approved exception. No local host services, ACLs, identities, checkpoints, models, or task state were changed.

---
## 2026-11-26 — live stale-run recovery wired into cleanup

- Windows Broker cleanup now acquires the established repository -> durable-state -> checkpoint-store locks, then checks the exact progress run ID/attempt, host, per-run owner token, PID, and OS process creation time.
- A verified checkpoint no longer blocks expendable telemetry cleanup merely because its pointer is active. The checkpoint-store lock still blocks cleanup while a watcher is actually active; checkpoint bytes and metadata are never included in the cleanup file list.
- A stopped owner process is reconciled to `interrupted` and a deterministic recovery event is appended. Mismatched owner tokens, legacy PID reuse ambiguity, host mismatch, access denied, unreadable metadata, and active processes remain fail-closed.
- `current.json` and `events.jsonl` are now retained. Cleanup removes only temporary telemetry files. Progress writes acquire the same durable-state lock to serialize with cleanup/recovery.
- The opaque execution owner token is propagated from the repository-locking controller to child progress writers and stripped from Dashboard current/event responses.
- Expanded Python and Windows integration tests for exact owner-token matching, stale-run recovery, checkpoint preservation, active repository/watcher locks, and progress-writer coordination. Exact-head CI is queued/in progress; results must be checked before this stage is accepted.

---

## 2026-11-26 — native state ownership and stale-run recovery foundation

- Created proposed ADR-025 to supersede the machine-service/PowerShell broker architecture after the replacement passes migration and target-host acceptance: `docs/architecture/ADR-025-native-autonomous-state-and-runner-ownership.md`.
- Confirmed the live failure mechanism in the existing Windows Broker: cleanup treats every present checkpoint as a blocker even when its watcher lock is free, and treats every non-terminal `current.json` status as an active run without proving the matching controller process is alive. It also deletes `current.json` on successful cleanup, which discards the latest projection instead of retaining an interrupted recovery record.
- Extended repository lock metadata to schema v2 with the owning process creation timestamp. Parent-process publication now validates PID plus creation time, run ID, host, and current OS lock ownership, preventing a reused PID from satisfying the parent guard.
- Added a pure, fail-closed run recovery classifier that distinguishes active, stale, unknown, and already-terminal progress. A stale decision requires matching run ID/attempt, released repository and checkpoint locks, a missing/reused exact owner process, and a terminal remote workflow (or an explicitly local run). Unknown process, host, or remote evidence remains blocked.
- Added regression tests for stopped non-terminal progress, active repository ownership, active checkpoint-watcher ownership, queued remote runs, unknown evidence, run-ID mismatch, and PID reuse.
- Work branch: `fix/autonomous-engineering-native-state-runtime-20261126`, based on the exact head of PR #878. Implementation is intentionally incomplete: the existing Windows/POSIX service broker and PowerShell provisioning have not yet been removed or altered. No host service, Runner, ACL, task, checkpoint, model, or user data was touched.

---

## 2026-11-26 — regression: duplicate pytest names in Autonomous Engineering Broker suite

- Comparing PR #872 against current main exposed five duplicate top-level test function names in `tests/test_autonomous_engineering_state_broker.py`. The base main file had no duplicate names.
- Python module loading overwrites an earlier function when a later function with the same name is defined. Those five earlier test bodies were therefore silently absent from pytest collection.
- Added `tests/test_autonomous_engineering_test_integrity.py` to reject duplicate top-level pytest names in this suite.
- Renamed the five repeated definitions with distinct `_repeated_regression` suffixes. No test body or assertion was deleted or weakened.
- Added the Gate A/B audit at `docs/AUTONOMOUS_ENGINEERING_GATE_A_B_AUDIT_2026-11-26.fa.md`.
- Fix branch: `fix/autonomous-engineering-state-fencing-20261126`; fix commit: `cee98e6c27395a4f4b42dd564706450497118fbb`; Draft PR #878 targets the modularization branch PR #877.
- Eight exact-head checks were queued at the time of this log entry. This entry does not claim CI success or Windows target-host acceptance.
- No task, checkpoint, workflow run, Runner, Broker, service, ACL, secret, repository variable, model, or user host state was changed.

## 2026-11-25 — ریشه‌یابی و اصلاح چرخهٔ عمر مدل موقت Ollama

- بررسی مستقیم کد و تست‌ها نشان داد `scripts/verify_ollama_context.ps1` ظرفیت Context را از RAM آزاد و metadata مدل محاسبه می‌کرد، اما به‌جای مدل موقت مختص یک اجرا، tag پایدار `<base>-codex-ctx` می‌ساخت و پس از Codex فقط allocation را دوباره بررسی می‌کرد؛ حذف مدل بعد از task وجود نداشت.
- `scripts/ollama_legacy_cleanup.py` نیز در حالت پیش‌فرض tagهای عددی `-codex-ctxN` را در تمام خانواده‌های مدل بررسی و حذف می‌کرد. چون این tagها شناسهٔ مالکیتِ اجرای جاری نداشتند، حذف خودکارشان می‌توانست به مدل‌های ساخته‌شده یا نگه‌داری‌شده توسط کاربر آسیب بزند.
- اصلاح در PR #872: هر اجرای workflow یک tag یکتا با context، run ID، attempt و nonce می‌سازد؛ شناسهٔ دقیق قبل از درخواست create در `GITHUB_ENV` ثبت می‌شود تا حتی شکست preflight نیز مسیر cleanup داشته باشد. مدل پایه باید همچنان نصب باشد.
- پس از task یا شکست، step دارای `always()` فقط همان tag را unload می‌کند، نبودن آن را در `/api/ps` تأیید می‌کند، tag پایه را دوباره بررسی می‌کند، سپس همان tag موقت را حذف و نبودنش را در `/api/tags` تأیید می‌کند. اگر مالکیت، context، unload یا وجود مدل پایه قابل اثبات نباشد، حذف متوقف می‌شود.
- مسیر diagnostic ویندوز نیز به همان lifecycle متصل شد. تشخیص internal variant در `run.py` برای نام‌های run-scoped گسترش یافت.
- پاک‌سازی legacy اکنون audit-only است؛ حذف tagهای قدیمی فقط با گزینهٔ صریح `--delete-confirmed-legacy` ممکن است. هیچ مدل پایه یا tag نامرتبطی هدف cleanup نیست.
- مهاجرت legacy settings اصلاح شد: هنگام ساخت chat profile جدید، variant داخلی به base tag تبدیل می‌شود؛ همچنین اگر chat profile موجود به‌اشتباه به tag موقت Codex اشاره کند، فقط suffix رزروشده حذف و base tag جایگزین می‌شود. کلید legacy و تمام مدل‌های معتبر موجود حفظ می‌شوند؛ suffix موقت حتی اگر از default مبتنی بر environment وارد تنظیمات شده باشد normalize می‌شود.
- تست‌های جدید برای run/attempt/context mismatch، مدل پایه، unload ناموفق، حذف تأییدنشده، idempotency و رد نام‌های legacy/unowned اضافه شدند. تست‌های workflow از قرارداد persistent به قرارداد temporary تغییر کردند.
- محدودیت باقی‌مانده: خاموش‌شدن سخت میزبان یا kill شدن کامل Runner ممکن است مانع اجرای step cleanup شود؛ در آن حالت tag run-scoped باقی می‌ماند و باید فقط با بررسی مالکیت پاک شود. این رفتار fail-closed است، نه پاک‌سازی کور.
- code head ثبت‌شده پس از اصلاحات `4857f411b38574e88e8662e09e1c2a94150b7ed4` است؛ Tests run `45627954707` هنوز jobهای اصلی Linux/Windows را در صف دارد؛ Browser E2E run `45627954623` و dependency audit run `45627954566` موفق شده‌اند؛ CodeQL run `45627954696` پس از rerun در صف است. نتیجهٔ pass کامل تا تکمیل همهٔ jobها ادعا نمی‌شود. نتایج CI مربوط به SHA قدیمی `583f482af18b2921225ce91ae1d3ebdc5d765aec` برای کد فعلی قابل استناد نیست. Windows target-host و پذیرش UI نیز pending هستند.
- هیچ مدل Ollama، تنظیم DB، سرویس، Runner، ACL، checkpoint یا دادهٔ میزبان کاربر توسط این تغییرات دست‌کاری نشده؛ هیچ PR merge نشده است.

---

## 2026-11-24 — Cache failed-run diagnostics during dashboard polling

- The runs endpoint already limited diagnostic reads to completed failed runs, but repeated dashboard polls could still re-read every failed run in the 100-run GitHub page.
- Added a bounded 60-second in-process cache keyed by workflow run ID, including negative results, with a 256-entry cap and expiry pruning.
- Added a regression test that calls the runs endpoint twice and proves the same failed-run diagnostic is read only once while the summary remains available.
- This cache is an optimization only; the protected State Broker remains the authoritative diagnostic store.
- Exact-head CI is required for the updated PR SHA; no target-host acceptance is claimed by this change.

---

## 2026-11-24 — PR #872 regression-harness correction and Resume idempotency follow-up

### Exact-head CI evidence
- Prior tested code head: `82c44e04d44f6366c307440175352fe847621781`.
- Browser E2E and dependency audit passed; Windows storage regressions passed. The full Linux and Windows test jobs failed, so the PR was not accepted.
- Failure causes traced from job logs:
  - Resume timeout test's fake `_run` treated the required `AUTONOMOUS_ENGINEERING_PAUSED=false` update as the workflow dispatch and failed before testing the ambiguous dispatch path.
  - The definitive CLI-launch error message did not explicitly tell the operator that retry is safe when `X-Retryable=true`.
  - A static workflow test searched for the removed `run_codex()` call instead of the current `result = run()` process boundary.
  - The retry prompt lacked the explicit worktree/checkpoint preservation sentence required by its regression.
  - Marker tests still expected any earlier marker in the body to invalidate a valid final-line marker, contrary to the final-nonempty-line contract.
  - Recovery tests reused an environment credential intentionally consumed by the first invocation.
  - Module-boundary assertions omitted the new `setStatusMessage` core API.
  - POSIX broker returned a generic blocker where Windows returned the specific reservation/grace blocker.
  - An obsolete autouse fixture still monkeypatched the removed in-memory grace variable, causing setup errors across otherwise unrelated dispatch-safety tests.
- No existing test was skipped or deleted. The obsolete fixture was removed because the durable broker, not an in-memory timestamp, is now the source of truth. Marker coverage was replaced with an explicit regression proving that only the final non-empty line is authoritative.

### Corrections on the PR #872 branch
- Corrected the resume-timeout fake to acknowledge the Pause=false variable update and then simulate an ambiguous workflow dispatch.
- Made a definitive process-launch failure explicitly retryable in its user-facing detail, consistent with `X-Retryable=true`.
- Updated static contract tests to assert the actual process boundary and the exported sticky-status API.
- Added the exact worktree/checkpoint preservation instruction to same-task Codex report repair.
- Updated marker tests for last-nonempty-line semantics and added a dedicated repeated/preceding-marker regression.
- Reinitialized the dedicated read-only recovery credential between independent test invocations.
- Removed the obsolete test fixture for `_LAST_DISPATCH_ACCEPTED_AT`; persistent State Broker reservation/grace remains authoritative.
- Preserved structured POSIX dispatch blockers so reservation-active and recently-accepted conflicts match the Windows broker contract.
- Added a fail-closed guard: an idle queue that is already unpaused cannot receive a second one-shot Resume dispatch. An existing active run may be unpaused without enqueueing a duplicate.

### Validation boundary
- The latest code head at this log update is `784b80abbe97e3f2bd3089d6e1e8c235abd2df0d`; exact-head tests, Browser E2E and dependency audit were queued. No success is claimed until all jobs finish on the final SHA.
- The actual Windows target-host acceptance, live Runner/Ollama/Codex, dispatch/pause/resume/cancel, crash/restart, checkpoint restore, manual accessibility and owner UI acceptance remain separate gates.
- PR #872 remains stacked on #870/#866. No merge, workflow dispatch/cancel, repository setting/secret change, task/checkpoint mutation, Runner/ACL change, database migration or user-data mutation was performed.

---

## 2026-11-24 — make Resume idempotent and fail closed

- Resume now uses the shared dispatch lock and a separate resume-acceptance timestamp; the manual dispatch route also checks the most recent Resume acceptance. This prevents a second workflow from being queued immediately after Resume.
- An already-active workflow is allowed to continue after Pause is cleared, without dispatching a duplicate. Definitive preflight/launch failures restore Pause; ambiguous outcomes retain a short no-retry window and require history inspection.
- Added regression coverage for lock contention, existing active runs, duplicate/cross-action dispatch, rollback, and unexpected status failures.

## 2026-11-24 — mainline regression preservation in stacked follow-ups

- The child branches are being reconciled with mainline PR #864 (serialized status refresh) and PR #867 (job-aware Cancel), both merged with exact-head CI green.
- #869/#870 remain stacked on parent branches #863/#866. Their base updates must be integrated before merge; current child exact-head CI and target-host validation remain pending.

---

## 2026-11-24 — replace the unprovisioned Runner CLI assumption with a dedicated read-only credential

### Follow-up audit and correction
- The prior intermediate fix used `gh auth token` inside the Windows Runner job. Reviewing `scripts/provision_autonomous_runner.ps1` showed that its `gh auth status` check runs in the elevated installer session, while a newly provisioned Runner normally runs as a separate generated non-administrator local account. The provisioning script does not copy or configure the installer's GitHub CLI login for that service identity.
- Therefore, assuming that the Runner service account has a persisted GitHub CLI credential was not valid for a fresh installation. That intermediate approach has been removed from the workflow.

### Current implementation
- The live post-concurrency Pause/Mode gate now reads `secrets.AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN`.
- This must be a fine-grained token restricted to this repository with **Variables: read** (and the standard repository metadata visibility needed to verify repository identity). It is used only for read-only GET requests; the existing `GITHUB_TOKEN` remains separate for workflow/controller operations.
- A missing secret, insufficient permission, invalid value, or failed repository verification blocks task start. The token is removed from the step environment after it is copied into the in-memory request header, and is not logged or persisted.
- Workflow contract tests require the dedicated secret and reject the previous Runner CLI token assumption.

### Required owner setup and validation boundary
- Before this workflow can execute, the repository owner must create the fine-grained read-only token and add it under **Settings → Secrets and variables → Actions** with the exact name `AUTONOMOUS_ENGINEERING_VARIABLES_TOKEN`. Do not paste the token into chat, code, issues, or logs.
- Exact-head Linux/Windows suites, Windows storage regressions, Browser E2E, CodeQL, dependency audit, and a target-Runner test of both live variable reads remain required. No exact-head pass is claimed here.
- No workflow was dispatched; no repository secret, Pause/Mode variable, task, checkpoint, PR, Runner, ACL, database, or user state was changed.

---

## 2026-11-24 — use an authorized Runner credential for live Actions-variable reads

### Root cause
- The post-concurrency Pause/Mode gate called the repository Actions Variables REST API with `github.token`.
- GitHub's documented `GITHUB_TOKEN` permission set does not include the repository `Variables` permission. The API's required permission for reading repository variables is `Variables: read`; adding `variables: read` to a workflow `permissions` block is not supported by the `GITHUB_TOKEN` workflow permission schema.
- Consequently, the new live gate could fail with an authorization response on every run, preventing the workflow from reaching the task controller. Treating that response as an unset variable would be unsafe; the gate must fail closed.

### Correction
- The live gate now obtains a short-lived-in-process token from the already authenticated GitHub CLI session of the Windows Runner service account using `gh auth token --hostname github.com`.
- That credential is used only for read-only repository identity and Actions-variable GET requests. The workflow's `GITHUB_TOKEN` remains separate for its existing narrowly scoped workflow/controller operations and is not used for variable reads.
- Added a workflow contract assertion requiring the Runner CLI token source and rejecting the old `github.token` Authorization path.

### Validation boundary
- This is a source/test correction on the stacked #870 branch. Exact-head Linux/Windows suites, Windows storage regressions, Browser E2E, CodeQL, dependency audit, and an actual Runner-account `gh auth token`/Variables API read remain required.
- If the Runner service account is not authenticated or cannot read repository variables, the gate fails closed and starts no task. No token is printed or persisted.
- No workflow was dispatched and no Pause/Mode variable, task, checkpoint, PR, Runner, ACL, database, or user state was changed.

---

## 2026-11-24 — align live-settings cycle assertions with the API call contract

### CI finding
- Exact-head tests on the #870 stack reported two failures in `test_next_cycle_dispatch_is_suppressed_by_live_scheduled_mode` and `test_next_cycle_dispatch_is_suppressed_by_live_pause`.
- The fake API records `(method, path, payload)`; the assertions still expected two-element tuples even though GET calls explicitly pass the default `payload=None`. The product behavior and call ordering matched the expected values.

### Correction
- Updated both expected call lists to include the explicit third `None` field. No product code or safety behavior was changed.

### Validation boundary
- A new exact-head test run is required. The previous run had 2 failing assertions, 2,601 passed, 15 skipped, and 78 deselected; the skips/deselections were unchanged repository markers and are not counted as passed.
- No workflow, repository variable, task, checkpoint, or durable state was changed by the test correction.

---

## 2026-11-24 — allow explicit Resume to reach the authoritative live Pause gate

### Root cause
- The Resume API clears the repository Pause variable and dispatches `resume_once=true`, but the first workflow admission step still checked the workflow-context `PAUSED` snapshot before the job entered the concurrency group.
- If that snapshot was stale and still `true`, the schedule gate skipped the explicit Resume before the newer live API check could run. This is especially relevant to one-shot Resume while scheduled mode is active.

### Correction
- The schedule gate now lets only an explicit `workflow_dispatch` carrying `resume_once=true` pass the stale snapshot-only Pause check.
- The live Pause/mode API gate after the concurrency group remains mandatory and authoritative. A still-active Pause, scheduled-mode mismatch, malformed setting, or API failure still prevents task start.
- Manual task dispatch while Pause is active remains rejected at the early gate.
- Added a workflow contract test and documented the boundary in ADR-024.

### Validation boundary
- Exact-head CI is required. The regression is static/workflow-contract coverage; runtime GitHub variable propagation is still verified by the live post-concurrency gate and target-host acceptance.
- No repository variable or workflow was dispatched by this source change. No task/checkpoint/durable state was modified.

---

## 2026-11-24 — apply live Pause/mode gate to recovered merged-PR chaining

### Root cause
- The normal completion path used `_dispatch_next_cycle_if_enabled()` to re-read the live execution mode and Pause flag before dispatching the next continuous cycle.
- The recovery path for a durable pending PR that had already been manually merged bypassed that helper and dispatched the next cycle unconditionally whenever the workflow's original `--mode` argument was `continuous`. A Pause or switch to scheduled mode made after that workflow started could therefore still queue a new run from the recovered-PR branch.

### Correction
- Reuse the same live mode/Pause gate after completing a recovered owner-merged PR.
- Added a parameterized regression for live scheduled mode, live Pause enabled, and continuous/unpaused mode; only the last case may dispatch.

### Validation boundary
- Exact-head CI is required. No workflow was dispatched by the test; GitHub API calls are mocked.
- No task, checkpoint, pending PR record, database, service, or user state was changed by this source update.

---

## 2026-11-24 — correct live settings admission regression expectations and diagnostics

### Exact-head CI findings
- The full Linux and Windows suites on the prior PR #866 head each failed the same three tests. Two cycle-dispatch tests asserted the pre-existing request count and omitted the newly required repository-identity GET before the live Mode/Pause reads.
- The recovery repository-access test exposed a real diagnostic gap: the repository verification helper propagated the raw GitHub 404 instead of returning the explicit fail-closed repository-verification error.

### Corrections
- Updated the cycle tests to assert the complete ordered API call sequence (repository identity, then live Mode; and repository identity plus Mode followed by repository identity plus Pause).
- Wrapped repository metadata API errors in the explicit “could not verify the configured repository” failure, preserving the original exception as the cause.
- Kept the actual access verification and fail-closed behavior intact; no test was removed, skipped, or weakened.

### Validation boundary
- The previous head had 3 failures in both full suites (2,596 Linux passes; 2,592 Windows passes). These fixes are on a new head and require fresh exact-head Linux/Windows full suites plus all other workflows.
- No task, checkpoint, workflow, repository variable, Runner registration, ACL, or durable state was modified.

---

## 2026-11-24 — verify cross-process workflow dispatch admission

### Audit result
- The API's in-process lock protects concurrent browser tabs in one local API process. Cross-process duplicate suppression is enforced by the schedule-gate's live GitHub workflow-run query and by the single-slot Runner concurrency group; manual dispatch is rejected before durable task persistence when another run is active or queued.
- The durable task writer independently rechecks active workflow runs while holding the shared cross-process state lock, so the schedule-gate is not the only guard.

### Regression
- Added a workflow contract test asserting the current-run exclusion, active-state set, manual-dispatch rejection, no-state-change message, and non-cancelling single-slot concurrency group.

### Validation boundary
- No extra dispatch lock or persistent admission marker was added: it would duplicate the authoritative workflow and durable-state guards without improving the single-slot safety contract.
- Exact-head CI is required.

---

## 2026-11-24 — fail closed when GitHub 404 may mean repository access is missing

### Root cause
- The live Pause/Mode readers treated any HTTP 404 from the repository-variable endpoint as an intentionally absent variable. GitHub can also return 404 when a token cannot access a private repository, so this could incorrectly default to `continuous` and `unpaused`.

### Correction
- The workflow now verifies repository metadata and exact `full_name` using the same token before reading variables. A repository-access failure stops the job; only a subsequent variable-specific 404 receives the documented default.
- The recovery coordinator performs the same repository identity check before calling the live variable readers.
- Added a regression proving an inaccessible repository cannot be mistaken for an unset execution-mode variable.

### Validation boundary
- No workflow was dispatched and no repository variable or durable task/checkpoint state was changed.
- Exact-head Linux/Windows tests and workflow CI are required.

---

## 2026-11-24 — align live repository-variable tests with the shared PowerShell reader

### CI findings
- The workflow now uses a reusable `Get-LiveRepositoryVariable` helper with a dynamic variable-name URL, so static tests that required literal endpoint strings or prohibited all `actions/variables` references were stale.
- The recovery coordinator reports `Recovery failed closed`; its test expected the different phrase `Recovery fails closed`.

### Corrections
- Workflow tests now assert the helper, the exact Pause/Mode variable names passed to it, and the fail-closed read contract.
- Recovery tests assert the actual message and verify that Pause/Mode are re-read after backoff as well as before it.

### Validation boundary
- These changes update test contracts only. The live variable reader remains after concurrency admission, and non-404 API failures still block task execution.
- Exact-head CI must be rerun.

---

## 2026-11-24 — align live-pause workflow tests with the current policy boundary

### CI findings
- The new workflow contract test called `_read()`, a helper that does not exist in `tests/test_autonomous_engineering.py`. It now reads the workflow from the repository root using `Path`.
- The recovery workflow intentionally delegates live Pause and execution-mode reads to the trusted Python recovery policy; its workflow YAML does not inject stale `EXECUTION_MODE` or `PAUSED` snapshots. The test now asserts the API-backed policy functions and their fail-closed settings reads instead of requiring obsolete environment variables.

### Validation boundary
- These are test-contract corrections; the runtime policy remains API-backed and fail-closed.
- Exact-head Linux/Windows tests and workflow CI must pass before acceptance.
- No workflow was dispatched and no repository variable or durable task/checkpoint state was changed.

---

## 2026-11-24 — suppress continuous chaining when live Pause or mode changes

- A task can finish and receive owner merge after the Pause or execution mode changed while it was running. The cycle controller previously used the workflow-start mode snapshot to decide whether to dispatch the next cycle.
- The post-merge chaining path now re-reads live execution mode and Pause immediately before dispatch. It suppresses the next cycle if mode is scheduled, Pause is active, or either setting cannot be verified.
- Automatic chaining does not set resume_once; therefore a stale continuous snapshot cannot turn an explicit one-shot resume into an ongoing chain in scheduled mode.
- Added tests for scheduled mode, active Pause, API failure, and successful chaining only when live mode is continuous and unpaused.

---

## 2026-11-24 — mark explicit resume separately from automatic workflow chaining

- Scheduled mode must allow an owner-requested one-shot resume without allowing a continuous-mode workflow snapshot to create an automatic chain.
- Added the boolean workflow_dispatch input resume_once. The application Resume endpoint sets it explicitly; cycle chaining and recovery dispatches do not.
- The live workflow gate and cycle controller now allow an empty workflow_dispatch in scheduled mode only when resume_once is true. Manual tasks remain allowed; push/schedule and recovery attempts are blocked.
- Added regressions for one-shot resume, unmarked empty dispatch rejection, and manual-task admission in scheduled mode.

---

## 2026-11-24 — recheck live execution mode across queued automatic and recovery runs

### Root cause
- The execution-mode repository variable was passed through workflow context to both the main and recovery workflows. A run queued behind concurrency could therefore use the old continuous/scheduled value after the owner changed the setting.

### Correction
- The main workflow's post-concurrency admission gate now reads both live Pause and execution-mode repository variables. In scheduled mode, queued push/schedule runs and automatic recovery attempts are skipped; explicit manual tasks and a one-shot resume dispatch remain allowed.
- The cycle controller rechecks both values after acquiring the repository execution lock and before durable-state recovery/task start.
- The recovery coordinator reads live mode and Pause before classifying a failure and again after backoff immediately before dispatch. It no longer consumes workflow-context mode/Pause snapshots.
- Missing Pause variable defaults false; missing mode variable defaults continuous. All other API failures and invalid values fail closed.
- Added regression coverage for mode changes during recovery backoff and for controller admission after the repository lock.

### Validation boundary
- Exact-head Linux/Windows CI and the Windows PowerShell parser test remain pending. No workflow was dispatched and no repository variable was changed.

---

## 2026-11-24 — recheck live Pause at controller and recovery admission boundaries

### Root cause
- A live workflow-step check still left a narrow interval before the Python controller acquired the repository execution lock and entered task recovery.
- The automatic recovery coordinator previously relied on a PAUSED value passed through workflow context, and could wait through backoff while Pause changed.

### Correction
- The cycle controller reads the current repository Actions variable after acquiring the repository execution lock and before calling run_cycle.
- Recovery reads the live variable before classifying the failed run and again after backoff immediately before workflow dispatch.
- Missing variable (HTTP 404) means default false. Other API failures and malformed values fail closed.
- Recovery no longer receives a PAUSED snapshot in its workflow environment.
- Added unit tests for the controller lock ordering, missing-variable default, API failure, and Pause activation during recovery backoff.

### Validation boundary
- Exact-head Linux/Windows CI and Windows PowerShell parser validation remain pending.
- No task, checkpoint, workflow run, or repository variable was modified by these checks.

---

## 2026-11-24 — write the live Pause output without a PowerShell 5.1 BOM

- The live Pause workflow step now appends its output using .NET UTF-8 without BOM. This avoids PowerShell 5.1 `Out-File -Encoding utf8` potentially prefixing the first GitHub Actions output key with a BOM.
- Added a workflow contract assertion for the BOM-free writer.

---

## 2026-11-24 — read the live safe-pause flag after workflow concurrency admission

### Root cause
- The pre-task pause step used `vars.AUTONOMOUS_ENGINEERING_PAUSED`, which is a workflow-context snapshot. A run queued behind the job-level concurrency group could therefore observe the value from when that run was created, not a pause change made while it waited.
- The step was named as a recheck but did not fetch the current repository variable.

### Correction
- The pre-task gate now reads the repository variable through the GitHub Actions Variables API after the `codex` job has acquired its concurrency slot.
- An absent variable (HTTP 404) retains the documented default `false`; malformed values, authorization failures, rate limits, and network/API failures stop the job before a new task starts.
- The existing task execution step remains conditional on the live gate output.

### Validation boundary
- Added a workflow contract regression asserting that the live API read occurs after the concurrency declaration and that all non-404 read failures fail closed.
- Exact-head CI is required. The remaining race between the final API read and the actual task start is bounded to that short interval; this check closes the much larger queued-run stale-snapshot window.
- No workflow was dispatched and no task/checkpoint state was changed by this source update.

---

## 2026-11-23 — State Broker startup diagnostics and Ollama legacy cleanup

### Findings
- The local readiness API collapsed named-pipe failures into the generic `StateBrokerError` type, hiding fixed diagnostics such as a missing local service (WinError 2). Only the broker client's bounded diagnostic text is now exposed; unrelated exception text remains type-only.
- The elevated PowerShell provisioning process runs as a separate UAC child, so its failure details were not reliably available in the parent Python console. The installer now writes a transcript to `%ProgramData%\\PersonalAIAssistant\\Logs\\state-broker-setup.log`, and startup reports that location.
- If the installer exits successfully but the broker pipe/health check still fails, startup performs a bounded direct health probe and reports safe health fields or a bounded IPC error.
- Ollama legacy cleanup used POST against `/api/delete`, which returns HTTP 405. It now uses HTTP DELETE with an exact regression assertion. Existing guards continue to preserve base/stable tags, loaded variants, and tags without the generated `num_ctx` marker.
- Recovery diagnostics now distinguish schedule admission, preflight, and postcondition failures without changing the no-duplicate-dispatch policy.

### Safety and validation boundary
- No local Ollama models, Runner services, task/checkpoint files, or durable state were changed by these source updates.
- The installer continues to fail closed if a Runner worker is active; target-host execution and inspection of the generated transcript remain required before declaring the local Broker ready.

---

## 2026-11-23 — exact-head CI green for Autonomous Engineering UI resilience

### CI evidence
- Source code SHA: `d993038033d5d15cca4a4a6c63c979c081c89aad`.
- Ubuntu full suite: 2,555 passed, 14 skipped, 78 deselected (285.03s).
- Windows full suite: 2,550 passed, 19 skipped, 78 deselected (677.79s).
- Windows storage regressions: all steps passed, including PowerShell parsing, .NET Framework Broker compilation, recursive ACLs, live LocalService named-pipe client, Windows identity portability, checkpoint/lock and SQLite recovery.
- Browser E2E: passed; UI route and six modules returned HTTP 200; zero browser console errors, page errors, failed requests, or unexpected HTTP errors. Artifact #14797757907, SHA-256 `11fea6cbd0107a57634c6e5af7300f4a0df5fa2e3c1d953f72d4a68a412d3261`.
- CodeQL and dependency audit passed; Python bootstrap passed on Windows, Ubuntu, and macOS.
- Temporary verification PR #847 was closed after the exact-head workflows passed; its branch was retained. Canonical PR #846 remains Draft.

### Remaining acceptance
- CI validates repository behavior, not the user's Windows installation. Non-admin startup/UAC, existing protected Runner registration, no-Runner bootstrap, local UI status, real Ollama/Codex and real workflow dispatch remain owner-run acceptance gates. No task, Runner registration, checkpoint, database, or local ACL was modified during CI.

---

## 2026-11-23 — keep the local dashboard available when runtime prerequisites fail

### Root cause
- Startup treated Python dependencies, the machine State Broker, and Ollama as one fatal prerequisite block. If Ollama was installed but unavailable, model preparation failed, or the Broker could not be repaired, run.py returned before Uvicorn started. The user could not open the UI to inspect readiness or recover the runtime service.

### Correction
- Python environment/dependency failures remain fatal because the application cannot import without them.
- Broker and Ollama readiness are checked independently. A missing/unavailable runtime service is recorded and normal startup continues in limited mode so the local UI can report readiness and diagnostics.
- --check-only remains strict and returns exit code 2 when any runtime prerequisite is unavailable; it never starts Uvicorn.
- Added tests proving limited-mode UI startup and strict check-only behavior.

### Evidence boundary
- This is a startup contract change, not proof that Ollama or the Runner is running. Exact-head CI and Windows target-host UI acceptance remain mandatory.

---

## 2026-11-23 — UI-originated correlation ID through dispatch and timeout

### Root cause
- The API already generated/propagated a correlation ID, and the workflow stored it with run/job/progress/task-owner records, but the browser request helper did not send an ID before dispatch. If the response was lost or timed out, the UI could not show the identifier needed to find a possibly accepted run.

### Correction
- Generate a cryptographically random 32-character lowercase hexadecimal ID in the UI core for every API request, using `crypto.randomUUID()` or `crypto.getRandomValues`.
- Send it as `X-Correlation-ID`; retain it from success/error responses and expose it in timeout and ambiguous network errors.
- Add browser regressions for manual dispatch round-trip, timeout, and network failure, plus a module contract test.

### Evidence boundary
- This closes the browser-originating correlation gap in code, but exact-head Browser E2E/full CI and a real target-host dispatch are still required. The PR remains Draft; no dispatch, task, or user state was created during this source-only change.

---

## 2026-11-23 — Runner-independent Windows state broker bootstrap

### Root cause
- The core dashboard bootstrap delegated broker installation to a Windows script that required exactly one registered GitHub Runner service and readable `.runner` metadata. This made an optional remote execution capability a hard prerequisite for the local UI and caused protected registration metadata to block broker repair.
- The previous ACL reconciliation stopped only the selected Runner listener. With multiple installed Runner services, an unselected listener could start a worker during shared-state ACL mutation. A stop-wait timeout could also leave a service stopped because it was recorded for restart only after the wait completed.

### Correction
- Broker installation now accepts zero or more Runner services. It resolves each installed service identity from `Win32_Service.StartName`, without opening `.runner`; no Runner means LocalService alone is granted Modify access.
- All discovered Runner listeners are stopped before ACL mutation and active workers are checked again. Stopped services are recorded immediately after Stop-Service succeeds, before waiting for the Stopped state, so the finally block can restart them after a wait timeout.
- An unresolvable Runner executable path or an invalid explicit `RunnerRoot` fails closed before ACL changes. No broad Users/Everyone ACE is introduced and no task/checkpoint data is deleted.
- Added Windows portability and bootstrap regression assertions, including no-Runner readiness and duplicate Codex completion-marker rejection.

### Evidence boundary
- PR #846 is Draft on a dedicated branch. Exact-head tests, Browser E2E, CodeQL, dependency audit, PowerShell parsing, broker compilation, ACL checks, and live broker checks are required on the final SHA.
- A first exact-head Windows storage run exposed an outdated static assertion that still expected the removed `$runner.Service.StartName` expression. The test was updated to assert the new service-discovery contract; that failed run is not counted as passing evidence.
- No Windows target-host Runner, Ollama, Codex, local UI, user task, checkpoint, database, or ACL was changed during this repository-only pass. Target-host acceptance remains open.
- The current code does not yet prove ACL drift detection when the broker health probe is already successful; this remains a documented follow-up risk rather than a claimed fix.

---

## 2026-11-22 — Autonomous Engineering UI inventory و hardening

- PR #837 با head 80c126734123a5e84596d320ff625278495764e0 در main با squash commit 9d97d2e3fa8f72429e6bb5510192ba70a6d376d8 ادغام شد؛ Linux 2511/14/69 و Windows 2509/16/69، Windows storage، Browser/dashboard smoke، Docker sandbox، CodeQL و dependency audit موفق.
- #819 و #821–#826 به‌عنوان source PRهای #837 بسته شدند؛ branchها حفظ شدند. #820/#834 در #836 حفظ و بسته شدند. #833/#835 به علت CI شکست‌خورده بسته شدند. تنها PR باز #836 است.
- Inventory کنترل‌ها، APIها، state owner و transition در docs/UI_AUTONOMOUS_ENGINEERING_INVENTORY_2026-11-22.fa.md ثبت شد.
- Windows broker cleanup پیش‌تر repository lock را enforce نمی‌کرد؛ #836 lock order را در خود broker اعمال می‌کند. metadata قفل به offset یک منتقل و parent publisher guard اضافه شده است.
- request helper مقدار options.timeoutMs را نادیده می‌گرفت؛ اصلاح و browser regression در head جدید اضافه شد. workflow اکنون trace ZIP، screenshot و console/network diagnostics را artifact می‌کند.
- head قبلی #836 با Linux 2491/14/77، Windows 2489/16/77، Browser E2E، Windows storage، CodeQL، Analyze و pip-audit سبز بود. head جدید exact CI pending است.
- correlation ID تا run/job/task و target-host Windows/ACL، Ollama/Codex، crash/restart، restore/rollback و owner acceptance هنوز اثبات نشده‌اند. هیچ task/checkpoint/database/ACL حذف نشده و workflow فعال main لغو یا دستکاری نشده است.

---

## 2026-11-21 — AI-learning watchdog obeys the feature gate

### Root cause
- The maintenance caller in `app/main.py` already checks `AI_LEARNING_ENABLED`, but `browser_automation.recover_orphaned_runs()` had no independent guard. An accidental internal call could therefore initialize the separate AI-learning store and inspect/dispatch persisted runs while the optional feature was disabled.
- Every no-op `idle` poll was written as an `orphaned_run_watchdog_recovery` event, producing a misleading heartbeat every 30 seconds even when no run was recovered.

### Correction
- Enforce `config.is_enabled()` at the recovery operation boundary, before process identity work or database initialization. Disabled returns `{"status":"disabled","active":false}` without touching the store, leases, workers, or event log.
- Suppress event-log writes for `idle` polls; keep logging non-idle outcomes and actual recovered run IDs.
- Make worker-recovery tests explicitly set the feature flag on in their isolated fixture, and add regressions for disabled direct calls, silent idle checks, and disabled maintenance callers.

### Evidence boundary
- The supplied log proves that the running process reached the recovery function and recorded an idle result. In the reviewed `main` source, the maintenance caller invokes it only when `AI_LEARNING_ENABLED` evaluates true; the effective process environment was not available from that log alone.
- `GET /api/ai-learning/status` reports the effective `enabled` flag. The subsystem now defaults to enabled; setting `AI_LEARNING_ENABLED=0` explicitly disables it. Restart the server after changing the environment.
- No course, run, lesson, database, or user data was modified. No merge or deployment is performed.

---

## 2026-11-21 — Autonomous engineering UI feature isolation

### Root cause
- The autonomous engineering console had one JavaScript file coupling transport, status polling, task dispatch, model setup, run log/cleanup, and progress chart rendering. This increased the blast radius of UI errors and obscured feature ownership.
- Status single-flight mutation handoff and run-history request sequencing existed, but were embedded in the monolith and lacked an enforced dependency/selector contract.

### Correction
- Split the console into a transport core, status/readiness owner, action/control owner, run-history/log/cleanup owner, and progress/chart owner.
- The page loads feature modules in dependency order. Each module publishes a frozen version-1 contract and owns local handlers/state. The remaining orchestrator is a 26-line startup and polling scheduler.
- Preserve request timeouts, ambiguous-dispatch handling, status single-flight/mutation refresh, run-history sequencing, and progress refresh queueing.
- Pending durable blockers are shown with safe labels derived from broker markers; task contents and local paths remain private.
- Added architecture, dependency-order, selector-contract and regression tests.

### Validation boundary
- This UI refactor does not change workflow admission, persistence, lease ownership, or the Broker protocol.
- Exact-head full tests, Browser E2E, dependency audit, CodeQL and Windows storage regressions remain required.
- No live Runner, task state, checkpoint, database, or user data was changed. No merge or deployment is performed.

---

## 2026-11-21 — Preserve rejected learning evidence (P0)

### Confirmed defect
- In `app/knowledge_lifecycle.py::validate_candidate_with_models`, the all-contradictory review branch deleted `learning_source_text` and unverified `knowledge_items`, nulled `learning_jobs.assessment_json`, and blanked candidate content, source URLs, quality report, and test plan.
- A valid negative review therefore destroyed evidence required for audit and later recovery. A prior regression encoded that destructive behavior as the expected contract.

### Correction
- Contradictory review now changes lifecycle status and blocks promotion without deleting retained source text, assessments, candidate content/provenance, test plan/results, or immutable review history.
- Terminally rejected candidates are stopped before new source-fetch/model work; stale candidate hashes are rejected before evidence writes.
- Hash-invalid content remains available for read-only audit, while review/test/promotion remain fail-closed.
- A dry-run-by-default repair utility restores content only from a surviving durable lesson with an exact SHA-256 match, and metadata only from independently retained evidence. It never fabricates missing fields.
- Added tests for contradiction preservation, terminal-state checks, read-only integrity mismatch, dry-run non-mutation, exact-hash recovery, mismatched-hash non-substitution, and refusal to initialize a missing database.

### Safety and validation
- The repair utility was not run against any user database. It defaults to dry-run; `--apply` requires explicit owner action.
- This PR is stacked on the autonomous UI reliability PR so both sets of Browser E2E regressions remain present. No merge, deployment, migration, or database operation was performed.
- Exact-head full tests, Browser E2E, Docker sandbox, Windows storage, Dependency Audit, CodeQL, and architecture checks remain required. Target-host and human acceptance gates remain separate.

---

## 2026-11-21 — Windows state broker LocalService pipe ACL

### Root cause
- The broker service runs as NT AUTHORITY\\LocalService (SID S-1-5-19), but the protected named-pipe ACL did not grant that service identity the `CreateNewInstance` right. `ReadWrite` alone is insufficient for the service to create named-pipe server instances.
- The previous live integration gate could be satisfied by a surviving worker even if another worker repeatedly failed. The worker loop already records opt-in diagnostics, but the integration test did not reject a non-empty diagnostic log.

### Correction
- Added a least-privilege ACE for LocalService with `CreateNewInstance | ReadWrite`. The network-logon deny ACE, Authenticated Users client ReadWrite ACE, and existing LocalSystem/Administrators FullControl ACEs remain unchanged. LocalService receives no FullControl grant.
- Strengthened the real Windows service integration test to fail when any worker exception is present in the opt-in diagnostic log.
- Added source-level regression tests for ACL ordering/rights and worker-diagnostic enforcement.

### Validation boundary
- This branch requires exact-head Windows live LocalService service tests, full suite, Browser E2E, dependency audit, and CodeQL.
- The integration test is CI evidence, not target-host acceptance. The owner’s Windows service identity, named-pipe access, and restart/ACL behavior still require acceptance on the actual target host.
- No state directory, task, checkpoint, database, or existing user data was modified.
- No merge or deployment is performed by this change.

---

## 2026-11-21 — Autonomous dashboard stale-response recovery

### Root cause and evidence
- A review of `app/static/autonomous-engineering.js` found two independent last-response-wins defects. `refreshRuns()` applied every completed response without checking whether a newer status/run refresh had started. `refreshProgress()` returned immediately when another request was in flight, silently dropping changes to the selected period or date range.
- The failed autonomous job `44869748773` is not retrievable from the current Actions API connection. Its recovery workflow `44869862321` did retrieve the trigger classification and reported `ADMISSION_REJECTED`: the triggering run failed during durable manual-task persistence, not during Codex task execution. Recovery dispatched no duplicate run and preserved the existing pending task, owner, and checkpoint. The original PowerShell exception details remain unavailable; no specific throw site is asserted.

### Corrective change
- Run history and status rendering now share a monotonically increasing generation. A delayed full-history response or error is ignored after a newer status snapshot or history refresh has begun.
- Progress refreshes now coalesce into a single-flight queue. A new period/date selection is retained while the previous request completes, stale responses are discarded, and only the newest selection is allowed to update the chart and metrics.
- The console reports the exact durable blocker categories returned by the broker while keeping task contents and machine paths private.
- Added Chromium regressions that deliberately hold an older request, issue a newer selection/refresh, and then release the stale response out of order; another test checks pending-task blocker visibility and safe resume availability.

### Validation boundary
- Focused queue/dispatch/recovery Python tests passed locally; Python compilation and JavaScript syntax checks passed.
- Browser regressions are added but not yet executed locally because the Playwright Chromium binary could not be downloaded in this environment (DNS resolution failure). Exact-head GitHub Browser E2E and full CI remain required.
- No pending task, runner-owned state, checkpoint, user database, or main-branch content was changed. The existing durable-task safety refusal remains in place; this change does not abandon or overwrite prior work.
- Target-host Windows UI, service/ACL, live Runner/Ollama/Codex behavior, and human accessibility review remain unverified.

---

## 2026-11-17 — Automatic Playwright provisioning and autonomous-cycle timing

### Root cause
- AI-learning browser automation treated Playwright and system Chrome as operator-installed prerequisites. It only searched a small set of fixed Chrome paths and returned a manual installation/path instruction when either dependency was missing.
- The autonomous engineering workflow grouped Codex inference, the full local verification suite, PR publication, and exact-head GitHub checks inside one PowerShell step. Its duration therefore did not identify which operation dominated a long run.

### Corrective change
- Added a shared browser-runtime provisioner that installs Playwright into the active Python interpreter when absent and installs the Playwright-matched Chromium when no system Chrome is found.
- AI-learning startup now schedules provisioning in a background thread only when the feature is enabled. Browser tasks also ensure their dependencies on demand, including the legacy CDP browser-learning worker. Existing system Chrome and the explicit AI_LEARNING_CHROME_PATH override remain supported.
- Added process-fork lock resets and deterministic tests for missing-package installation, Chromium installation/reuse, fallback selection, and background startup.
- Added explicit elapsed-time logging around Codex attempts, each local verification command, PR publication/exact-SHA CI waiting, and the complete controller cycle. This records the real bottleneck without removing required tests or security checks.

### Validation boundary
- Focused regression tests were added for the new provisioning and timing behavior. They are not yet considered passed until exact-head CI completes.
- No user browser profile, database, existing browser installation, or application data is deleted or overwritten. First-run downloads use the active interpreter and Playwright's own browser-cache resolution.

---

## 2026-11-15 — Remove the remaining module-time psutil dependency from the Windows controller import graph

### Root cause
- The first import-isolation fix deferred `psutil` in `autonomous_engineering_process_group.py`, but exact-head CI exposed a second eager import in `autonomous_engineering_codex_runner.py`.
- `autonomous_engineering_progress.py` imports `autonomous_engineering_codex_config.py`, which imports `capture_parent_chain` from the Codex runner at module load time. The runner's top-level `import psutil` therefore still blocked controller startup before project dependencies were installed.
- The failing regression provided direct evidence: the import chain reached `autonomous_engineering_codex_runner.py:17` and failed while importing `psutil`. The later absolute-import fallback then obscured the original dependency failure with a secondary module-resolution error.

### Corrective change
- Defer `psutil` loading in the Codex runner until `capture_parent_chain()` or `parent_chain_is_alive()` actually performs process-identity inspection.
- Preserve process identity, PID-reuse, timeout, and descendant-cleanup behavior; missing runtime dependency now produces an actionable error at the operation that requires it.
- Extend the subprocess import-isolation regression to import the Codex runner as well as the process-group helper and progress controller.
- Update runner tests to patch the lazily loaded psutil module rather than depend on a module-level import.

### Validation boundary
- The prior exact-head run had 2,254 passing tests and one failure in the new import-isolation regression. The Windows storage regressions, dependency audit, Browser E2E, and CodeQL passed.
- This follow-up is not verified until focused tests and all exact-head GitHub checks pass.
- The durable pending-task record and owner metadata remain untouched. No local Windows Runner, Ollama, Codex sandbox, or human UI test is claimed.

---

# Engineering Continuity Log

## 2026-11-18 — Checkpoint-aware State Broker and dashboard admission

### Root cause
- The pending-work operation counted only task, owner, PR, and cleanup markers. A worktree checkpoint could remain recoverable while the dashboard reported no pending work and accepted a new task.
- The protected state directory intentionally denies direct access even to an interactive administrator. The UI had no safe status operation for checkpoint metadata, encouraging manual filesystem inspection.
- The checkpoint selector relied on the newest timestamp. After clearing the current snapshot, an older retained snapshot could become active again.
- A bare TASK_BLOCKED marker passed report validation even when the explanation was empty; the saved diagnostic then had no actionable detail.
- The API queried storage health and pending-work status in separate executor jobs and the dispatch endpoint performed another read, allowing inconsistent snapshots and unnecessary executor pressure.

### Corrective change
- The controller publishes an atomic, path-free checkpoint index with explicit active/inactive states after the patch and metadata are complete. It validates run/task identity, base SHA, timestamp, and patch byte count. Clearing a checkpoint deactivates the exact pointer before deleting only that checkpoint; historical snapshots are retained and an inactive pointer prevents stale reactivation.
- Windows Named Pipe and POSIX Unix-domain-socket brokers expose the same verified summary. They do not return patch content or filesystem paths. An active or unverified checkpoint blocks new manual tasks and progress cleanup; an unverified pointer also blocks resume. Broker reads consume the atomic pointer and do not wait on the watcher's lifetime lock.
- The UI now displays the persisted task/checkpoint state. It leaves empty dispatch available to resume a verified checkpoint while disabling new manual tasks; an unknown or inconsistent status disables dispatch.
- The API reads broker health and pending work through one bounded status probe and reuses that snapshot for admission.
- A marker-only TASK_BLOCKED report is treated as invalid and the same task is retried with explicit evidence requirements. A substantive explanation is preserved in the existing bounded, redacted run diagnostic.
- Regression coverage now exercises active/inactive/corrupt checkpoint pointers, path-free broker results, cleanup refusal, dashboard/API admission, and live Windows named-pipe behavior.

### Portability boundary
- Human account names, group names, home directories, and fixed hardware identifiers are not part of the dashboard contract. Windows and POSIX use platform-specific IPC/locking adapters behind the same broker API; those operating-system primitives are not removed or emulated.
- Model/context selection remains runtime-driven from Ollama metadata and detected resource limits. The current self-hosted autonomous coding workflow still targets its configured Windows Runner/sandbox; this change does not claim that the Codex Runner workflow itself is already Linux/macOS portable.

### Validation boundary
- The branch is awaiting exact-head CI. No Python suite, Windows service integration, browser test, dependency audit, or CodeQL result is claimed until GitHub reports it against the final commit.
- No user data, protected state, checkpoint patch, account ACL, or main branch content has been deleted or modified by this work.

---


## 2026-11-14 — PR #757 follow-up: controller-owned POSIX Codex process group

### Root cause
- The original POSIX process group was created by the Codex runner itself. If that runner crashed while its progress owner remained alive, the owner did not know the group ID and could start a retry while descendants remained.
- The owner-loss monitor was still necessary for the opposite failure: if the progress owner died, the runner had to terminate the inherited tree itself.

### Corrective change
- Added autonomous_engineering_process_group.py as the shared POSIX process-group termination/drain contract.
- Treat a broken owner output pipe as an ownership-loss signal. The runner now kills its inherited group even if the pipe failure arrives before the next parent-ancestry poll; stderr diagnostics are best-effort so they cannot block cleanup.
- The progress owner starts the Codex supervisor in a dedicated session/process group. Codex inherits the same group through --parent-group-managed.
- When the supervisor exits, progress sends SIGTERM, waits, escalates to SIGKILL, and confirms no live non-zombie members remain before returning.
- If the progress owner disappears, the Codex runner detects the missing owner ancestry and kills its complete inherited group.
- The command runner and direct Codex runner reuse the shared process-group helper; cleanup behavior is no longer duplicated across modules.
- Added regressions for supervisor crash while owner is alive, direct owner draining after runner exit, and owner exit while the runner is blocked forwarding a large output chunk.

### Validation boundary
- Exact-head CI is required for the new POSIX and Windows owner-bound tests. No target host, Runner, Codex, Ollama, or autonomous service was started; durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: controller owns the Windows Codex job

### Root cause
- The prior Windows design duplicated an inner Job Object handle into the progress owner so descendants would die when that owner exited. If the Codex supervisor crashed while the progress owner remained alive, the owner retained the handle but could not terminate the job before starting a retry.
- This left a possible overlap between a crashed supervisor's descendants and the next Codex attempt.

### Corrective change
- Moved the production Windows Job Object to autonomous_engineering_progress.py, the process that directly owns the Codex supervisor.
- The progress process starts the supervisor suspended, assigns it to the kill-on-close job, then resumes it. Codex and all descendants inherit job membership.
- The runner receives --parent-job-managed and does not create a second job. When the supervisor exits, the progress owner drains the job; residual descendants are terminated and the owner waits for the Job Object to become signaled before returning.
- If the progress owner crashes, its final Job Object handle closes and the OS terminates the complete tree. Assignment failure explicitly kills/reaps the suspended wrapper.
- Added a Windows regression that crashes the supervisor after spawning a child and verifies the child is gone while the progress owner is still alive.

### Validation boundary
- Exact-head CI is required. No target Runner, Codex, Ollama, or autonomous service was started; durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: wait for process-tree drain

### Additional root cause
- The first process-tree supervisor sent termination signals and closed Job Objects, but those operations initiate asynchronous shutdown. The controller could return and release its repository lock before every descendant had actually exited.
- On Windows, a process created suspended but not successfully assigned to the Job Object was outside the job's kill-on-close boundary; merely closing the job would leave that suspended process alive.

### Corrective change
- Added a bounded Windows Job Object wait using the Job Object's signaled state. The controller now terminates any remaining job members and waits for the object to become signaled before returning.
- POSIX cleanup now waits for all live (non-zombie) members of the owned process group, escalates from SIGTERM to SIGKILL, and fails closed if live members remain after the cleanup deadline.
- Windows assignment-failure cleanup explicitly kills and reaps a child that never entered the Job Object.
- Added tests for synchronous POSIX descendant shutdown, Windows Job Object drain before return, and suspended-child cleanup after assignment failure.

### Validation boundary
- Exact-head CI is required for these changes; earlier green CI applies only to the preceding commit and is not evidence for this follow-up.
- No target-host process, Runner, or autonomous service was started. Durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: controller command process-tree ownership

### Root cause
- The first timeout implementation bounded `subprocess.run` but relied on its direct-child termination behavior. That does not guarantee termination of grandchildren on Windows or POSIX.
- A child process could therefore continue writing after a test/validation command timed out and the controller unwound its repository lock. A command that exited successfully could also leave a background descendant alive.

### Corrective change
- Added `scripts/autonomous_engineering_command_runner.py` as a focused process-tree execution boundary for all controller commands.
- Windows commands are created suspended and assigned to a kill-on-close Job Object before they can spawn children; failure to establish the Job Object is fail-closed.
- POSIX commands run in a dedicated process group; the group is terminated on timeout and after the direct command exits, preventing background descendants from surviving the command.
- Kept the existing default/test/PR-validation deadlines and timeout diagnostics. No command can silently fall back to direct, unowned subprocess execution.
- Added regressions for descendant cleanup on timeout, descendant cleanup after a successful parent exit, and timeout argument validation.

### Validation
- Exact-head CI is required for this follow-up. No target-host command execution or Runner activation was performed.
- Durable Pause remains enabled; no task/checkpoint data, host configuration, Runner identity, ACL, or merge state was changed.

---


## 2026-11-14 — PR #757 follow-up: bounded task retries and command deadlines

### Root cause

- The Codex invocation had a 30-minute deadline, but `scripts/autonomous_engineering_cycle.py` restarted the same task inside an unconditional `while True` after Codex failure, a missing completion marker, local test failure, or exact-head CI failure.
- The only total limit was the six-hour GitHub Actions job timeout. Three or more failed Codex sessions could therefore consume most of a runner window, and the task could repeat again in the next recovery run.
- Controller subprocesses (including test and validation commands) also used `subprocess.run` without per-command timeouts.

### Corrective changes

- Added a small, pure `RetryPolicy` module with a maximum of two Codex attempts and a two-hour per-run task budget. The first exhausted limit stops the current run.
- Budget exhaustion does not clear the task, branch, pending PR state, or checkpoint. The existing recovery workflow resumes the same task in a later run; no new task is selected.
- Added explicit subprocess deadlines: five minutes by default, fifteen minutes for the full Python suite, twenty-five minutes for exact-head PR publication/validation, and a parent deadline 30 seconds beyond the Codex runner's 30-minute hard limit.
- Each Codex, verification, and PR-validation process is additionally capped by the remaining two-hour task budget; no new long phase starts after that budget expires.
- Added unit and controller-level regression tests for retry-budget boundaries, exhausted attempts, task preservation, command deadlines, and timeout diagnostics.
- The official Codex Windows sandbox documentation confirms that `unelevated` has weaker network isolation and lacks denied-read-path support. The workflow now tests MXC by default and requires the explicit `AUTONOMOUS_ENGINEERING_ALLOW_UNELEVATED_SANDBOX=true` repository variable before considering that weaker fallback; default remains false.
- Added ADR-021. The process-tree ownership and sandbox security decisions in ADR-020 remain unchanged.

### Validation status

- An earlier exact-head run exposed one stale assertion: it expected only the prior `mxc`/`elevated` error text after the supported restricted `unelevated` backend was added. The assertion was aligned with the current contract and a positive unelevated argument-construction test was added; no assertion or safety check was removed.
- Latest implementation commit: `5600779485920efd10831c6164efd61e48f3a87c` before documentation-only follow-ups. Exact-head CI for the final commit is pending and must be read from GitHub before claiming validation.
- Target Windows Runner smoke, model-latency measurement, crash/restart soak, and independent security review remain pending. Durable Pause remains enabled; no dispatch, merge, Runner privilege, ACL, or user-data change was made.

---


## 2026-11-14 — PR #757: owner-bound Codex process lifecycle

### Root-cause analysis

- Main already had separate contracts for workflow concurrency, repository worktree locking, durable task/PR state serialization, and checkpoint-watcher ownership (PR #719). Those contracts protected state transitions, but the Codex child process was not bound to the lifetime of its controller.
- If a controller process exited unexpectedly, the OS released its worktree lock. A Codex descendant could remain alive and continue writing, so a later recovery run could acquire the lock while the old model process was still active.
- Codex provider settings amplified stalls: 900,000 ms stream-idle timeout, 10 stream retries, and 4 request retries. The smoke invocation had no separate hard process deadline.

### Five-why root-cause chain

1. Codex could outlive its Python owner because the child process was not tied to the owner's lifecycle.
2. It was launched as a normal subprocess with streamed output and no process-tree kill boundary or hard deadline.
3. The worktree lock correctly released when its controller exited, but it did not own or terminate descendants.
4. Existing recovery tests covered state locks and checkpoint watchers, not an owner crash with a live Codex descendant.
5. The smoke path inherited a 15-minute stream-idle timeout, 10 stream retries, 4 request retries, and no separate wall-clock limit.

Evidence and the full blast-radius analysis are recorded in ADR-020 and the PR description.

### Corrective changes

- Added `scripts/autonomous_engineering_codex_runner.py` as a focused process-supervision boundary. It captures the owning process ancestry with PID and OS creation time, rejects missing/reused/unverifiable owners, streams JSONL without blocking deadline checks, and enforces a 300-second smoke or 1,800-second task deadline.
- Added `scripts/autonomous_engineering_process_job.py`. On Windows, the supervisor joins a kill-on-close Job Object and duplicates a job handle into the owning progress process; Codex and descendants inherit membership. The supervisor monitors owner ancestry and uses TerminateJobObject on timeout/owner loss. If the supervisor crashes, the owner-held handle keeps the job alive until the progress owner exits, when the final handle close terminates surviving descendants. On POSIX, Codex runs in a new process group and timeout/owner loss terminates and reaps the group.
- Smoke uses 120-second stream idle timeout with zero provider retries. Normal tasks use 300-second idle timeout, two stream retries, and one request retry.
- Added ADR-020 and regression coverage for owner-chain loss/PID identity, hard timeout, descendant cleanup, smoke/task configuration profiles, and Windows supervisor-crash recovery using the owner-held Job Object handle. Existing durable state locks, checkpoint watcher lifecycle, task payloads, and merge policy remain unchanged.

### Validation and residual risk

- Draft PR: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/757
- Implementation head when the PR was opened: `858a724ff8e2c007f4fb4b2a6d2406ecee6dfcff`. GitHub tests, dependency audit, CodeQL, and browser E2E were queued at that time; no green exact-head result is claimed.
- The existing autonomous run `43592197032` remained in the old Step 13 smoke on the pre-change main SHA. It does not validate this PR.
- Windows Job Object behavior, target-host model latency, long-duration soak, and crash/restart acceptance require the actual Windows Runner and remain pending.
- Safe pause remained enabled; no workflow, secret, repository variable, user data, or PR merge state was changed by this task.

---

## 2026-11-11 — PR #709: research-first learning with gpt-oss:20b

### Root-cause analysis

- The primary local `learning-form` previously created one lesson job directly. It did not research the subject first, construct a complete ordered syllabus, or coordinate lessons as a serialized course. The fixed curriculum catalog was also presented as an enrollment path.
- The new curriculum task now discovers complementary web sources, validates and persists the outline/provenance, then creates only the first lesson execution job. The ordered syllabus itself is durable in `learning_path_topics`; subsequent execution jobs are created only after successful completion of the preceding lesson.
- A follow-up review found two completeness risks: an 800-token outline budget could truncate a 40-topic JSON syllabus, and the installer selected the learning model from environment/default values without reading the model the application would actually load from its existing SQLite settings. The latter could install a different model from the persisted setting or install legacy `qwen3:8b` immediately before migration changed it to `gpt-oss:20b`.

### Corrective changes

- Increased outline generation and its single repair attempt to a bounded 4,096 output tokens and recorded the allowance in ADR-019 and learning documentation. Both requests now require an 8,192-token context, subject to model maximum and the runtime's safe RAM budget; if the host cannot provide it, inference fails before a partial syllabus can be persisted. The JSON repair receives the same output/context budget as the first attempt.
- Normalized research query strings in every checkpoint, including the validated-outline checkpoint, so a resumed task does not discard its completed query ledger and repeat web research.
- The bootstrap now loads the project's `.env` before model resolution, reads the existing settings database read-only, installs the persisted learning model, maps only the former built-in `qwen3:8b` default to `gpt-oss:20b`, and preserves explicit custom model settings. Invalid saved model settings fail closed.
- Added regression coverage for model resolution (fresh install, persisted custom model, legacy default, environment override, malformed setting), full outline output allowance, and normalized checkpoint recovery.

### Validation

- Exact-head code commit: `bc5de1b891526930f1b4b766505843e03c499410`.
- GitHub Actions: **1,971 passed, 50 deselected**; Windows storage regressions, dashboard smoke/browser E2E, dependency audit, generated-artifact verification, 94 Markdown links, import-cycle checks, deterministic retrieval benchmark, and claim-to-test coverage benchmark (10/10) passed.
- These are repository/CI results, not a live `gpt-oss:20b` inference run on the owner's Windows host. RAM use, latency, restart recovery under real model load, and Persian/English lesson quality remain unverified. PR #709 remains Draft and unmerged in accordance with the mandatory target-host gate in MASTER_ENGINEERING_PROMPT.

---

## 2026-11-07 — Owner Windows development environment baseline

Captured from the owner's PowerShell output on 2026-11-07. This is a user-reported workstation snapshot, not a CI-runner inventory.

- Working directory: `D:\Projects\Personal-AI-assistant-main`
- Shell: Windows PowerShell
- Python: `3.11.9`
- Codex CLI: `0.166.0`
- Ollama: `0.40.13`
- Installed Ollama models at capture time:
  | Model | Model ID | Reported size |
  |---|---|---:|
  | `gpt-oss:20b-codex-64k` | `4830dbfde727` | 13 GB |
  | `gpt-oss:20b` | `f38aa0c53da5` | 13 GB |
  | `gemma4:12b` | `6114515d63c1` | 8.0 GB |
  | `qwen3:14b` | `bdbd181c33f2` | 9.3 GB |
  | `qwen3:8b` | `500a1f067a9f` | 5.2 GB |
  | `qwen2.5:7b` | `845dbda0ea48` | 4.7 GB |

Use this recorded baseline in subsequent troubleshooting instead of repeatedly asking for these version/model details. Recheck only when a relevant version or installed model is changed, or when fresh runtime evidence is specifically required. The model inventory and reported modification times are time-sensitive and must not be treated as permanent state.

---

## 2026-11-07 — PR #702: persistent Ollama context and reliable Codex smoke evidence

### Evidence-based diagnosis

- `main` now includes PR #701 as merge commit `a9c4522e94cf1558b616ca98510d1b8654e8e53e`; its durable-task and recovery changes are not being repeated here.
- Windows diagnostic run [42355938096](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42355938096) confirmed that the non-admin Runner can execute the official MXC compatibility probe and direct `cmd.exe` + Python probe. Those checks returned `MXC_SERVICE_OK` and `MXC_CMD_PYTHON_OK`.
- The same run's Codex JSONL summary recorded five command starts/completions, zero agent messages, a completed turn, and 33,753 input tokens. The run failed the acceptance gate; it did not prove that the Codex tool path worked.
- The previous context preflight sent `options.num_ctx=64000` only on its own `/api/generate` request. Codex later opens independent requests for the selected base model, whose effective default remained 8,192. Ollama's current guidance requires at least 64k for coding tools and supports a persistent `PARAMETER num_ctx` in a derived Modelfile.
- The previous evidence parser required exactly one model-generated command and read the command string only from the completion event. That is brittle: command counts are model-controlled, and the Codex JSONL lifecycle must be correlated by item ID rather than assuming all fields are repeated in both events.

### Corrective changes on the dedicated PR branch

- `scripts/verify_ollama_context.ps1` now creates a separate `<selected-model>-codex-64k` model variant through Ollama's local `/api/create`, derived from the selected model with persistent `num_ctx=64000`. It verifies the saved Modelfile parameter through `/api/show`, loads the variant without request-level context overrides, and checks actual allocation through `/api/ps`.
- The original selected model and Ollama server settings remain unchanged. The alias shares the base weights; no second model download, server restart, administrator credential, or privilege change is required. If 64k cannot be allocated, the workflow fails before Codex.
- Both the Windows diagnostic and autonomous engineering workflows now pass the derived model to Codex and re-load/verify its saved 64k default after Codex execution.
- `codex_smoke_evidence` now correlates command start/completion events by ID, uses the start event's command when the completion omits it, requires every observed command to complete successfully, and requires exactly one command to prove the complete workspace create/read/delete marker. It no longer requires the model to emit exactly one command overall.
- Evidence JSON contains only bounded status/exit-code/fragment booleans and IDs; raw command text, output, and agent-message text are not persisted.
- The diagnostic smoke no longer requires a final natural-language agent message: its contract is a completed, non-failed turn plus verified workspace command evidence. This does not weaken real autonomous task completion, which still requires the exact machine-readable task marker and owner-verified PR lifecycle.
- Regression coverage now includes completion events without a repeated command, multiple successful command events with one verified probe, failed/mismatched/duplicate events, redaction, and persistent-context enforcement in both workflows.
- The diagnostic workflow is enabled for this dedicated branch so the self-hosted Windows job can be dispatched against the PR head.
- Diagnostic cleanup now queries the actual `GITHUB_REF_NAME`, cancels only older queued runs, and preserves an active sandbox job. The Codex probe uses non-login `cmd.exe`, a bounded 25-minute step/30-minute job timeout, and an exact branch/SHA run label.
- Item-level Codex error events are retained in smoke evidence and fail closed; the diagnostic smoke's final natural-language message is optional, while actual autonomous task completion markers remain mandatory.

### Validation and residual risk

- Exact-head GitHub CI for the updated PR head is pending; no test result is inferred from earlier commits.
- The real Windows Runner diagnostic must pass on the final PR head, including the post-Codex 64k allocation check. The prior run remains a failure and is not retroactively reclassified.
- Target-host memory/performance soak at 64k, full autonomous task execution, restart/recovery, staging restore/rollback, and owner acceptance remain open.
- PR #702 remains unmerged. No direct write to `main`, unsandboxed fallback, elevation, or automatic merge was performed.
- Issue #290 remains the overall acceptance tracker; Issue #52 still requires independent security review.


## 2026-11-02 — PR #680: continuous autonomous engineering controller

- Current implementation branch: automation/codex-engineering-agent-rebased; current PR head: c943990de467694bc39bcee06738d75446007a73; base main: 60597e13e70a3014f6a1871290cf843d188ca45e. PR #680 is open, mergeable, and not yet merged.
- The last fully validated code head before the latest documentation/dashboard refinements was abdbf7ba738a1ec72078bc4c5acb834e29c7a270. Its exact-head CI passed: 1,871 tests passed, 49 deselected; Windows storage regressions passed; Chromium dashboard smoke passed; dependency audit passed; fail-closed claim-to-test evaluation passed 10/10 with zero false accepts. Runs: tests + Windows storage #41517918282, browser E2E #41517918348, dependency audit #41517918279. The current PR head c943990de467694bc39bcee06738d75446007a73 has new exact-head checks in progress and must be revalidated before merge.
- The trusted controller performs one bounded engineering task per Windows self-hosted workflow run. Codex uses local Ollama and receives no GitHub workflow token. The controller alone creates/publishes a non-draft PR, dispatches independent exact-SHA checks, verifies unchanged PR head and main base, merges the validated SHA, verifies the resulting main commit, and dispatches the next run.
- Continuous mode is the default. It self-starts after a main update or hourly heartbeat when no other run is active. A duplicate-run guard suppresses overlapping manual, scheduled, and recovery triggers. Scheduled mode supports exactly 1, 2, 4, 6, 12, or 24 hours. There is no overall task-count or run-count cap; each individual GitHub Actions job remains bounded by the six-hour platform limit.
- The Windows checkpoint watcher persists allowlisted worktree changes and the structured agent plan outside the repository. Recovery restores only against the exact immutable base SHA. Manual tasks are persisted in a repository Actions variable until a confirmed merge. Failed/timed-out cycles retry indefinitely with exponential backoff of 30, 60, 120, then 240 seconds; only the owner's explicit Pause control stops the queue.
- Dashboard controls include settings, manual task dispatch, pause, resume, emergency cancel, live plan/phase progress, and scorecard history. Progress is reconciled with the actual single-job workflow; legacy awaiting_review status no longer freezes the dashboard.
- The code and GitHub-hosted checks are verified on the exact head abdbf7ba738a1ec72078bc4c5acb834e29c7a270; this does not prove the user's Windows host is provisioned or that a real self-hosted cycle has completed. Runner service/account, shared-storage ACL, GitHub CLI browser authorization for the local dashboard, Ollama model/context readiness, first live cycle, soak/recovery/rollback, human acceptance, and independent security review remain external operational gates. No deployment or database mutation is performed.
- Classic branch-protection details could not be read through the connected GitHub integration. No branch-protection bypass or disabling was attempted; the controller will fail closed if repository policy rejects the merge.



This file is the durable session handoff required by `docs/MASTER_ENGINEERING_PROMPT.md`. It records repository facts and evidence, not an assertion that the full project is accepted.


## 2026-11-01 — PR #680 final pre-pull engineering review

- Current base: `main` SHA `60597e13e70a3014f6a1871290cf843d188ca45e`. The feature remains isolated on `automation/codex-engineering-agent-rebased`; no direct-main write, merge, deployment, or history rewrite was performed.
- Exact reviewed PR head: `c7ec867df63baac9dec74b736b65a64284a525e4`; PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) is open, Draft, and unmerged.
- Final review corrected progress semantics: the displayed plan percentage is completed/total structured Codex plan items (equal-weight task count, not estimated effort). Workflow phase and active step are separate; plan completion may reach 100% before validation and PR publication finish.
- Project history is evidence-safe: the workflow snapshots the trusted `main` scorecard before Codex starts; the original baseline is persisted separately; new points are added only when accepted scorecard percentages change on `main`. Unmerged candidate scorecard changes and unchanged percentages do not create chart points.
- Live progress starts before prerequisite checks. The current plan percentage is retained through tests, quality gates, GitHub validation, and draft-PR publication. The workflow fails closed if progress telemetry cannot be persisted.
- Security hardening: candidate patches cannot modify `pyproject.toml`; Codex explicitly selects Ollama with `--oss --local-provider ollama`; app and non-admin Runner accounts have separate checks; the Runner is rejected if it is a local administrator; the Runner account does not use GitHub CLI authentication; the Runner receives Modify on telemetry while the app receives read/execute only.
- Windows setup documentation now distinguishes app and Runner accounts, includes separate readiness scripts, explains the 64k Ollama context requirement, and identifies target-host checks that remain external.
- Exact-head CI for `c7ec867df63baac9dec74b736b65a64284a525e4` passed:
  - Tests: **1,840 passed, 48 deselected**.
  - Deterministic lexical retrieval benchmark: passed.
  - Fail-closed claim-to-test coverage benchmark: **10/10**, zero failed cases.
  - Windows storage regressions: passed.
  - Chromium dashboard smoke: passed.
  - Dependency audit: passed.
  - Actions: [tests and Windows regressions](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589102), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589078), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589074).
- Pull readiness is limited to checking out the feature branch. The PR is not merged. Before enabling scheduled operation or merging, the owner must complete Windows Runner registration, verify the dedicated non-admin account and ProgramData ACLs, validate the 64k Ollama context and performance/soak on the target host, and obtain the independent security review. Manual keyboard/screen-reader and target-host usability reviews also remain open.

## 2026-10-31 — resumed engineering execution

### Source of instructions and baseline

- Operating protocol: [`docs/MASTER_ENGINEERING_PROMPT.md`](MASTER_ENGINEERING_PROMPT.md), read from branch `docs/master-engineering-continuity-prompt`, blob `f9b67598a3cec5efb5d63ecd7cb5496732576478`.
- Repository: `cognitive-kernel/Personal-AI-assistant`.
- `main` after PR #669 language-evaluator merge: `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`.
- Previous application-code baseline: `a23760805310154d83e47489eddf00fc9b91c7f6`.
- No production database, local user data, or target-host state was accessed or modified.

### Completed work

| Task | Root cause / purpose | Result | Exact evidence |
|---|---|---|---|
| Engineering status synchronization (PR #664) | Five status/acceptance documents lagged behind PR #666 and the verified CI baseline. | Merged documentation-only update. | Merge `48aafa2a2859c74c8fe3473b8f2f1e6dfe474dfe`; exact PR head `19a95d93702d6281bdf6ae065a309a9b133de746`. |
| Durable automatic lesson follow-up (PR #667) | `_continue_lessons` kept later approved topics in process memory and persisted each run only immediately before browser work. A provider error or process interruption could leave later topics without durable queue records. | Automatic follow-up now persists all eligible approved topics as independent FIFO runs before browser capture, then relies on the existing dispatcher/lease/retry/recovery path. Added a regression proving the whole batch is queued before provider work can start. No schema migration. | Merge `6f601e8cc210419392bfbd1affb9590db978dd3a`; exact PR head `810fe450668ff6c3e0e5b74c286533abb32dfb55`. |

### CI evidence

- PR #664 exact head `19a95d93702d6281bdf6ae065a309a9b133de746`:
  - Tests: **1,800 passed, 47 deselected** in 206.89 seconds.
  - Windows storage regressions: passed.
  - Chromium dashboard smoke: passed.
  - Dependency audit: passed.
  - Markdown links: 88 files passed.
  - Import-cycle checks: passed.
  - Deterministic claim-to-test coverage benchmark: 10/10.
  - Actions: [tests](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570053), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570102), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570079).
- PR #667 exact head `810fe450668ff6c3e0e5b74c286533abb32dfb55`:
  - Tests: **1,801 passed, 47 deselected** in 214.33 seconds.
  - Windows storage regressions: passed.
  - Chromium browser E2E: passed.
  - Dependency audit: passed.
  - Markdown links: 87 files passed.
  - Deterministic claim-to-test coverage benchmark: 10/10.
  - Actions: [tests](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765586), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765242), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765399).
- Post-merge workflows for `48aafa2a2859c74c8fe3473b8f2f1e6dfe474dfe` and `6f601e8cc210419392bfbd1affb9590db978dd3a` were still running at the time this entry was written. Do not mark post-merge CI complete until exact-SHA runs finish successfully.

### Acceptance gates still open

- Issue [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) remains open.
- Issue [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52): independent security review of the Ollama loopback boundary is still required; implementation tests are not a substitute.
- Target-Windows-host baseline, load/soak, crash recovery, staging restore and rollback rehearsal remain unverified here.
- Live Persian/English model evaluation and human adjudication remain open. Deterministic/lexical CI benchmarks do not prove semantic correctness.
- Manual keyboard-only, screen-reader and rendered-state accessibility review remain open.
- Owner-reported legacy database migration completion remains owner-reported until independent target-host evidence is attached.

### Progress accounting

A provisional weighted scorecard is now defined in [`docs/ACCEPTANCE_SCORECARD.md`](ACCEPTANCE_SCORECARD.md). Using its published gate weights and stage factors, the current snapshot is **57.37% engineering completion** (`54.50 / 95 × 100`, excluding external-only gates) and **54.50% overall acceptance progress** (`54.50 / 100 × 100`). These are explicitly provisional progress measures, not release approval; weights and status assignments must be revised only with dated evidence and rationale.

### Next actions

1. Investigate source discovery/provenance reliability in the live-model answer pipeline; distinguish provider/environment failures from application defects and add a reproducible regression for any confirmed code defect.
2. Reconcile historical branches without deleting unmerged useful work.
3. Recalculate the scorecard only when new evidence changes a gate.
4. Keep target-host, human-adjudication and independent-review gates open until the responsible operator/reviewer supplies evidence.


### Continuation update — same session

- PR #668 merged as `eec03b39e53399bb8ee21a15b9e8cb4930159c25`; its final exact head was `0bcd2a93bbf4516f180ac9fc3d8c647380545ade`. Tests, Windows storage regressions, dashboard smoke, browser E2E and dependency audit passed on that head: [tests #41213673355](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673355), [browser E2E #41213673417](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673417), [dependency audit #41213673381](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673381).
- PR #668 adds this log, the weighted scorecard, and synchronizes five existing status/acceptance documents after PR #664 and #667.
- Current `main` is `eec03b39e53399bb8ee21a15b9e8cb4930159c25`; its dependency audit passed [#41215789470](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789470), while post-merge tests [#41215789440](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789440) and browser E2E [#41215789465](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789465) were still running at this update.
- PR #669 is the next code workstream: wrong-language answers were not rejected by the offline evaluator. The 65% expected-script threshold now matches the `dominant_script` classification, with symmetric 60% mixed-script rejection and exact 65% acceptance regressions. Latest head `bedf5f54bb55dd2cf64b267b9b5561436820ac61`; tests/browser E2E are running, dependency audit passed [#41215830502](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830502).


### Verified main CI completion — 2026-10-31

- Post-merge CI on `6f601e8cc210419392bfbd1affb9590db978dd3a` completed successfully: 1,801 passed / 47 deselected; Windows storage regressions; 88 Markdown files; import-cycle checks; deterministic benchmark 10/10; Chromium browser E2E; dependency audit.
- Evidence: [tests #41212956247](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956247), [browser E2E #41212956268](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956268), [dependency audit #41212956295](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956295).
- This verifies merged PR #664/#667; external target-host, live-model, human, staging/rollback, and independent-security gates remain open.


### Post-merge and PR #669 checkpoint — 2026-10-31

- PR #668 is merged. No application code or user data changed in that PR.
- At this historical checkpoint PR #669 was open; it subsequently merged as `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` after all exact-head checks passed.


### Historical CI note clarification

The earlier sentence saying PR #664/#667 post-merge workflows were still running describes the initial checkpoint only. Those workflows later completed successfully on `6f601e8cc210419392bfbd1affb9590db978dd3a`, as recorded in the verified-main CI section.


### PR #669 completion — 2026-10-31

- Root cause: the offline evaluator had no expected-language check, so a generated answer could be lexically complete while responding in the wrong language.
- Added optional Persian/English expected-language diagnostics. Natural-language Arabic-script and Latin-script counts exclude fenced/inline code and URLs; insufficient evidence fails closed. The pass threshold is 65%, matching the existing dominant-script classification; 60% mixed-script examples fail symmetrically, while exactly 65% passes.
- Added positive and negative Persian/English benchmark cases, URL/code exclusion, insufficient-evidence and unsupported-language tests, and integration coverage. Existing evaluation cases without `expected_language` retain prior behavior.
- PR [#669](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/669) merged as `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`; exact head `bedf5f54bb55dd2cf64b267b9b5561436820ac61`. CI: **1,807 passed / 47 deselected** in 210.52s; Windows storage regressions, dashboard smoke, browser E2E, dependency audit, Markdown validation (90 files), import-cycle checks and deterministic benchmark 10/10 passed. [Tests #41215830531](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830531) · [Browser #41215830524](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830524) · [Audit #41215830502](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830502).
- Limitations: script-ratio diagnostics do not identify natural languages semantically and do not distinguish Persian from other Arabic-script languages or English from other Latin-script languages. Live-model evaluation and human adjudication remain open.
- Current `main` is `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`.
- Current-main post-merge CI on `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` completed successfully: tests [#41216212310](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212310), browser E2E [#41216212276](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212276), and dependency audit [#41216212245](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212245).


### CI completion reconciliation — 2026-10-31

- The earlier pending/queued wording was accurate only at the time of its original snapshot. All three current-main workflows on `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` subsequently completed successfully (tests, browser E2E, dependency audit).
- PR #670 documentation synchronization exact head `1d00000055573acb1edc30e402b7a8692e16ce69` also passed tests, browser E2E and dependency audit. Its changes remain documentation-only; merge after review of the final diff.
- Next implementation investigation: source discovery/provenance and live-model provider error classification. Do not claim live-model quality until a pinned model run and human adjudication exist.


## 2026-11-01 — Cloud discovery diagnostic privacy (PR #671)

- Revalidated the live repository and the master engineering prompt before continuing. `main` baseline before this change was `759ff6d25528177f234d6fb6223e6362cb055a4d`; PR #671 targeted `main` from `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` and was one documentation-only commit behind; GitHub reported it mergeable.
- Root cause: `app/cloud_resources.py` persisted free-form exception messages and unfiltered provider diagnostics into discovery-run query results and error summaries. Those messages could contain request URLs, query parameters, proxy/network details, or other untrusted text.
- Change: persist only a bounded exception class name; allowlist provider names, endpoint/query variant labels, known failure codes, and nonnegative bounded counters on both failed and successful search paths; apply the same rule to official-reference fallback errors. Added regressions for secret-bearing URLs in search exceptions, fallback exceptions, and provider diagnostic fields.
- PR [#671](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/671) merged by squash as `2a5c83bf0ba924f4a2c8f206338a04872562d72d`. PR exact-head checks passed on `5f0df14ab092ed1f39fbcabd1e35ac46241973d6`: tests [#41221895391](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895391), browser E2E [#41221895422](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895422), dependency audit [#41221895550](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895550). The tests workflow included Windows storage regressions; both jobs completed successfully.
- Post-merge CI on exact `main` SHA `2a5c83bf0ba924f4a2c8f206338a04872562d72d` is in progress at this checkpoint: tests [#41239355370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355370), browser/dashboard smoke [#41239355374](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355374), and dependency audit [#41239355466](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355466). Dependency audit and Windows storage jobs have passed; the main test job and dashboard smoke remain in progress. Do not record post-merge CI as complete until those two jobs finish.
- Source-provenance follow-up: static inspection of `app/chat_research.py`, `app/web_sources.py`, and `app/chat_audit.py` confirms the research path caps payloads at three HTTPS sources and the audit layer separately allowlists provider/fetch diagnostics without persisting raw query, page text, or failed-page URLs. Existing tests cover no-source fallback and diagnostic privacy. Static inspection does not explain the previously reported live run with zero structured sources; a pinned live-provider run with redacted diagnostics is still required before changing source discovery behavior.
- Open acceptance issues remain [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) and [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52). Issue #52 still requires an independent reviewer. Target-host, staging/rollback, live-model, human adjudication, and manual accessibility gates remain open.
- At the initial post-merge inventory, no active pull requests were open. Documentation follow-up PR [#672](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/672) was subsequently opened to persist this checkpoint. Historical branches were inventoried and retained; no branch was deleted because unmerged work was not proven disposable.
- Weighted progress is unchanged: **60.47% engineering completion** and **57.45% overall acceptance progress**. PR #671 improves an already CI-verified security implementation gate but does not satisfy any external acceptance gate; no score increase is justified.


### Post-merge CI completion clarification — 2026-11-01

- The initial PR #671 checkpoint above accurately recorded the workflows as running at that time. They have since completed successfully on the exact `main` SHA `2a5c83bf0ba924f4a2c8f206338a04872562d72d`: tests [#41239355370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355370), dashboard/browser smoke [#41239355374](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355374), and dependency audit [#41239355466](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355466). The tests workflow's Windows storage regression job also passed.
- This closes the post-merge CI follow-up for PR #671 only; it does not close the live-source, target-host, staging/rollback, accessibility, human-adjudication, or independent-security gates. Progress remains unchanged at 60.47% engineering / 57.45% overall.


## 2026-11-01 — Engineering delivery baseline and schedule control

- PR #672 was merged by squash as `348be1d2bd9f69e91f9631911f889e8ab6f442d2`; the merged checkpoint records PR #671 and its exact post-merge CI evidence.
- Current baseline for this estimate: `348be1d2bd9f69e91f9631911f889e8ab6f442d2`.
- Repository tree inventory at baseline: 412 tracked files, 285 Python files, 157 Python test files, and 83 Markdown files under `docs/`. This is inventory evidence, not proof of a completed line-by-line audit.
- A dedicated estimate was added at [`docs/ENGINEERING_DELIVERY_ESTIMATE.md`](ENGINEERING_DELIVERY_ESTIMATE.md).
- **Baseline commitment: 22 working days / 176 engineering hours**, calculated as 144 task hours plus 32 contingency hours, at 8 engineering hours per working day. Baseline start 2026-11-02; target delivery 2026-12-01, excluding public-holiday adjustments.
- Work-package estimates: repository/architecture audit 20h; architecture/API/persistence contracts 18h; AI/research/learning engineering 22h; UI functional parity and automated accessibility coverage 22h; durable-task resilience/fault injection 18h; security implementation hardening 12h; performance/dependency/CI 8h; integration/final review/documentation 24h. Subtotal 144h. Contingency 32h (22.2% of task estimate). Total 176h = 22 days.
- Scope excludes owner-run local tests, manual acceptance, human adjudication, target-host operator rehearsals, and the independent security review itself. Automated engineering simulations/tests and any code remediation remain included.
- The previous 12-day estimate is withdrawn because it had no task-level effort calculation, contingency, or auditable schedule controls. It is retained only as an unsupported historical estimate.
- The 60.47% score in the previous scorecard is not converted into hours and is not used to calculate this schedule; it remains a historical evidence-stage score.
- Forecast-change rule: preserve this original baseline; for each discovered scope change or estimate overrun, record evidence, task ID, planned/actual/remaining hours, contingency consumption, schedule impact, and linked PR/issue. Remaining days are `ceil(remaining approved hours / 8)`.
- This is a defensible planning baseline, not a measured guarantee. The estimate is intentionally subject to reforecast if the full audit identifies work beyond the 32-hour reserve. Do not silently change the original date or claim completion solely because the date passes.

## 2026-10-31 — Engineering baseline reconciliation and DuckDuckGo redirect parsing (E-03)

- PR #674 merged to `main` as `d876b3f568ddb588f66a3b6718970d5b38c41ab0` (parent `348be1d2bd9f69e91f9631911f889e8ab6f442d2`). Its exact head `826a73accc91d515e53c77f7286c4fa8de185a97` passed tests, Windows storage regressions, dashboard smoke, and dependency audit (runs #41246237596, #41246237597, #41246237622). The Codex review attempt reported a usage-limit failure; GitHub formal reviews and review threads were empty, `main` was unprotected, and the repository rulesets endpoint returned no rulesets. No independent-review approval is claimed.
- PR #673 then merged to `main` as `bcb04de842faab596d31c3955fa5046a407c9fc7` (parent `d876b3f568ddb588f66a3b6718970d5b38c41ab0`), adding the estimate referenced by PR #674. Exact-head checks passed (tests/Windows storage #41246032321, dashboard smoke #41246032340, dependency audit #41246032319). All four post-merge checks on current `main` `bcb04de842faab596d31c3955fa5046a407c9fc7` passed (tests/Windows storage #41246877787, dashboard smoke #41246877793, dependency audit #41246877791).
- E-03 static review found a reproducible URL-integrity defect in `app/web_sources.py`: `urllib.parse.parse_qs` already decodes DuckDuckGo's outer `uddg` parameter, but the parser decoded the target URL a second time. A target query such as `q=alpha%2Bbeta%26mode%3Dstrict` was changed into separate query parameters during normalization. The Google parser already documents why a second decode must not occur.
- PR #676 (draft): [preserve encoded DuckDuckGo redirect targets](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/676). Implementation commit: `f0ff075e9474817cd6fdf643f30087c98b93761f`; regression-test commit: `1b1f0229cd62b3109928da3455a445992d209d7f`. The test exercises redirect parsing through the URL normalizer and verifies encoded reserved characters remain one query value. At this checkpoint, exact-head `pip-audit`, `dashboard-smoke`, and Windows storage checks passed; the main test workflow was still running. The branch remains draft until final-head CI and review gates are revalidated.
- The old roadmap HTTPS-policy row was corrected in the same PR: PR #622 merged as `c46e136bb00e4dd56627e98990b80d27f73b93e9`; its implementation is not still in review.
- E-03 baseline allocation remains 22 h. The planned start is 2026-11-02; this pre-start automation run does not book baseline hours. Runtime engineering time is not metered here, so no actual-hour figure is invented; no contingency consumption or schedule reforecast is recorded.
- External acceptance remains open: the pinned-model live Persian/English evaluation and human adjudication, target-host operations/recovery, staging restore/rollback, and independent security review in Issue #52. The parser regression does not establish live provider availability or resolve the historical zero-source evaluation by itself.

## 2026-11-01 — Local Ollama autonomous engineering console (PR #675)

- Replaced the paid OpenAI API workflow design with a Windows self-hosted runner using Codex CLI `--oss` and local Ollama; no `OPENAI_API_KEY` is required.
- Added a dedicated `/autonomous-engineering` operations page, local read-only diagnostics, explicit GitHub workflow dispatch/cancel actions, and a PowerShell readiness check.
- Added the agent destination to the main dashboard navigation and shared primary navigation to the standalone AI-learning and autonomous-engineering pages.
- The workflow runs local Codex only on the labeled trusted-main self-hosted runner; candidate validation and draft-PR publication remain separate GitHub-hosted jobs.
- Implementation and CI are in progress on `automation/codex-engineering-agent`. No test pass, runner installation, or target-host operation is claimed yet. The local runner must be registered and kept online by the repository owner.


### Follow-up — live progress telemetry and scorecard history

- Added a dedicated progress API and compact dashboard panel. The current cycle reports the active Codex plan item, completed/total plan steps, workflow phase, and progress percentage; later GitHub-hosted validation/publication stages are reconciled from the run's actual job and step states.
- Codex JSONL events are reduced to bounded activity breadcrumbs. Raw command output, credentials, and model reasoning are not persisted or shown. The temporary `.agent-progress.json` plan is excluded from the candidate patch.
- Added daily, weekly, and custom date-range SVG charts for the weighted engineering-completion and overall-acceptance scorecard metrics. The existing 2026-11-01 scorecard is the only historical baseline; new snapshots are recorded on worker-run dates, with no fabricated backfill.
- Activity events and project score snapshots use separate bounded local files under `%ProgramData%\\PersonalAIAssistant\\autonomous-engineering`. A one-time ACL script grants access only to the dedicated Runner account, local application account, SYSTEM, and local administrators. The UI polls the small progress endpoint every five seconds; logs remain collapsed by default and no charting dependency is added.
- Added API, scorecard parsing, plan-progress, GitHub step reconciliation, and compact UI regression tests. Exact-head CI and Windows ACL/runner verification remain pending; no operational telemetry is claimed until the shared directory is configured and a real workflow run reports events.


### Branch-continuity correction — 2026-11-01

- Two progress helper files were inadvertently committed directly to `main` while a branch argument was omitted from two GitHub Contents API updates: `f7d38e99ec717c35404c95eea535171e4c6e3280` added `app/autonomous_engineering_progress.py`, and `60597e13e70a3014f6a1871290cf843d188ca45e` added `scripts/autonomous_engineering_progress.py`. These commits changed only those two new helper files; they did not alter existing application routes or activate the feature.
- The mistake was not hidden or force-rewritten. The replacement PR #680 is based on the resulting current-main SHA and updates both helpers together with the full UI, API, workflow, tests, and documentation integration. The superseded PR #675 was closed after #680 was opened.
- All subsequent writes explicitly target `automation/codex-engineering-agent-rebased`. No direct-main write, force-push, or history rewrite is planned.


## 2026-11-01 — Local Ollama autonomous engineering console: exact-head verification (PR #680)

- Revalidated live repository state: `main` is `60597e13e70a3014f6a1871290cf843d188ca45e`; PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) targets that exact base from `automation/codex-engineering-agent-rebased` at head `e3c8702db7eb21689f15f01232dca7c76ea137c7`. The PR is mergeable and remains unmerged.
- Reviewed the complete feature implementation surfaces: FastAPI status/settings/dispatch/cancel/progress routes, loopback dependency, Ollama diagnostics, bounded progress reader/writer, Windows Runner preflight and ACL scripts, RTL dashboard JavaScript/HTML, workflow isolation, regression tests, and setup documentation.
- Exact-head automated verification passed on `e3c8702db7eb21689f15f01232dca7c76ea137c7`: tests workflow [#41269501876](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501876) including `windows-storage-regressions` and the main test job; real Chromium dashboard smoke [#41269501826](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501826); dependency audit [#41269501856](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501856). Every job completed with `success`.
- No local target-machine test, human acceptance test, human model adjudication, or independent security review was performed. These are intentionally deferred to the owner/reviewer after engineering handoff; Issue [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) remains open until independent review evidence is recorded.
- Operational prerequisites remain external: register the Windows self-hosted Runner under a dedicated non-administrator account; configure the shared ProgramData ACL for the exact Runner and app identities; ensure Ollama and the configured model are available to the Runner account; execute the target-host soak/recovery and rollback rehearsal. CI smoke tests do not prove these host-specific prerequisites.
- No acceptance-score increase is recorded: the PR adds a new operations path, but it does not close project-wide UI parity, operational, human, or independent-review gates. The historical scorecard values are not inflated.
- The two accidental helper commits on `main` remain documented in the prior branch-continuity entry; no history rewrite or force-push was performed.

## 2026-11-01 — Autonomous engineering console hardening and direct task submission (PR #680)

- Added the missing direct-task form to /autonomous-engineering. A bounded request (maximum 2,000 characters) is sent through the local app's authenticated GitHub CLI as a workflow_dispatch input; the workflow validates it again and places it in the ephemeral untracked request file. Codex is explicitly instructed to treat the task as untrusted data, and the existing allowlisted patch/independent-validation boundaries remain unchanged.
- The page warns that task text is part of GitHub workflow event metadata; users must not submit passwords, tokens, API keys, private user data, or secrets. The periodic worker continues selecting work from the project ledger when no direct task is supplied.
- Security review found the one-time progress ACL script only applied inheritance removal to the root directory, not existing descendants. Updated it to apply the restricted ACL recursively (/T /C) and added a regression assertion. Existing descendants are now included when the script is rerun; new files inherit the configured directory ACL.
- Final exact-head verification on 016f0004afa7443660868d0ba93eca9fdad7f649: tests [#41312855384](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855384) passed **1,842 tests / 49 deselected** in 199.52 seconds; Windows storage regressions passed; browser E2E [#41312855370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855370) passed, including the real-browser manual-task submission regression; dependency audit [#41312855311](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855311) passed. Generated learning artifacts, Markdown links (92 files), import-cycle scan, lexical retrieval benchmark, and claim-to-test benchmark (10/10) also passed.
- The exact-head tests workflow had one intermediate failure on the preceding SHA caused by misplaced test assertions (NameError in a test); the assertions were moved to the test that defines the workflow fixture, and the final exact SHA above is green. No production-code failure remained from that intermediate run.
- No local target-machine test, human acceptance test, human model adjudication, or independent security review was performed. Owner-side Windows Runner registration, dedicated non-admin identity, Ollama/model readiness, target-host soak/recovery/rollback, and independent Issue #52 review remain external acceptance gates.
- No scorecard increase is claimed: this console and its automated regressions do not close the project-wide UI parity, target-host, human-quality, staging/rollback, or independent-review gates. The project remains below 100% overall acceptance.

### Exact-head verification update — implementation SHA `91542f14ad51b2662528b45b602d43ac40d03e35`

- The exact implementation head passed all four GitHub checks: tests [run 41319480167](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480167), browser E2E [run 41319480147](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480147), dependency audit [run 41319480179](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480179), and Windows storage regressions in run `41319480167`.
- Test suite: **1,860 passed, 49 deselected** in 142.52 seconds. The Windows storage regression job passed. Browser dashboard smoke passed. Dependency audit passed. Learning artifact validation, Markdown links (92 files), import-cycle check, lexical retrieval evaluation, and claim-to-test acceptance benchmark (10/10) passed.
- The retry regression test verifies that a failed full test suite causes a fresh Codex session to repair the same task before publication. Token-isolation and protected-path tests also passed.
- These results verify the implementation SHA above. Documentation-only checkpoint updates are being added separately and must receive their own exact-head CI before pull readiness is declared. PR #680 remains open and unmerged.

### Final exact-head verification — `9018fefb128738a0c22a92a25482ec6393b4c29e`

- Latest PR head `9018fefb128738a0c22a92a25482ec6393b4c29e` passed all four checks: tests + Windows storage [run 41319954134](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954134), browser E2E [run 41319954115](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954115), and dependency audit [run 41319954116](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954116).
- Full suite: **1,860 passed, 49 deselected** in 202.78 seconds. Windows storage regression job passed. Browser dashboard smoke and dependency audit passed. Generated learning artifacts passed; Markdown links passed for 92 files; AST import-cycle checker found no cycles; lexical retrieval and claim-to-test benchmark (10/10) passed.
- The test suite includes both local full-suite failure retry and GitHub-hosted CI failure retry coverage. No task advances until the same task passes again and its PR merges.
- PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) remains open, unmerged, and ready for the owner's pull/local acceptance test. No merge or direct-main write was performed by this session.
## 2026-11-05 — ریشه‌یابی و اصلاح Checkpoint Watcher (PR #689)

- اجرای واقعی Windows workflow run 42020328969 روی main در SHA c31dd8cd0dbac4f85672e07ef82f41a9cb4d3329 فایل Metadata دارای run_id، task و watcher_pid را ثبت کرده بود، اما controller به‌دلیل الزام هم‌زمان فایل جداگانهٔ .ready پس از ۳۰ ثانیه شکست خورد. علت دقیق OS-level برای منتشرنشدن Marker از آن لاگ اثبات نشد؛ اصلاح بر حذف وابستگی معماری به آن عملیات دوم متمرکز شد.
- قرارداد Metadata به ماژول مستقل scripts/autonomous_engineering_checkpoint_contract.py منتقل و schema به نسخهٔ ۳ ارتقا یافت. آمادگی تنها با یک atomic replace ثبت می‌شود و controller همان run/task/base SHA/PID را اعتبارسنجی می‌کند. نوشتن .ready از مسیر watcher حذف شد؛ markerهای قدیمی همچنان در شروع/پاک‌سازی حذف می‌شوند. Metadataهای نسخهٔ ۲ برای بازیابی قبلی همچنان خوانده می‌شوند.
- یک race مستقل و مرتبط نیز رفع شد: snapshot قبلاً برای شناسایی فایل‌های جدید git add -N را روی index مشترک اجرا می‌کرد، درحالی‌که Codex هم‌زمان روی همان worktree کار می‌کند. اکنون هر snapshot یک Git index موقت و مستقل از base SHA می‌سازد و پس از diff حذف می‌کند؛ .git/index مشترک دست‌نخورده می‌ماند.
- قفل بین‌فرایندی repository_execution_lock در controller حفظ شد؛ watcher عمداً آن قفل را نمی‌گیرد، چون باید هنگام تغییر worktree توسط Codex snapshot بگیرد. مالکیت watcher از Metadata run/task/PID و بازیابی از controller تحت قفل، base SHA ثابت، بررسی process command line و git apply --check پیروی می‌کند. این قرارداد در ADR-014 ثبت شده است.
- Regressionها شامل readiness بدون marker، تطبیق run/task/base/PID، عدم تغییر shared Git index، process integration، جداسازی checkpointها، قفل بین‌فرایندی و restore هستند.
- PR #689 باز و به main هدف‌گذاری شده است. اجرای focused regressions روی head میانی 1a979cbf04855ec3264a2559970b9cb193a2ea8a موفق شد؛ اجرای full suite، Windows storage، browser E2E و dependency audit برای head نهایی هنوز باید تأیید شوند. هیچ ادغام یا موفقیت روی میزبان واقعی ادعا نمی‌شود.
- این کار بخشی از E-05 است؛ baseline 176 ساعت و forecast تغییر نکرده‌اند. ساعت واقعی مهندسی در این checkpoint ثبت نشده و از مدت مکالمه به‌عنوان actual استفاده نشده است.


## 2026-11-06 — Autonomous engineering queue durability and dispatch-state hardening (PR #701)

- Root-caused a manual-task loss path: the workflow previously persisted a submitted task only after Python/Ollama/Codex/sandbox preflight. A failure before capture meant the recovery workflow dispatched an empty input with no durable copy of the task. Added a dedicated PowerShell persistence step before every runner prerequisite check; the later Python capture remains a second validation boundary.
- Prevented task replacement and cross-task cleanup: a different pending manual task is rejected; a new manual task is rejected while a controller-authored autonomous PR remains open. Empty recovery dispatches continue loading the durable pending task. The persistence helper is protected from Codex edits.
- Removed the obsolete `AUTONOMOUS_ENGINEERING_FAILURE_STREAK` write from the resume route. Recovery now derives the streak from workflow history, so resume no longer depends on a variable that no consumer reads.
- Aligned the dashboard and cancellation run windows with the schedule gate's 30-run window. The UI displays the five newest runs plus any older active runs, avoiding a stale queued run disappearing behind newer completed runs.
- Exact-head verification for implementation SHA `c8379f694c503a32ecabab0f53ff306fc26f840c`: tests [run 42248513636](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248513636) passed **1,899 tests / 50 deselected**; Windows storage regressions passed; browser smoke [run 42248513521](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248513521) passed; dependency audit [run 42248515763](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248515763) passed. Learning artifacts were current, Markdown links passed for 93 files, no import cycles were detected, and the deterministic acceptance benchmark passed 10/10.
- The exact-head CI above predates a final test-only assertion correction. The subsequent current branch head must receive its own exact-SHA CI before this PR is considered ready.
- PR [#701](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/701) remains open and unmerged. No merge or direct-main write was performed.
- The independent Windows service-account Codex sandbox smoke remains pending under PR [#699](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/699). GitHub-hosted CI does not prove the real self-hosted Runner can execute the Codex workspace tool. No target-host success is claimed.
- Actual engineering hours for this checkpoint were not measured; no time-based actual is inferred from conversation duration. No acceptance-score increase is recorded.

## 2026-11-07 — Fix manual-task persistence on clean Windows Runner workspaces

- Root cause: the workflow invoked `scripts/persist_autonomous_manual_task.ps1` from `GITHUB_WORKSPACE` before running `actions/checkout`. A newly provisioned or cleaned self-hosted Runner could therefore lack the script at the point of invocation, preventing the durable task from being saved.
- Correction: move the pinned, trusted-`main` checkout ahead of the persistence step while keeping persistence ahead of system-Python, Ollama, and Codex preflight. Checkout uses `persist-credentials: false`; the workflow token is not persisted in Git configuration.
- Regression: extend `test_manual_task_persistence_precedes_every_runner_prerequisite_check` to require the order checkout < persistence < Python preflight < live-state capture, and assert checkout credential persistence remains disabled.
- Implementation commit: `e1d47d05bc30cf536e1f8a98bd8e272d4590b53a`; regression commit: `0745b50e30a38a08421d6083af8b16eaa750e0c0`.
- Static source/order validation passed. Full pytest, Windows storage regressions, browser E2E, dependency audit, and exact-head CI for the updated branch are pending; no test or target-host success is claimed for these follow-up commits.

## 2026-11-07 — Persist manual tasks before schedule gating and serialize only Codex execution (PR #701)

- Additional root cause: manual-task persistence was inside the Codex job, which depended on `schedule-gate`. A paused schedule or active-run suppression could skip that job entirely, losing the submitted task before any durable copy existed.
- Correction: move persistence into a dedicated Windows job that checks out pinned trusted `main` with `persist-credentials: false` and writes the task to the ProgramData pending-task file before `schedule-gate`. The gate proceeds only when persistence succeeded or was intentionally skipped for a non-manual event; the Codex job requires both persistence and gate completion. Manual persistence is restricted to non-empty `workflow_dispatch` events targeting `main`.
- Additional queue-loss prevention: remove workflow-level concurrency, which permits a newer pending workflow dispatch to replace an earlier dispatch before its persistence job runs. Keep serialization at the Codex job, and retain the active-run gate plus `repository_execution_lock` to prevent overlapping engineering work.
- Regression coverage asserts persistence-job ordering before the schedule gate, trusted-main checkout, disabled credential persistence, exact Windows Runner labels, Codex job dependencies, main-only dispatch, and the absence of workflow-level concurrency.
- Integrated the verified JSONL Codex command-execution evidence parser, regression tests, and service-account sandbox diagnostic from PR #699. The diagnostic uses the same `self-hosted, Windows, X64, ollama` labels as the autonomous Codex job and checks the non-admin service identity, MXC compatibility, explicit `cmd.exe` execution, workspace create/read/delete, final agent response, and cleanup.
- Exact-head verification for implementation SHA `71d5fcb5e5be9c451c9c5da5273b0bbd058d2b11`: tests [run 42339427554](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427554) passed **1,911 tests / 50 deselected**; Windows storage regressions passed; browser E2E [run 42339427715](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427715) passed; dependency audit [run 42339427722](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427722) passed. Learning artifacts, 93 Markdown files, import-cycle checks, lexical retrieval benchmark, and claim-to-test benchmark 10/10 with zero false accepts passed.
- A subsequent main-ref guard and documentation reconciliation are being committed after that verified code SHA; they require their own exact-head CI before merge readiness is declared.
- The real Windows service-account Codex smoke has not yet passed. Preliminary run [42338759730](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338759730) remains in progress; strict-label run [42339406012](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339406012) is queued. No target-host success is claimed.
- Owner-side local Windows validation, soak/recovery/rollback, human acceptance, and independent security review remain open. PR #701 remains unmerged; no acceptance-score increase is recorded.

## 2026-11-07 — Codex context allocation root cause and enforced preflight

- The real Windows Runner diagnostic [run 42346702200](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42346702200) established the exact mismatch: model metadata advertised 131,072 tokens, but Ollama's active `/api/ps` allocation was only **8,192 tokens**. The strict diagnostic correctly failed before starting Codex; its follow-up independently reported the same 8,192-token runtime allocation.
- Root cause was the warm-up/preflight not requesting a larger runtime context. Ollama's API supports the `options.num_ctx` generation parameter and exposes the actual loaded allocation as `/api/ps.models[].context_length`; see [API request options](https://github.com/ollama/ollama/blob/main/docs/api.md) and [API schema](https://github.com/ollama/ollama/blob/main/docs/openapi.yaml).
- Updated `scripts/verify_ollama_context.ps1` to explicitly request `options.num_ctx=64000`, keep the model resident, and fail closed unless the loaded runtime actually reports at least 64,000 tokens. Both production and diagnostic workflows run this gate before any Codex task. The regression test asserts the explicit request and gate ordering.
- The Windows diagnostic has not yet been rerun against this updated preflight; it must prove that the target host can allocate 64k and then pass the real Codex JSONL tool-execution smoke. If the host cannot allocate the requested context, no task is dispatched to Codex.
- No PR has been merged. The current PR head must pass its complete exact-head CI and a new real Windows Runner diagnostic before acceptance.

## 2026-11-07 — Real Windows Runner result and Codex provider diagnosis

- Preliminary service-account diagnostic [run 42338759730](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338759730) failed closed. It confirmed the Runner is non-admin (`runner-svc`), Codex CLI `0.167.0`, Ollama `0.40.13`, and direct MXC plus `cmd.exe`/Python execution succeed. The actual Codex turn completed without a final agent message or a command-execution event; this is not a successful sandbox result.
- The diagnostic now records safe JSONL event/item types, command/agent counts, and token usage. An `if: always()` post-step reads Ollama `/api/ps` and `/api/show` metadata to inspect the active context and model `num_ctx` after the Codex attempt. The Ollama integration documentation requires at least a 64k-token context window; the target Runner's actual context has not yet been verified.
- Strict-label service-account run [42338994817](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338994817) is in progress; context/evidence follow-up [42339968999](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339968999) is queued. No Codex tool-execution success is claimed.
- Exact-head CI for code checkpoint `81464adea1ae37ed745b37ecb4c2010a87d9c273` passed: **1,911 passed, 50 deselected**; Windows storage regressions, browser/dashboard E2E, dependency audit, generated artifacts, 93 Markdown files, import-cycle scan, lexical benchmark, and claim-to-test benchmark 10/10 with zero false accepts passed. Subsequent documentation-only updates require fresh CI on the resulting head.
- PR #701 remains unmerged. Owner-side Windows acceptance, soak/recovery/rollback, and independent security review remain open; no acceptance-score increase is recorded.


## 2026-11-07 — Runtime context gate and owner-reviewed PR lifecycle

- Real Windows diagnostic [run 42340997965](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42340997965) established the Codex failure's root cause: Ollama `/api/ps` allocated only 8,192 tokens to `gpt-oss:20b`, although `/api/show` metadata advertised a 131,072-token maximum. The Codex turn emitted no final agent message and four command-execution items. Direct non-admin MXC and `cmd.exe`/Python probes passed; strict sandbox acceptance did not.
- Added `scripts/verify_ollama_context.ps1`. It warms the selected model on `127.0.0.1:11434`, reads `context_length` from `/api/ps`, and fails closed below 64,000 tokens. The production automation workflow and Windows diagnostic run this before any Codex session. The target host must set Ollama Context Length to at least 64k and restart/reload the server/model; the non-admin Runner cannot safely change the service configuration.
- Production and diagnostic probe paths are unique per workflow run and attempt; regression tests assert exact JSONL command evidence and no stale static probe path.
- Repository policy issue #290 explicitly prohibits automatic PR merges. Removed controller calls to the GitHub PR merge endpoint. Exact-head CI now results in an open PR for owner review. Added atomic durable `pending-autonomous-pr.json` state; task/checkpoint are retained until the owner manually merges. The next controller run verifies the exact merge SHA, runs tests/browser E2E/dependency audit against that exact post-merge SHA, then clears pending task/checkpoint and advances continuous mode. Closed-unmerged or changed PRs fail closed.
- Updated the early manual-task persistence script to reject new task replacement while pending PR/post-merge state exists. Updated workflow prompt and operations guide to reflect owner review and post-merge validation.
- Exact-head CI for the current PR head is recorded in the PR body. Strict real-runner Codex execution and owner-side Windows acceptance remain blocked until the 64k runtime context is configured. PR #701 remains open; no merge or acceptance-score increase is claimed.

## 2026-11-10 — Research-first local learning curriculum (feature branch)

- **Root cause:** the primary `learning-form` submitted a single lesson job. It could discover web sources for lesson generation, but it had no durable outline-first curriculum stage. Preset topics were exposed separately through the built-in curriculum selector. The Chrome/ChatGPT browser-learning implementation was a separate subsystem and was not the correct target.
- **Decision:** keep the browser-learning subsystem unchanged; make the primary local learning form research the requested topic, derive and validate a comprehensive ordered outline, persist source provenance, and generate lessons sequentially.
- **Implementation:** added durable task type `learning.plan_curriculum`, multi-query web research with a minimum of three usable pages across two domains, strict 8–40 topic validation, schema migration 42 for the outline/model/source provenance, and a per-course queue that advances only after the previous lesson succeeds. Failed/rejected/cancelled lessons block automatic advancement; explicit resume retries without deleting old lesson records.
- **Model policy:** default the dedicated learning model to `gpt-oss:20b`, install and verify it during bootstrap, and prevent cost-profile selection from silently switching to another model. Chat and programming model settings remain separate.
- **Data safety:** preset enrollment controls are removed from the primary UI, while legacy curriculum APIs, existing paths, lesson records, assessments, and history remain intact.
- **Validation status:** implementation and regression tests are being prepared on `feature/researched-learning-curriculum-gpt-oss-20b-20261110`. GitHub Actions and target-host validation have not yet completed. Do not merge until exact-head CI and the required host gate pass.


## 2026-11-11 — Unlimited, version-aware learning curricula (PR #710)

- Root cause: the previous curriculum workflow treated a single model response as the complete course and imposed a total 8–40 topic limit. This confused a safe per-request batch size with a syllabus-wide ceiling.
- Replaced the total ceiling with resumable, checkpointed batches. The course continues until the model explicitly reports comprehensive coverage; duplicate-only/no-progress batches fail closed instead of falsely completing. Batch size remains bounded per model request for predictable memory and output use, not as a limit on course size.
- Added structured per-topic applicability and provenance: product/version/build, edition, compatibility level, platform, execution mode, prerequisites, permissions, limitations, hierarchy, exact source URLs, retrieval timestamp, and publication/update dates when actually known. Unsupported source references downgrade applicability to unverified. Migration 43 adds backward-compatible fields and preserves existing learning data.
- Set the default learning model to `gpt-oss:20b`, while preserving explicit user model choices and environment overrides; model selection is pinned so the learning lane cannot silently substitute a different installed model.
- Lesson generation receives the course's exact source/version scope and is instructed to distinguish engine release from compatibility level, cite only supplied URLs, and mark unsupported conditions unverified. The prompt fingerprint and model/usage provenance remain recorded.
- Exact-head SHA `d18fceea301c51ef56e3731b03055af446c2be04` passed all required GitHub workflows: tests + Windows storage [#42992647418](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992647418), browser E2E [#42992648348](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992648348), and dependency audit [#42992647476](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992647476). The test workflow also completed generated-learning-artifact, Markdown-link, import-cycle, retrieval benchmark, and fail-closed claim-to-test coverage steps successfully.
- PR #710 remains open and unmerged. Per the repository's engineering contract, this CI evidence does not substitute for target-host validation. As requested, no local/human test was awaited or claimed; actual `gpt-oss:20b` loading, resource use, restart recovery, and live lesson quality remain explicitly unverified. Project-wide acceptance remains tracked by Issue #290; independent security review remains open under Issue #52.


## 2026-11-11 — Consolidation of learning implementation branches

- Consolidation target: `feature/unbounded-version-aware-learning-curricula` / PR #710.
- PR #710's branch is a direct descendant of the PR #709 branch: the merge-base equals PR #709 head `e7e2232a7c4e72de7706fc464129e7971793bc6d`; PR #710 contains the full #709 history plus 59 subsequent commits. Thus the research-first curriculum implementation from #709 is included rather than independently reimplemented.
- Audited `feature/learning-gpt-oss-20b-20261110` against the consolidated branch. The consolidated branch already contains the later/evolved model configuration, DB/bootstrap implementation, installer behavior, documentation, and download-resume regression changes. The one missing independent regression artifact, `tests/test_learning_model_pin.py`, was copied into the consolidated branch and is now included in CI.
- Kept the more complete consolidated implementations where both branches changed the same files; did not overwrite later implementations with earlier snapshots. No user learning records or existing schema data were deleted or rewritten.
- A CI failure on the prior head exposed a stale exact-source-URL prompt contract assertion (2 failures; 1,972 passed). The prompt's provenance policy was made explicit about a Sources section and exact source URLs; the next CI run is required to confirm the fix.
- PR #710 remains the single consolidation PR. PR #709 is superseded by #710 and must not be merged independently.


## 2026-11-11 — Exact-head validation completed after model-pin regression fixes (PR #710)

- Updated `tests/test_learning_model_pin.py` to assert the actual fail-closed error contract and to model Ollama's post-pull model list accurately. The test now verifies successful installation/verification of `gpt-oss:20b`, explicit custom-model override, and pull-failure handling without weakening runtime checks.
- Exact tested commit: `5e58301417767124ee01b9f4e331a6fd74354525`.
- GitHub Actions all passed on that exact commit: tests [#43001048500](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048500) — **1,980 passed, 50 deselected**; Windows storage regression job passed; generated learning artifacts, 94 Markdown links, import-cycle checks, deterministic retrieval benchmark, and claim-to-test coverage benchmark (**10/10**) passed. Browser E2E [#43001048937](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048937) passed. Dependency audit [#43001048856](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048856) passed.
- The consolidated PR branch has not been merged. PR #709 is superseded; PR #710 is the single consolidation target. No local target-host or human test was run or represented as passed. Continue other repository engineering work while the mandatory target-host gate remains open; do not merge to `main` until that gate is satisfied.


## 2026-11-11 — Remove arbitrary lesson-length constraints (PR #710)

### Root-cause analysis

- The curriculum had no total topic/lesson/batch ceiling, but the lesson-generation prompt still required 200–260 Persian words and 5–7 paragraphs. Its repair prompt repeated the same cap.
- app/learning_quality.py enforced a 180-word minimum, a 200-word target, and a 260-word maximum. It could reject a detailed lesson for being too long, independent of instructional quality.
- The model was allocated only 1,200 output tokens for initial generation and 1,400 for repair, with a 2,600-token in-memory pipeline ceiling. This was too restrictive for complex but coherent technical lessons.

### Corrective changes

- Prompt versions are now learning-lesson-v3 and learning-lesson-repair-v3; both require topic-appropriate depth, no arbitrary word/paragraph cap, no padding, and explicit decomposition when a topic is too broad for one coherent lesson.
- Removed all word-count minimum/maximum gates from the deterministic quality filter. It continues to evaluate repetition, technical specificity, examples, causal explanation, questions, answers, outcomes, and malformed language.
- Increased each generation/repair output allowance to 3,900 tokens and the two-call in-memory budget to 7,800. The existing durable 9,000-token per-job ceiling remains compatible and leaves 1,000 tokens for optional claim review. Hardware/context limits and fail-closed resource checks are preserved; this does not create an unbounded single inference.
- Added regression coverage for lessons longer than 260 words, length-independent quality decisions, prompt version changes, and the expanded generation/repair token allowances.

### Validation boundary

- Automated CI for the new code and documentation is pending. No live gpt-oss:20b inference, target-host resource measurement, or human quality adjudication is claimed.
- The total course remains unlimited through checkpointed batches; per-call token limits are resource-safety controls, not curriculum-size limits.


## 2026-11-11 — Chronological version learning and automatic release watch

- Extended curriculum and lesson prompts to require independent syllabus decomposition for any requested subject, release-history discovery from the earliest documented release through the latest, and oldest-to-newest teaching order. Version groups include year/date, exact version, and applicable build/edition/compatibility context.
- Added parser validation for ascending release-year/date arrays, real calendar dates, numeric version order, and chronological ordering across version-scoped topics. Prompt registry is now `learning-lesson-v5` / `learning-lesson-repair-v5`.
- Added migration 44 for durable `learning_release_watch` state. Existing researched curricula are seeded for monitoring without rewriting their saved lessons or provenance.
- The learning worker's existing 30-second maintenance cycle processes up to three due watches, queries release notes/history/patch/security/changelog sources, establishes a recurring-query baseline, and checks every six hours. Changed URL/content fingerprints enqueue a deduplicated refresh job; old course paths remain intact and their watches are superseded only after a replacement path is persisted.
- Added regression coverage for release metadata validation, chronology ordering, source-change detection, baseline behavior, migration seeding, and historical path preservation.
- Latest exact-head CI is running on the branch head recorded by PR #710; earlier successful CI does not validate these new changes. No local target-host test is claimed. PR #710 remains unmerged pending the requested local test.


## 2026-11-11 — Configurable LLM providers, temporary switching, and lesson retention

- Added independent provider profiles for chat, research planning, learning, programming, factual review, and embeddings. Supported inference providers are Ollama and OpenAI-compatible Chat Completions; embeddings use the matching OpenAI-compatible `/embeddings` endpoint. This covers local compatible servers (LM Studio, vLLM, llama.cpp server, LocalAI) and hosted endpoints/gateways without hard-coding a vendor SDK.
- Added endpoint validation: HTTPS is required for non-loopback hosts; HTTP is restricted to loopback; URL credentials/query/fragment and redirects are rejected; `localhost` is pinned to `127.0.0.1`. API-key values are never stored in settings; only an environment-variable name is stored, and key header control characters are rejected.
- The dashboard can switch provider, endpoint, model, and key-env name per lane; non-local endpoint selection explicitly discloses that prompt/history/context are sent to that service. Settings can be persisted or applied in-memory until process restart. Existing per-lane model fields remain the storage-compatible model identifiers.
- Routed `ollama.chat`, curriculum generation, lesson generation and repair, claim review, programming, chat/research planning, and semantic embeddings through the selected provider. Remote-provider lesson generation does not fail because the host cannot reserve local RAM for remote model weights. Ollama startup/model pulls are skipped when all active LLM and embedding lanes have migrated away from Ollama.
- Saved settings now remain authoritative over environment defaults after first initialization; environment model values seed a new profile but no longer overwrite an operator's saved UI selection on every restart.
- Non-JSON/free-form model answers are retained as unverified lesson content even if the model also fails the structured assessment schema and the repair attempt is malformed. Quality scores trigger diagnosis/repair and remain attached to the candidate; they do not delete the lesson or source evidence. Low-quality lessons remain `unverified` and staged as `awaiting_test`, not promoted as trusted factual knowledge.
- Added regression tests for compatible-provider routing, local endpoints, API-key environment lookup, embedding order, provider switching, temporary non-persistent settings, optional Ollama startup, and free-form lesson retention.
- Versioned curriculum generation remains independent of learner examples: the prompt requires complete subject taxonomy, release history from earliest documented release to latest, and chronological teaching order; parser validation enforces the order and actual calendar dates.


## 2026-11-11 — PR #710: remove source-count admission gate

- Root cause: _collect_sources required at least three usable pages across two domains and retried indefinitely otherwise. This made source availability a prerequisite for learning, contrary to the requested policy to retain incomplete/unofficial evidence and continue with model knowledge when necessary.
- Change: source count and publisher authority are now provenance/quality signals, not curriculum admission gates. All usable results are retained; zero-source and sparse-source research can proceed. Lesson provenance remains unverified when it is model-only or lacks adequate evidence.
- Prompt: curriculum research now explicitly collects relevant official, unofficial, community, archived, partial, and conflicting material without authority-based exclusion; source type, freshness, corroboration, and uncertainty are classified separately.
- Regression: replaced the old retry-on-one-source test with parameterized zero-source/one-source continuation coverage and added assertions for the prompt's non-exclusion policy.
- Documentation: updated docs/LEARNING.md and docs/PROJECT_STATUS.md to describe the new contract.
- Commits: 1dcdae6ffdab24d1bce47c413f282506b8f0fb94, 3c6eb85c29f84afcb319457ab98164cde162a924, b9b159a53893f0b7a0e0fd7a1f6210f231e6f258, e1d17548514d1d655c8ca5720c1e8c2d432bd2a9, 38fbbbf564be6948f8aa70b25710a696a9486d8e.
- Validation: no exact-head CI result is available yet for the latest commit. Do not infer success from earlier PR runs. Local target-host validation remains a separate pre-merge gate.

- Follow-up: removed the 40-document aggregate cap and three-documents-per-domain cap as well. Every usable result returned by each research query is now retained with provenance; the prompt still selects a bounded representative excerpt set per model call to respect context limits, without deleting the persisted source inventory. Added a regression with four sources from one domain per query.

- Regression found during follow-up call-site audit: the release-watch collector still referenced the removed aggregate source-cap constant. Removed those stale cap checks too; otherwise the first valid release-watch result would raise NameError. Existing release-watch baseline/change/deduplication tests exercise this path. Exact-head CI is the next verification step.

- Second checkpoint audit found another stale source-cap reference in `_valid_checkpoint`, which would have failed when resuming any checkpoint containing source records. Removed the slice and added a regression that recovers 45 source records with query provenance intact. This preserves the entire accumulated source inventory across restart/resume.

- Prompt audit also removed an authoritative-only condition from version-change coverage. Relevant unofficial reports are now collected and attributed alongside official material; unsupported or conflicting claims stay unverified rather than being omitted or promoted. Added a regression preventing the authoritative-only wording from returning.


## 2026-11-11 — Universal learning contract and cross-batch chronology

- Added the universal subject-agnostic learning contract to the linked master engineering prompt branch and copied it into this PR branch. It covers complete subject taxonomy, earliest-to-latest version/year sequencing, evidence provenance/retention, non-blocking assessment, additive automatic correction, release monitoring, and provider/model migration.
- Code audit found a chronology gap: `_parse_outline` validated version order inside each model batch, but `handle_curriculum_task` appended batches without validating the merged course. A later batch could therefore introduce an older release after newer topics.
- Added `_validate_chronological_topics` and invoke it after all batches have been merged and before persistence/lesson queueing. Added regression coverage for individually valid but globally out-of-order batches.
- Commits: prompt `fcece2b2a7aa81a215d32e1b79ccdf7959605d2e`; implementation `28e1917e924962086dc143a4deb58b76312933b3`; regression `377fe87b76a31e61eee03ecb95453f65f3e2bab9`.
- Validation: exact-head CI for the latest implementation commit has not yet returned; no local target-host or GPT-OSS 20B runtime validation is claimed.

- Added `tests/test_master_engineering_prompt_contract.py` to guard the new subject-agnostic learning contract against accidental removal. The assertion wording was checked against the actual prompt text after the first draft exposed a mismatch; the final test now checks the exact phrase used by the prompt.


## 2026-11-11 — Lesson self-audit and semantic assessment prompt v6

- Added a pre-delivery self-audit instruction covering version/date chronology, commands/APIs/code against the stated release, prerequisites, missing steps, contradictions, unsafe side effects, and expected outputs. Detected defects must be corrected before returning; execution must never be claimed without actual execution evidence.
- Added explicit semantic assessment guidance: accept valid paraphrases and alternative correct approaches; distinguish partial correctness from factual error and explain missing concepts rather than relying on exact-string matching.
- Preserved additive correction/history behavior. Bumped the lesson-generation prompt registry to `learning-lesson-v6`; lesson-repair remains `learning-lesson-repair-v5` because its prompt text did not change. Updated registry/self-correction tests and learning documentation.
- Commits: `aae86acb589e159235519821505c805fc8551c5d`, `f94ffc4403b4a39ba8c79dfd6f34efb9117c0bef`, `97d6d11050ef2576c0d0f2c5457ecae943e9e959`, `6fb7808786655024f4242df63fe1ae19ff0f7c21`, `144b7eb6d3d3e54e4f52b22de63f9a3eb45c4e5a`.
- Validation: prompt/registry/test/documentation references were cross-checked. Exact-head CI and target-host execution remain unverified.


## 2026-11-11 — Remaining acceptance gaps identified (not closed)

- The lesson prompt now asks for semantic assessment, but `submit_assessment` still uses deterministic `accepted_phrases` rubric scoring as its progress source. The separate semantic reviewer is opt-in/advisory and does not change score or progress. This does not yet fully satisfy automatic acceptance of semantically correct paraphrases; a safe, auditable integration remains open.
- General research/chat answers are persisted in conversation history, and the separate browser-learning workflow stores ChatGPT lesson outputs as unverified lessons. General chat/research responses are not yet automatically ingested as subject-scoped learning candidates for later curriculum correction. This remains open; do not claim the prompt change alone implemented it.


### 2026-11-11 — اصلاح خطای indentation در اعتبارسنجی ترتیب سرفصل‌ها

- CI دقیق SHA قبلی `9b5b1731e39fbc8d1500f7b0b83ad72f1cf14841` شکست را نشان داد: `app/learning_curriculum_tasks.py:689` به‌دلیل خروج ناخواستهٔ validator ترتیب نسخه‌ها از بلوک `with` دارای `IndentationError` بود. همین خطا باعث شکست collection در ۲۹ ماژول تست و شکست تست Windows storage شد.
- فراخوانی `_validate_chronological_topics` و ساخت مجموعهٔ URL منابع دوباره داخل همان بلوک تراکنش قرار گرفتند؛ metadata همان متغیر `topic_metadata` را استفاده می‌کند. تغییر کد در commit `ff84957543644d74a04169a1bf13b57f6f6c1b8b` ثبت شد.
- روی SHA جدید، workflowهای tests و browser-e2e در حال اجرا هستند؛ تا پایان آن‌ها نتیجهٔ موفق اعلام نمی‌شود. شکست browser-e2e در SHA قبلی در مرحلهٔ نصب Chromium و به‌علت DNS ناموفق مخازن Ubuntu بود، پیش از اجرای smoke test؛ این شکست به‌عنوان خطای برنامه طبقه‌بندی نمی‌شود.


## PR #710 — semantic assessment execution and chat-to-learning ingestion

- Exact-head CI audit found that lesson prompt v6 requested semantic equivalence but `submit_assessment` still persisted only deterministic phrase/rubric scoring. The assessment path now saves the deterministic attempt first, closes the database transaction, then invokes the configured independent semantic reviewer. Only an all-`matches` result can promote that attempt to 100/completed; partial, incorrect, uncertain, unavailable, malformed, or identity-invalid reviews retain the deterministic baseline. The final score, score provenance details, path progress and idempotent replay are regression-tested. This is model-assisted grading, not factual certification.
- General assistant answers persisted through `append_assistant_message` are now staged locally as `learning_chat_candidates` under migration 45. Candidates retain the query hint, conversation/message/task identifiers, SHA-256 hashes and provenance, begin as `unverified`, and are never automatically promoted to trusted factual knowledge or sent to an external provider. Very short answers and obvious credential-bearing exchanges are skipped. The candidate capture is best-effort after chat persistence, so staging failure does not discard a saved conversation.
- The subject hint is the originating user query, not yet a canonical taxonomy label; candidate-to-course promotion remains a separate workflow. The ingestion path covers assistant messages persisted in local chat history, not transient responses that are never stored.
- Exact-head CI on `e62342e79d882c44e07340e28a728bcbf03846ab`: main suite **2028 passed / 50 deselected**; Windows storage **11 passed / 47 deselected**; browser E2E and dependency audit succeeded; generated learning artifacts, Markdown links, import-cycle guard, retrieval benchmark and claim-to-test coverage benchmark all succeeded. The claim-to-test benchmark passed 10/10 with zero false accepts and zero false rejects.
- Target-host execution and a live `gpt-oss:20b` benchmark were intentionally excluded from the merge gate at the user's direction and are not claimed as completed.


## Universal learning contract v2 — source coverage and delivery policy

- Branch: `feature/universal-learning-contract-v2`, based on post-PR-710 main commit `9e198a0640593bcc3892f3a97aa8956ba522653c`.
- Master prompt strengthened with subject-map and release-ledger requirements, exact per-lesson/per-claim source and applicability provenance, true release-date ordering (not lexical version ordering), resumable evidence processing with no total source/version/year/lesson caps, release monitoring and additive correction revisions, and persistent/temporary provider/model selection acceptance.
- Prompt merge policy now distinguishes reproducible exact-SHA automated gates from owner-local, target-host, physical-device, and human acceptance. Unavailable tests remain NOT RUN/PENDING and are not silently passed; they do not block routine code delivery by default. Repository-enforced checks and independent security approval are not bypassed.
- Curriculum source delivery changed from repeatedly sending the same first eight sources to round-robin source batches. The task forces continuation until all retained source records have been presented to the learning model, even if the model prematurely returns `has_more=false`. Evidence-only continuation batches can complete without inventing duplicate topic titles.
- Removed fixed caps on topic source URL count, version/year/date array count, and coverage-area count. The JSON response and prompt budgets remain per-request safety bounds; the full curriculum remains checkpointed and resumable.
- Initial curriculum research now requests up to 30 fetched pages per query request. Release-watch polling retains its previous five-result page to preserve existing source-fingerprint semantics; its query set now also covers documentation errata, compatibility changes, security CVEs, deprecations, removals, and EOL. Neither per-query page size caps the total course.
- Added regression tests for 103-source round-robin pagination, complete review of 17 sources across three batches despite premature model completion, metadata arrays with 45 releases/source URLs, and web retrieval above five pages.
- Exact-head CI has not yet run for this branch. The tests and implementation are pending automated verification; no local/target-host/human test is claimed. Remaining known gaps include a durable canonical subject/release coverage ledger, automated candidate-to-course promotion, lesson correction/revision workflow, and verification of all provider-role settings/temporary overrides.



### Full-source retention and publication-date provenance

- Added learning schema migration 46, `complete-curriculum-source-body-retention`, with `learning_research_source_text`. Full fetched page text is stored once per task/source hash and linked to the resulting immutable research path; repeated task checkpoints and `learning_path_research.sources_json` retain only source metadata/excerpts.
- Curriculum research now rehydrates complete bodies from the source-text table. Legacy checkpoints with excerpt-only evidence attempt to re-fetch their exact known HTTPS URLs; if unavailable, the excerpt remains explicitly incomplete and is never represented as a complete page.
- Each full source body is split into ordered 1,000-character evidence chunks. Chunks are interleaved across research query angles and source records, and the existing source-batch continuation now covers every chunk before the model may finish the curriculum.
- HTML metadata extraction records common publication and modification fields (`article:published_time`, `datePublished`, `DC.date.issued`, `article:modified_time`, `dateModified`, `last-modified`, and `time[itemprop]`). Unknown dates remain null; retrieval timestamps are stored separately.
- Migration tests now assert schema version 46 and source-body table structure; curriculum tests cover full-body persistence/chunk order; web-source tests cover publication/update metadata. Exact-head CI is pending.
- The web retrieval page remains capped at 30 results per query request by provider/request safety limits; the number of queries, source bodies, source chunks, and total course batches is not capped by that page size.



### Release chronology validator refinement

- Curriculum chronology now uses the recorded release date first, then release year, and product-specific version order when dates are unavailable. This avoids relying only on lexical version labels and supports prerelease ordering before stable releases.
- Added regressions for release dates that conflict with otherwise ascending version labels and for release-candidate versions sorting before the matching stable release.
- These changes are awaiting exact-head CI.



## Current-state correction — PR #710 merged; PR #711 is the active learning continuation

- Any earlier dated entry in this log stating that PR #710 was open, Draft, or waiting for local/target-host testing describes a historical snapshot and is superseded. PR #710 merged into `main` on 2026-11-11 as `9e198a0640593bcc3892f3a97aa8956ba522653c`.
- The current follow-up is PR #711, branch `feature/universal-learning-contract-v2`. Its exact head and CI status must be read from live GitHub; no earlier SHA or test result applies to it.
- The source-body retention and common HTML publication/modified-date extraction work is implemented in this follow-up with migration 46. It must not continue to be listed as an outstanding gap once its exact-head CI passes.
- Historical note: the release watch previously polled five results per query to preserve the initial fingerprint baseline. PR #714 expands each recurring query to the maximum supported search page (30 results); existing watches may therefore enqueue one intentional additive refresh as their baseline expands. This increases coverage but does not claim exhaustive internet-wide detection.



## 2026-11-12 — Non-destructive learning admission and cursor-based chat evidence

- Clarified the master engineering contract: data retention/admission is independent from source authority, lesson completeness, test pass, semantic-review verdict, and learner mastery. Low-confidence or malformed material remains preserved with provenance/status; assessment is not a deletion gate.
- Extended chat-observation retrieval with a stable candidate-ID/content-offset cursor. Search now matches both the original user query and answer content, and long answers are delivered in bounded chunks without losing their remaining text.
- Curriculum synthesis checkpoints the cursor and continues across additional batches until all matching prior assistant observations have been delivered. This is separate from external source pagination and does not promote observations to trusted facts.
- Added regression coverage for content-only topic matches and reconstructing all chat observations from bounded pages.
- Local test execution is unavailable in this editing session; exact-head GitHub CI is required before merge. No local/target-host/model runtime pass is claimed.


## 2026-11-12 — Wider automatic release-watch discovery

- Increased each recurring release-watch query from five results to the full 30-result page supported by the public-source discovery adapter.
- Added a regression where the changed release note appears after the first five results; the watch must detect it and enqueue a versioned curriculum refresh.
- Existing watch fingerprints may trigger a one-time additive refresh after this coverage expansion. Historical curricula and lessons remain unchanged.
- The 30-result limit is the search adapter's per-query page bound, not a total curriculum/source-retention cap; exhaustive detection across all public websites is not guaranteed by search alone.

## 2026-11-12 — Autonomous Engineering ownership, recovery, and modularization

- Reused the existing ownership/recovery implementation from the earlier unmerged PR #707 and ported it onto the current main baseline `461c0a2b1deaf5f8af8486846f167da8185c580a`, preserving the concurrently merged release-watch improvements.
- Kept ownership boundaries explicit: repository worktree execution lock, checkpoint-watcher lifetime lock, watcher process identity, and durable task/PR state mutex are separate modules with separate responsibilities.
- Durable manual-task and PR state transitions are serialized across Python and PowerShell. The local state directory uses one shared path contract, and sequential local-state operations are pinned to the unique `autonomous-state-owner` Windows Runner label.
- Checkpoint metadata binds readiness to run/task/base SHA and process identity. Ambiguous process identity, access-denied inspection, failed termination/reaping, malformed metadata, and patch-size mismatch fail closed and preserve existing state.
- Fixed pending PR URL validation: the prior raw regular expression escaped the dot twice, rejecting valid GitHub URLs. Validation now parses the URL, enforces HTTPS and the GitHub host, rejects credentials/query/fragment, validates path segments, and requires the path PR number to match the durable record.
- Updated workflow contract tests to reflect the concurrency-safe design: manual task persistence executes inside the serialized controller job on the single state-owning Runner, rather than in an independent pre-gate job.
- Renamed exported PowerShell functions to approved verbs. The previous module import warning polluted stdout and caused the cross-language SHA-256 equality test to fail despite the digest being correct.
- Extracted GitHub REST/GraphQL transport and exact-SHA workflow polling into `autonomous_engineering_github.py`.
- Extracted PR discovery, validation, owner-review handoff, post-merge verification, and durable pending-PR publication into `autonomous_engineering_pull_requests.py`. The cycle controller retains its public CLI and compatibility functions and injects dependencies; the new modules do not import the controller.
- Exact-head CI on the corrected architecture head has not yet been rerun. Prior heads demonstrated passing Windows storage/recovery, Browser E2E and dependency audit, but Linux failed on stale static assertions that have been corrected. No green result is inferred from a prior SHA.
- The live Codex/Ollama run remains a separate runtime blocker: the previous target-host run failed because Codex CLI rejected a reserved built-in `model_providers.ollama` override. It must be fixed and tested before claiming live Autonomous Engineering operation.
- Target-host crash/restart, soak, staging restore/rollback, and owner acceptance remain external acceptance gates. No automatic deployment, destructive state cleanup, or user-data migration is introduced.

## 2026-11-12 — Codex/Ollama runtime and context validation

- Removed the implicit `gpt-oss:20b` fallback. The dashboard lists installed original Ollama models, excludes generated context variants, and saves only a model that exposes an architecture-specific context limit of at least 64k tokens and the `tools` capability.
- Added hardware-aware context selection from model KV-cache metadata, installed model size, and measured free physical RAM. The selector fails closed on missing metadata or insufficient headroom and persists a context-specific model variant without mutating the original model.
- Replaced the rejected reserved built-in provider override with the documented custom provider ID `ollama-local`, configured for the local Ollama Responses endpoint and no authentication. Timeout and retry settings now belong to this unique custom provider ID.
- Fixed the PowerShell-to-Python context bridge by writing JSON to an explicit temporary file and invoking `app/ollama_context.py --input-file`; the previous native stdin pipeline could reach Python as empty input and raise `Expecting value: line 1 column 1`. The temporary file is removed in a `finally` block.
- Added model metadata, context selection, explicit-file bridge, Codex provider, settings API, and browser UI regressions. Exact-head CI and the real Windows Codex/Ollama diagnostic remain pending.

- The first exact-head Linux focused run exposed two test-fixture issues: the low-memory case failed earlier than the intended 64k-capacity gate, and one metadata test accessed persistent settings without isolating its database dependencies. The test now uses a 10 GiB boundary case and mocks settings/hardware explicitly. A fresh exact-head CI run is still required.


## 2026-11-12 — PR #719 exact-head integration corrections

- Active implementation: PR [#719](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/719), branch `feat/autonomous-engineering-complete-final-20261112`, based on main `461c0a2b1deaf5f8af8486846f167da8185c580a`.
- The first combined runtime head `581ba179b2303a88bd2a1a8737479e38946aeeb6` exposed regressions in the shared LLM adapter: provider-routing helpers and model identity had been removed, and `chat()` no longer accepted output/context overrides. Follow-up commits restored OpenAI-compatible chat/embedding routing, provider-scoped model identity, direct learning-lane routing, and the bounded `num_predict`/`num_ctx_override` contract. The Codex regression was aligned with the documented custom provider ID `ollama-local`; the reserved built-in `ollama` namespace remains untouched.
- A subsequent focused checkpoint test exposed a real refactor defect in `scripts/autonomous_engineering_cycle_checkpoints.py`: the extracted watcher function referenced module globals (`os_name`, `sys`, `subprocess`, `ROOT`) instead of its injected dependencies. The watcher now uses `os_module.name`, `sys_module`, `subprocess_module`, and the injected `root`; `restore_checkpoint` retains its own `os_name` argument. The focused regression suite must pass on the new exact head before acceptance.
- Issue [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) explicitly prohibits automatic PR merge. The previous sentence in section 9 of `MASTER_ENGINEERING_PROMPT.md` that pre-authorized autonomous merge conflicted with that constraint; it has been replaced with owner-only manual merge and exact post-merge verification. Regression tests guard the UI and operations guide against reintroducing automatic-merge claims.
- Corrected user-facing page and operations documentation that incorrectly described automatic PR merging. The controller leaves validated PRs open for owner review, never calls the PR merge API, and advances only after the owner manually merges and exact post-merge CI succeeds. Manual task persistence documentation now matches the serialized concurrency-slot implementation.
- Exact-head CI snapshot on `92db74af655253f90caf7747c9ec2b87ed76ef9e`: focused checkpoint ownership/concurrency tests passed; Windows Storage (including real watcher start/stop/recovery, PowerShell-to-Python context bridge, fault injection, lock exclusion, PowerShell parsing, and SQLite restore/migration checks) passed; Browser E2E passed; dependency audit passed. The full Python suite was still running at the time of this snapshot. Subsequent prompt/status/log edits require fresh exact-head CI. No target-host Codex/Ollama tool-call smoke, soak, crash/restart acceptance, or staging restore/rollback is claimed.
- The full-suite run on that SHA subsequently completed with **2,127 passed, 2 skipped, 51 deselected, 7 failed**. Five failures shared a callable-shadowing defect in `ollama_status` (the injected context-variant predicate was overwritten by a bool and then used again); one dashboard test referenced documentation variables declared in a different test; one Codex test still expected the removed `--oss` arguments instead of the current custom-provider config. These were corrected in the follow-up commits; exact-head CI must verify them.
- No direct main write, auto-merge, deployment, destructive state reset, or user-data deletion was performed. Independent security review and target-host acceptance remain open.


## 2026-11-12 — PR #719 exact-head verification complete

- Exact tested head: `1528b86cdc0c0f70a17be2434e374ec7ede2c61c`, based on main `461c0a2b1deaf5f8af8486846f167da8185c580a`.
- Focused checkpoint/context/provider suite: **11 passed**.
- Full Python suite: **2,135 passed, 2 skipped, 51 deselected** in 226.49 seconds. No failures.
- Windows Storage regressions: **passed**, including explicit PowerShell-to-Python context-file bridge, real watcher start/stop/recovery, checkpoint fault injection, cross-process repository lock exclusion, PowerShell parsing, and SQLite migration/restore/staging cleanup.
- Browser E2E: **passed**. Dependency audit: **passed**. Deterministic lexical retrieval benchmark: **passed**. Fail-closed claim-to-test coverage benchmark: **passed**.
- Follow-up defects closed before this run: preserve the injected context-variant predicate in `ollama_status`; import `OllamaModelMetadataError` in the service module; place documentation fixtures in the correct dashboard test; align Codex argument tests with the custom `ollama-local` provider; include a human `merged_by` actor in the accepted-merge fixture; reject bot merge actors before post-merge validation or state cleanup.
- Issue #290 remains authoritative: no automatic PR merge, deployment, cloud provisioning, or remote execution. The controller never calls the merge API and accepts only a human merge actor; owner review and manual merge remain required.
- This CI proves repository tests and the configured Windows storage regression job only. A real target-host Codex/Ollama tool-call smoke, long-duration soak, crash/restart acceptance, staging restore/rollback, and independent security review (Issue #52) remain pending and are not claimed.
- No direct write to `main`, force-push, deployment, destructive state reset, or user-data deletion occurred. This verification snapshot is for the exact SHA above; any subsequent commit requires its own exact-head CI.

## 2026-11-13 — PR #742: enforce server-side confirmation for destructive AI-learning reset

### Root-cause analysis

- `POST /api/ai-learning/reset-learning-data` deleted captured topics, lessons, content versions, run history, and query traces after checking browser-worker quiescence.
- The exact confirmation phrase was enforced only by the browser UI. The API accepted a bodyless POST, so a local caller bypassing the UI could invoke the destructive operation without the confirmation step.
- Worker quiescence prevented concurrent writes but did not establish explicit user intent; these are separate safety invariants.

### Corrective change

- Add a strict Pydantic request contract requiring the exact phrase `RESET AI LEARNING DATA` and rejecting missing, legacy, or extra fields before the reset function is called.
- Update the active AI-learning UI to submit that phrase to the server.
- Add regressions proving invalid requests do not call the reset operation and a valid request invokes it once.
- Update the operator/testing instructions. The existing worker/lease checks and reset data semantics are unchanged.

### Data safety and validation

- No database, migration, stored lesson, course, task, or user data was modified by the implementation.
- Exact-head GitHub Actions for PR #742 are pending; no local or human test is claimed.
- Residual risk: the operation remains intentionally destructive after explicit confirmation and worker-quiescence checks. This fix does not replace backup/restore acceptance or independent security review.


## 2026-11-14 — Windows Codex sandbox mutex diagnosis (PR #757)

- Re-read target Runner logs and the upstream Codex Windows sandbox helper. The elevated helper opens `Global\CodexSandboxSetup` using a protected DACL granting full access only to LocalSystem and Builtin Administrators; the helper source explicitly describes the lock as limited to those identities. The configured Runner is deliberately non-admin, so the elevated helper is not a valid execution backend for it. This matches the exact `open sandbox setup mutex` runtime failure and upstream Codex issue #50163.
- The same run's standalone MXC probe passed. The subsequent MXC agent smoke was inconclusive because the prompt supplied Python `-c` syntax to `cmd.exe`; the log shows malformed quoting and command errors. The later elevated fallback produced the mutex error. These are separate failures and are no longer conflated.
- Replaced the smoke command with a shell-native workspace create/read/delete sequence, removed elevated mode from the default non-admin backend candidates, retained MXC first and restricted-token unelevated only as a smoke-tested fallback, added a 15-minute workflow-step timeout, and classified the mutex error in sanitized diagnostics.
- Added regression coverage for the explicit unelevated backend contract and mutex error classification.
- No Runner elevation, ACL modification, Codex binary patch, unsandboxed execution, Pause change, dispatch, task/checkpoint mutation, or direct write to main was performed.
- Validation is running on exact head `bace36d997d57a2063cc6123ca2902c6c8f5f967` and subsequent documentation commits will require a fresh exact-head CI pass. The target-host operational smoke remains pending while the durable Pause is enabled; this log does not claim the sandbox is operational yet.


## 2026-11-14 — Autonomous recovery circuit breaker (PR #757)

- Root cause: per-run retry limits alone did not bound repeated workflow-level recovery. A persistent runner/Codex failure could trigger another workflow after each bounded backoff indefinitely; the delay capped at 240 seconds but the retry count did not.
- Change: the recovery workflow now opens a circuit breaker after three consecutive failed/timed-out autonomous runs and exits without dispatching another run. Existing Pause checks remain first. The pending task and checkpoint are left untouched; an owner must inspect the first failing run and explicitly resume after the cause is corrected.
- Regression coverage: static workflow-contract tests verify the threshold, breaker-before-dispatch ordering, durable-state preservation, Pause gate, and bounded backoff.
- Safety: no Pause setting, Runner identity, ACL, sandbox policy, secret, task/checkpoint data, or main-branch content was changed. No autonomous run was dispatched by this change.


## 2026-11-14 — POSIX owner-loss regression follow-up (PR #757)

- Exact-head CI on `8f54402e4ef4bcb5041a9a890e78d841630b54ea` found two failures after 2,236 tests passed and 13 were skipped: the temporary owner harness could not import the repository's `scripts` package because Python placed the temporary script directory first on `sys.path`; and the early-child-exit test double had no `pid`, while the POSIX cleanup path dereferenced it unconditionally.
- Root causes were distinct from the process ownership design: a test-harness import assumption and an undocumented optional-process-identity assumption at the cleanup boundary.
- Corrective changes: the harness explicitly inserts the repository root derived from the test file's absolute path; POSIX cleanup now invokes process-group draining only when a valid positive PID is exposed. A missing PID cannot trigger cleanup against an unrelated process group.
- The regression remains enabled; no tests were skipped, deleted, or weakened. The POSIX owner-loss test still verifies that a live descendant is terminated after the output owner disconnects.
- Follow-up exact-head CI on commit `395e73df8d39449e77116e3a080deca770762e34` was started; dependency audit completed successfully, while full tests, Windows storage regressions, Browser E2E, and CodeQL were still running at the checkpoint. A further portability refinement changed the harness root derivation to use `Path(__file__).resolve().parents[1]`; its new exact-head matrix must be checked independently.
- Runtime safety: durable Pause remains enabled. No Runner, service, local process, task dispatch, or autonomous execution was started. No task/checkpoint/user data was changed.
- Residual acceptance: full exact-head CI, real target-host Codex sandbox smoke/soak, crash/restart acceptance, and independent security review remain open. The target-host gates are intentionally not run while the system is paused.


## 2026-11-14 — bounded checkpoint Git execution

- Deep review found a remaining unbounded subprocess path in `autonomous_engineering_checkpoint.py`: watcher snapshots and checkpoint restore used direct `subprocess.run` calls for Git commands and binary `git apply`. These operations bypassed the shared process-tree owner and had no hard deadline.
- Root cause: process ownership/deadline enforcement had been applied to controller and Codex commands, but the checkpoint module retained its older local subprocess helper.
- Corrective change: route checkpoint Git status/diff and patch-check/apply operations through `autonomous_engineering_command_runner.run_command`, with a 120-second per-command deadline and the same Windows Job Object/POSIX process-group cleanup contract.
- The command runner now accepts explicit text or byte stdin. Binary patch input is passed in byte mode and captured output is decoded only at the result boundary; the saved patch is never newline-translated or re-encoded.
- Regression coverage: byte-for-byte stdin preservation and an assertion that checkpoint Git delegates to the bounded process-tree runner. Existing checkpoint restore/recovery integration tests remain enabled.
- Operator documentation was corrected: recovery is no longer described as indefinite; it is bounded by two attempts/two hours per workflow run and a three-consecutive-failure circuit breaker. The pending task/checkpoint remain preserved while the breaker is open.
- Exact-head CI for these follow-up changes is required. Durable Pause remains enabled; no Runner, service, local process, task dispatch, or autonomous execution was started. No task/checkpoint/user data was modified.


### Binary stdin regression precision

The binary-input regression was tightened to include actual NUL, CRLF, and non-UTF-8 bytes, ensuring the test detects text-mode conversion rather than merely exercising a byte-looking payload. The test remains byte-for-byte and the exact-head CI must include this final test fixture.


## 2026-11-14 — exact-head repository validation passed (PR #757)

- Exact tested code/documentation head before this evidence-only update: `5a8a405e0141be2978a9a92a596d82a32174c73b`.
- Full Python suite: **2,240 passed, 13 skipped, 51 deselected in 176.72 seconds**. Focused checkpoint ownership/concurrency regressions: **11 passed in 5.61 seconds**.
- Windows storage/process/checkpoint regression job: **passed**, including real checkpoint watcher startup/stop/recovery, ownership and recovery fault injection, and process/lock checks.
- Browser E2E: **passed**. Dependency audit: **passed**. CodeQL: **passed**. Generated learning artifacts, repository-local Markdown links, module-time import-cycle guard, deterministic lexical retrieval benchmark, and fail-closed claim-to-test coverage benchmark: **passed**.
- Exact workflow evidence: [tests run 43627292329](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292329), [Browser E2E run 43627292307](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292307), [dependency audit run 43627292331](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292331), [CodeQL run 43627292305](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292305).
- This evidence covers GitHub-hosted CI and the configured Windows storage regression environment. It does not prove the actual user's non-admin Runner sandbox, live Codex/Ollama calls, long-duration soak, or target-host crash/restart acceptance.
- PR #757 remains draft and unmerged. Durable Pause remains enabled; no Runner/service/process or autonomous dispatch was started. No task/checkpoint/user data was modified.
- A status-document evidence update follows this tested head and therefore requires a fresh exact-head CI run; the prior green result is not attributed to the later SHA.


## 2026-11-14 — Windows identity and session portability audit

A portability audit after the process-ownership CI pass found that the durable-state lock
still used a `Local\\` named mutex with the creator token's default object ACL. That
contract was not suitable for cross-session/cross-account use. Python and PowerShell now
share a byte-range lock on `autonomous-durable-state.lock` in the configured state
directory (`msvcrt.locking` and `.NET FileStream.Lock`, byte 0, length 1). The lock file
is persistent metadata only; ownership is the kernel lock and is released on process exit.
A Windows PowerShell/Python interoperability regression and a static session-independence
contract test were added.

The main autonomous workflow and Windows sandbox diagnostic no longer pin Python to
`C:\\Program Files\\Python311` or Ollama to an individual user's profile. They resolve
both executables from the PATH of the actual Runner service identity. The default Runner
root now derives from `%ProgramData%`, not a fixed drive path. A regression test prevents
these account-specific paths from returning. Operational documentation now requires
Python/Ollama to be visible in the Runner identity's PATH and explains the separate
shared-state ACL contract.

The configured Runner and application identities remain installation parameters and
are resolved to SIDs on the target host at provisioning time. Unqualified names and
dot-local names resolve to the current machine; DOMAIN\\name and UPN identities remain
external identities and are not silently converted to local accounts. The application
principal may be a user or group. ACLs are granted only to the configured SIDs; the
built-in Administrators role is inspected solely to reject an elevated Runner, not
granted access to the data directories. The Runner remains non-administrator.

A follow-up source audit also found an undefined `$ollamaPath` reference in the Runner
preflight after `Get-Command ollama` had already resolved `$ollama.Source`; this is now
consistent. Windows identity normalization and ACL operations were extracted into
`scripts/AutonomousWindowsIdentity.psm1`, and Windows CI now exercises local, dot-local,
domain-qualified, and UPN normalization. No local Runner, service, process, or
autonomous task was started. Actual domain-account resolution, service logon, ACL
effective-access checks across two real accounts, and target-host crash/restart acceptance
remain pending.


## 2026-11-14 — Prevent per-user state-root fallback

The portability audit found one additional source of split-brain state: when PROGRAMDATA was absent on Windows, execution_state_directory() silently fell back to the current user's home directory. A relative AUTONOMOUS_ENGINEERING_PROGRESS_DIR could also resolve differently under different working directories. Windows now fails closed if PROGRAMDATA is unavailable, configured state roots must be absolute, and the existing POSIX default path is preserved to avoid stranding prior state. Regression tests cover both rejection cases.


## Final exact-head CI evidence — 2026-11-14

Exact tested code head: ab703a284752c80531e9f25e0b7ad53a04c453a0.

- Full Python suite: 2,244 passed, 13 skipped, 51 deselected in 243.29 seconds.
- Focused checkpoint ownership/concurrency regressions: passed.
- Windows storage/process/checkpoint regressions: passed, including Python/PowerShell shared file-lock interoperability and PowerShell parser checks.
- Browser E2E, dependency audit, and CodeQL: passed.
- Generated learning artifacts, repository-local Markdown links, import-cycle guard, deterministic lexical retrieval benchmark, and fail-closed claim-to-test coverage benchmark: passed.

Evidence: Tests/Windows regressions https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863471 ; Browser E2E https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863440 ; Dependency audit https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863452 ; CodeQL https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863507 .

The subsequent documentation-only evidence update does not change runtime code and is followed by a fresh exact-head CI run. Target-host cross-account ACL verification, non-admin sandbox smoke/soak, crash/restart acceptance, and independent security review remain pending. Durable Pause remains enabled; no Runner, service, or autonomous process was started.


## 2026-11-15 — Windows local test isolation and shared lock ownership

The target-host full suite exposed five failures (2,255 passed, 8 skipped, 51 deselected). Root-cause review showed three state-lock failures were test isolation defects, not evidence that the production ACL should be weakened: checkpoint watcher tests replaced checkpoint data paths but independently resolved the lock under machine-scoped `%ProgramData%`; two PR-publication tests likewise used the production durable-state root instead of an injected temporary root. The production shared root and its role-specific ACL contract remain unchanged.

Checkpoint operations now derive the lock path from the exact `state["directory"]` returned with their data paths, preventing one operation from resolving data and lock roots independently. PR-publication tests inject a temporary execution-state directory. The POSIX process-group ownership integration test is now explicitly platform-gated on Windows; it remains active on POSIX. The Windows Codex early-exit test double now exposes the `CREATE_SUSPENDED` constant required by the real process-job interface rather than failing before the behavior under test.

A small shared primitive, `autonomous_engineering_file_lock.py`, now owns OS-specific byte-zero locking, bounded acquisition, release, and finite-timeout validation. The durable-state and checkpoint-store adapters retain separate filenames and lock domains while delegating platform mechanics to this one implementation. The PowerShell durable-state byte-range contract is unchanged. Architecture regression coverage enforces this dependency boundary.

No production ACL, Runner identity, user/task/checkpoint data, pause state, workflow security setting, or sandbox setting was changed. Exact-head GitHub CI and a repeat of the full Windows target-host suite are still required; the earlier local result remains failed and is not reclassified as passed.

The first focused CI pass on this change set caught one additional stale test double: the readiness test replaced `_write_snapshot_unlocked` with a function that did not accept the newly explicit `state` argument. The test double now consumes the resolved state mapping, so its fixture validates the same state/lock-root invariant as production. The failed focused run is retained as failed evidence; a new exact-head run is required.

The next focused CI attempt exercised the updated mock successfully but exposed one remaining assertion using the old local variable name after the fixture was renamed to `state_root`. The assertion now checks the same injected root. The focused run again remains failed evidence; the next exact-head run must verify the complete set.

## 2026-11-15 — Autonomous recovery failure classification

### Evidence and root cause
- Run [43695676192](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43695676192) completed its `schedule-gate` successfully but failed in `codex` step `Persist manual task under the controller's runner and concurrency ownership`. Its exact error was `Another manual task is still pending`; all later setup and controller steps were skipped. This was a rejected new task submission, not a failed task execution.
- The recovery workflow counted every `failure`/`timed_out` run without inspecting job/step outcomes. It therefore included admission failures in the execution streak. Its circuit-breaker branch used exit code 0, so GitHub displayed a green recovery run even though no recovery was dispatched ([run 43695720003](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43695720003)).
- The pending task and owner record are intentionally single-slot durable state. Replacing them or enabling `replace_pending_task` would discard the original accepted task's ownership semantics; no such change is made.

### Corrective implementation
- Extracted GitHub workflow failure classification and streak policy into `scripts/autonomous_engineering_recovery_policy.py`; the policy counts only failed/timed-out controller executions, excludes schedule-gate and manual-task admission rejections, and blocks on unknown job/step shapes.
- Extracted API pagination, history traversal, bounded backoff, dispatch, and visible reporting into `scripts/autonomous_engineering_recovery.py`.
- Simplified `.github/workflows/autonomous-codex-recovery.yml` to check out trusted `main` without persisting credentials and invoke the testable recovery coordinator.
- An open circuit breaker or blocked/unknown recovery now writes a job summary and error annotation and exits non-zero. Admission failures are not misreported as task-execution failures and do not trigger an automatic replacement dispatch.
- Recovery history traversal detects a newer `main` workflow run and suppresses stale events both before and after backoff, preventing duplicate dispatch if another run takes ownership during the delay.
- Added policy tests for admission rejection, schedule-gate failure, retryable execution failure, timeout, malformed/unknown classification, streak exclusion, success reset, and missing trigger history. Added coordinator tests for admission blocking, breaker exit status, dispatch payload, pause/scheduled mode, stale-event suppression, post-backoff ownership revalidation, and append-only Job Summary reporting; updated workflow wiring tests.
- Updated ADR-021 and the operational runbook. No pending task, owner metadata, checkpoint, Pause value, Runner identity, ACL, or user data was changed; no recovery dispatch was issued.

### Validation
- Implementation branch: `fix/autonomous-recovery-failure-classification-20261115`.
- Exact tested head: `aadb11fa6297d30e1c3c86505a2445132968873a`.
- Full Python suite: **2,277 passed, 13 skipped, 51 deselected** in 188.34 seconds.
- Windows storage regressions: success. Browser E2E: success. Dependency audit: success. CodeQL: success.
- Exact-head evidence: tests/Windows [run 43698926554](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43698926554); Browser E2E [run 43698926541](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43698926541); CodeQL [run 43698926543](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43698926543); dependency audit [run 43698926524](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43698926524).
- PR #760 exact head `fb52bd4f99d7f38c200b021afe8247d373844484`: tests/Windows [run 43697193784](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43697193784), Browser E2E [run 43697193839](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43697193839), CodeQL [run 43697193801](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43697193801), dependency audit [run 43697193774](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43697193774): all successful.
- Target-host Windows full-suite rerun, real recovery execution, and owner acceptance remain pending; no result is claimed.

## 2026-11-14 — PR #757 follow-up: controller-owned POSIX Codex process group

### Root cause
- The original POSIX process group was created by the Codex runner itself. If that runner crashed while its progress owner remained alive, the owner did not know the group ID and could start a retry while descendants remained.
- The owner-loss monitor was still necessary for the opposite failure: if the progress owner died, the runner had to terminate the inherited tree itself.

### Corrective change
- Added autonomous_engineering_process_group.py as the shared POSIX process-group termination/drain contract.
- Treat a broken owner output pipe as an ownership-loss signal. The runner now kills its inherited group even if the pipe failure arrives before the next parent-ancestry poll; stderr diagnostics are best-effort so they cannot block cleanup.
- The progress owner starts the Codex supervisor in a dedicated session/process group. Codex inherits the same group through --parent-group-managed.
- When the supervisor exits, progress sends SIGTERM, waits, escalates to SIGKILL, and confirms no live non-zombie members remain before returning.
- If the progress owner disappears, the Codex runner detects the missing owner ancestry and kills its complete inherited group.
- The command runner and direct Codex runner reuse the shared process-group helper; cleanup behavior is no longer duplicated across modules.
- Added regressions for supervisor crash while owner is alive, direct owner draining after runner exit, and owner exit while the runner is blocked forwarding a large output chunk.

### Validation boundary
- Exact-head CI is required for the new POSIX and Windows owner-bound tests. No target host, Runner, Codex, Ollama, or autonomous service was started; durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: controller owns the Windows Codex job

### Root cause
- The prior Windows design duplicated an inner Job Object handle into the progress owner so descendants would die when that owner exited. If the Codex supervisor crashed while the progress owner remained alive, the owner retained the handle but could not terminate the job before starting a retry.
- This left a possible overlap between a crashed supervisor's descendants and the next Codex attempt.

### Corrective change
- Moved the production Windows Job Object to autonomous_engineering_progress.py, the process that directly owns the Codex supervisor.
- The progress process starts the supervisor suspended, assigns it to the kill-on-close job, then resumes it. Codex and all descendants inherit job membership.
- The runner receives --parent-job-managed and does not create a second job. When the supervisor exits, the progress owner drains the job; residual descendants are terminated and the owner waits for the Job Object to become signaled before returning.
- If the progress owner crashes, its final Job Object handle closes and the OS terminates the complete tree. Assignment failure explicitly kills/reaps the suspended wrapper.
- Added a Windows regression that crashes the supervisor after spawning a child and verifies the child is gone while the progress owner is still alive.

### Validation boundary
- Exact-head CI is required. No target Runner, Codex, Ollama, or autonomous service was started; durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: wait for process-tree drain

### Additional root cause
- The first process-tree supervisor sent termination signals and closed Job Objects, but those operations initiate asynchronous shutdown. The controller could return and release its repository lock before every descendant had actually exited.
- On Windows, a process created suspended but not successfully assigned to the Job Object was outside the job's kill-on-close boundary; merely closing the job would leave that suspended process alive.

### Corrective change
- Added a bounded Windows Job Object wait using the Job Object's signaled state. The controller now terminates any remaining job members and waits for the object to become signaled before returning.
- POSIX cleanup now waits for all live (non-zombie) members of the owned process group, escalates from SIGTERM to SIGKILL, and fails closed if live members remain after the cleanup deadline.
- Windows assignment-failure cleanup explicitly kills and reaps a child that never entered the Job Object.
- Added tests for synchronous POSIX descendant shutdown, Windows Job Object drain before return, and suspended-child cleanup after assignment failure.

### Validation boundary
- Exact-head CI is required for these changes; earlier green CI applies only to the preceding commit and is not evidence for this follow-up.
- No target-host process, Runner, or autonomous service was started. Durable Pause remains enabled.

---


## 2026-11-14 — PR #757 follow-up: controller command process-tree ownership

### Root cause
- The first timeout implementation bounded `subprocess.run` but relied on its direct-child termination behavior. That does not guarantee termination of grandchildren on Windows or POSIX.
- A child process could therefore continue writing after a test/validation command timed out and the controller unwound its repository lock. A command that exited successfully could also leave a background descendant alive.

### Corrective change
- Added `scripts/autonomous_engineering_command_runner.py` as a focused process-tree execution boundary for all controller commands.
- Windows commands are created suspended and assigned to a kill-on-close Job Object before they can spawn children; failure to establish the Job Object is fail-closed.
- POSIX commands run in a dedicated process group; the group is terminated on timeout and after the direct command exits, preventing background descendants from surviving the command.
- Kept the existing default/test/PR-validation deadlines and timeout diagnostics. No command can silently fall back to direct, unowned subprocess execution.
- Added regressions for descendant cleanup on timeout, descendant cleanup after a successful parent exit, and timeout argument validation.

### Validation
- Exact-head CI is required for this follow-up. No target-host command execution or Runner activation was performed.
- Durable Pause remains enabled; no task/checkpoint data, host configuration, Runner identity, ACL, or merge state was changed.

---


## 2026-11-14 — PR #757 follow-up: bounded task retries and command deadlines

### Root cause

- The Codex invocation had a 30-minute deadline, but `scripts/autonomous_engineering_cycle.py` restarted the same task inside an unconditional `while True` after Codex failure, a missing completion marker, local test failure, or exact-head CI failure.
- The only total limit was the six-hour GitHub Actions job timeout. Three or more failed Codex sessions could therefore consume most of a runner window, and the task could repeat again in the next recovery run.
- Controller subprocesses (including test and validation commands) also used `subprocess.run` without per-command timeouts.

### Corrective changes

- Added a small, pure `RetryPolicy` module with a maximum of two Codex attempts and a two-hour per-run task budget. The first exhausted limit stops the current run.
- Budget exhaustion does not clear the task, branch, pending PR state, or checkpoint. The existing recovery workflow resumes the same task in a later run; no new task is selected.
- Added explicit subprocess deadlines: five minutes by default, fifteen minutes for the full Python suite, twenty-five minutes for exact-head PR publication/validation, and a parent deadline 30 seconds beyond the Codex runner's 30-minute hard limit.
- Each Codex, verification, and PR-validation process is additionally capped by the remaining two-hour task budget; no new long phase starts after that budget expires.
- Added unit and controller-level regression tests for retry-budget boundaries, exhausted attempts, task preservation, command deadlines, and timeout diagnostics.
- The official Codex Windows sandbox documentation confirms that `unelevated` has weaker network isolation and lacks denied-read-path support. The workflow now tests MXC by default and requires the explicit `AUTONOMOUS_ENGINEERING_ALLOW_UNELEVATED_SANDBOX=true` repository variable before considering that weaker fallback; default remains false.
- Added ADR-021. The process-tree ownership and sandbox security decisions in ADR-020 remain unchanged.

### Validation status

- An earlier exact-head run exposed one stale assertion: it expected only the prior `mxc`/`elevated` error text after the supported restricted `unelevated` backend was added. The assertion was aligned with the current contract and a positive unelevated argument-construction test was added; no assertion or safety check was removed.
- Latest implementation commit: `5600779485920efd10831c6164efd61e48f3a87c` before documentation-only follow-ups. Exact-head CI for the final commit is pending and must be read from GitHub before claiming validation.
- Target Windows Runner smoke, model-latency measurement, crash/restart soak, and independent security review remain pending. Durable Pause remains enabled; no dispatch, merge, Runner privilege, ACL, or user-data change was made.

---


## 2026-11-14 — PR #757: owner-bound Codex process lifecycle

### Root-cause analysis

- Main already had separate contracts for workflow concurrency, repository worktree locking, durable task/PR state serialization, and checkpoint-watcher ownership (PR #719). Those contracts protected state transitions, but the Codex child process was not bound to the lifetime of its controller.
- If a controller process exited unexpectedly, the OS released its worktree lock. A Codex descendant could remain alive and continue writing, so a later recovery run could acquire the lock while the old model process was still active.
- Codex provider settings amplified stalls: 900,000 ms stream-idle timeout, 10 stream retries, and 4 request retries. The smoke invocation had no separate hard process deadline.

### Five-why root-cause chain

1. Codex could outlive its Python owner because the child process was not tied to the owner's lifecycle.
2. It was launched as a normal subprocess with streamed output and no process-tree kill boundary or hard deadline.
3. The worktree lock correctly released when its controller exited, but it did not own or terminate descendants.
4. Existing recovery tests covered state locks and checkpoint watchers, not an owner crash with a live Codex descendant.
5. The smoke path inherited a 15-minute stream-idle timeout, 10 stream retries, 4 request retries, and no separate wall-clock limit.

Evidence and the full blast-radius analysis are recorded in ADR-020 and the PR description.

### Corrective changes

- Added `scripts/autonomous_engineering_codex_runner.py` as a focused process-supervision boundary. It captures the owning process ancestry with PID and OS creation time, rejects missing/reused/unverifiable owners, streams JSONL without blocking deadline checks, and enforces a 300-second smoke or 1,800-second task deadline.
- Added `scripts/autonomous_engineering_process_job.py`. On Windows, the supervisor joins a kill-on-close Job Object and duplicates a job handle into the owning progress process; Codex and descendants inherit membership. The supervisor monitors owner ancestry and uses TerminateJobObject on timeout/owner loss. If the supervisor crashes, the owner-held handle keeps the job alive until the progress owner exits, when the final handle close terminates surviving descendants. On POSIX, Codex runs in a new process group and timeout/owner loss terminates and reaps the group.
- Smoke uses 120-second stream idle timeout with zero provider retries. Normal tasks use 300-second idle timeout, two stream retries, and one request retry.
- Added ADR-020 and regression coverage for owner-chain loss/PID identity, hard timeout, descendant cleanup, smoke/task configuration profiles, and Windows supervisor-crash recovery using the owner-held Job Object handle. Existing durable state locks, checkpoint watcher lifecycle, task payloads, and merge policy remain unchanged.

### Validation and residual risk

- Draft PR: https://github.com/cognitive-kernel/Personal-AI-assistant/pull/757
- Implementation head when the PR was opened: `858a724ff8e2c007f4fb4b2a6d2406ecee6dfcff`. GitHub tests, dependency audit, CodeQL, and browser E2E were queued at that time; no green exact-head result is claimed.
- The existing autonomous run `43592197032` remained in the old Step 13 smoke on the pre-change main SHA. It does not validate this PR.
- Windows Job Object behavior, target-host model latency, long-duration soak, and crash/restart acceptance require the actual Windows Runner and remain pending.
- Safe pause remained enabled; no workflow, secret, repository variable, user data, or PR merge state was changed by this task.

---

## 2026-11-11 — PR #709: research-first learning with gpt-oss:20b

### Root-cause analysis

- The primary local `learning-form` previously created one lesson job directly. It did not research the subject first, construct a complete ordered syllabus, or coordinate lessons as a serialized course. The fixed curriculum catalog was also presented as an enrollment path.
- The new curriculum task now discovers complementary web sources, validates and persists the outline/provenance, then creates only the first lesson execution job. The ordered syllabus itself is durable in `learning_path_topics`; subsequent execution jobs are created only after successful completion of the preceding lesson.
- A follow-up review found two completeness risks: an 800-token outline budget could truncate a 40-topic JSON syllabus, and the installer selected the learning model from environment/default values without reading the model the application would actually load from its existing SQLite settings. The latter could install a different model from the persisted setting or install legacy `qwen3:8b` immediately before migration changed it to `gpt-oss:20b`.

### Corrective changes

- Increased outline generation and its single repair attempt to a bounded 4,096 output tokens and recorded the allowance in ADR-019 and learning documentation. Both requests now require an 8,192-token context, subject to model maximum and the runtime's safe RAM budget; if the host cannot provide it, inference fails before a partial syllabus can be persisted. The JSON repair receives the same output/context budget as the first attempt.
- Normalized research query strings in every checkpoint, including the validated-outline checkpoint, so a resumed task does not discard its completed query ledger and repeat web research.
- The bootstrap now loads the project's `.env` before model resolution, reads the existing settings database read-only, installs the persisted learning model, maps only the former built-in `qwen3:8b` default to `gpt-oss:20b`, and preserves explicit custom model settings. Invalid saved model settings fail closed.
- Added regression coverage for model resolution (fresh install, persisted custom model, legacy default, environment override, malformed setting), full outline output allowance, and normalized checkpoint recovery.

### Validation

- Exact-head code commit: `bc5de1b891526930f1b4b766505843e03c499410`.
- GitHub Actions: **1,971 passed, 50 deselected**; Windows storage regressions, dashboard smoke/browser E2E, dependency audit, generated-artifact verification, 94 Markdown links, import-cycle checks, deterministic retrieval benchmark, and claim-to-test coverage benchmark (10/10) passed.
- These are repository/CI results, not a live `gpt-oss:20b` inference run on the owner's Windows host. RAM use, latency, restart recovery under real model load, and Persian/English lesson quality remain unverified. PR #709 remains Draft and unmerged in accordance with the mandatory target-host gate in MASTER_ENGINEERING_PROMPT.

---

## 2026-11-07 — Owner Windows development environment baseline

Captured from the owner's PowerShell output on 2026-11-07. This is a user-reported workstation snapshot, not a CI-runner inventory.

- Working directory: `D:\Projects\Personal-AI-assistant-main`
- Shell: Windows PowerShell
- Python: `3.11.9`
- Codex CLI: `0.166.0`
- Ollama: `0.40.13`
- Installed Ollama models at capture time:
  | Model | Model ID | Reported size |
  |---|---|---:|
  | `gpt-oss:20b-codex-64k` | `4830dbfde727` | 13 GB |
  | `gpt-oss:20b` | `f38aa0c53da5` | 13 GB |
  | `gemma4:12b` | `6114515d63c1` | 8.0 GB |
  | `qwen3:14b` | `bdbd181c33f2` | 9.3 GB |
  | `qwen3:8b` | `500a1f067a9f` | 5.2 GB |
  | `qwen2.5:7b` | `845dbda0ea48` | 4.7 GB |

Use this recorded baseline in subsequent troubleshooting instead of repeatedly asking for these version/model details. Recheck only when a relevant version or installed model is changed, or when fresh runtime evidence is specifically required. The model inventory and reported modification times are time-sensitive and must not be treated as permanent state.

---

## 2026-11-07 — PR #702: persistent Ollama context and reliable Codex smoke evidence

### Evidence-based diagnosis

- `main` now includes PR #701 as merge commit `a9c4522e94cf1558b616ca98510d1b8654e8e53e`; its durable-task and recovery changes are not being repeated here.
- Windows diagnostic run [42355938096](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42355938096) confirmed that the non-admin Runner can execute the official MXC compatibility probe and direct `cmd.exe` + Python probe. Those checks returned `MXC_SERVICE_OK` and `MXC_CMD_PYTHON_OK`.
- The same run's Codex JSONL summary recorded five command starts/completions, zero agent messages, a completed turn, and 33,753 input tokens. The run failed the acceptance gate; it did not prove that the Codex tool path worked.
- The previous context preflight sent `options.num_ctx=64000` only on its own `/api/generate` request. Codex later opens independent requests for the selected base model, whose effective default remained 8,192. Ollama's current guidance requires at least 64k for coding tools and supports a persistent `PARAMETER num_ctx` in a derived Modelfile.
- The previous evidence parser required exactly one model-generated command and read the command string only from the completion event. That is brittle: command counts are model-controlled, and the Codex JSONL lifecycle must be correlated by item ID rather than assuming all fields are repeated in both events.

### Corrective changes on the dedicated PR branch

- `scripts/verify_ollama_context.ps1` now creates a separate `<selected-model>-codex-64k` model variant through Ollama's local `/api/create`, derived from the selected model with persistent `num_ctx=64000`. It verifies the saved Modelfile parameter through `/api/show`, loads the variant without request-level context overrides, and checks actual allocation through `/api/ps`.
- The original selected model and Ollama server settings remain unchanged. The alias shares the base weights; no second model download, server restart, administrator credential, or privilege change is required. If 64k cannot be allocated, the workflow fails before Codex.
- Both the Windows diagnostic and autonomous engineering workflows now pass the derived model to Codex and re-load/verify its saved 64k default after Codex execution.
- `codex_smoke_evidence` now correlates command start/completion events by ID, uses the start event's command when the completion omits it, requires every observed command to complete successfully, and requires exactly one command to prove the complete workspace create/read/delete marker. It no longer requires the model to emit exactly one command overall.
- Evidence JSON contains only bounded status/exit-code/fragment booleans and IDs; raw command text, output, and agent-message text are not persisted.
- The diagnostic smoke no longer requires a final natural-language agent message: its contract is a completed, non-failed turn plus verified workspace command evidence. This does not weaken real autonomous task completion, which still requires the exact machine-readable task marker and owner-verified PR lifecycle.
- Regression coverage now includes completion events without a repeated command, multiple successful command events with one verified probe, failed/mismatched/duplicate events, redaction, and persistent-context enforcement in both workflows.
- The diagnostic workflow is enabled for this dedicated branch so the self-hosted Windows job can be dispatched against the PR head.
- Diagnostic cleanup now queries the actual `GITHUB_REF_NAME`, cancels only older queued runs, and preserves an active sandbox job. The Codex probe uses non-login `cmd.exe`, a bounded 25-minute step/30-minute job timeout, and an exact branch/SHA run label.
- Item-level Codex error events are retained in smoke evidence and fail closed; the diagnostic smoke's final natural-language message is optional, while actual autonomous task completion markers remain mandatory.

### Validation and residual risk

- Exact-head GitHub CI for the updated PR head is pending; no test result is inferred from earlier commits.
- The real Windows Runner diagnostic must pass on the final PR head, including the post-Codex 64k allocation check. The prior run remains a failure and is not retroactively reclassified.
- Target-host memory/performance soak at 64k, full autonomous task execution, restart/recovery, staging restore/rollback, and owner acceptance remain open.
- PR #702 remains unmerged. No direct write to `main`, unsandboxed fallback, elevation, or automatic merge was performed.
- Issue #290 remains the overall acceptance tracker; Issue #52 still requires independent security review.


## 2026-11-02 — PR #680: continuous autonomous engineering controller

- Current implementation branch: automation/codex-engineering-agent-rebased; current PR head: c943990de467694bc39bcee06738d75446007a73; base main: 60597e13e70a3014f6a1871290cf843d188ca45e. PR #680 is open, mergeable, and not yet merged.
- The last fully validated code head before the latest documentation/dashboard refinements was abdbf7ba738a1ec72078bc4c5acb834e29c7a270. Its exact-head CI passed: 1,871 tests passed, 49 deselected; Windows storage regressions passed; Chromium dashboard smoke passed; dependency audit passed; fail-closed claim-to-test evaluation passed 10/10 with zero false accepts. Runs: tests + Windows storage #41517918282, browser E2E #41517918348, dependency audit #41517918279. The current PR head c943990de467694bc39bcee06738d75446007a73 has new exact-head checks in progress and must be revalidated before merge.
- The trusted controller performs one bounded engineering task per Windows self-hosted workflow run. Codex uses local Ollama and receives no GitHub workflow token. The controller alone creates/publishes a non-draft PR, dispatches independent exact-SHA checks, verifies unchanged PR head and main base, merges the validated SHA, verifies the resulting main commit, and dispatches the next run.
- Continuous mode is the default. It self-starts after a main update or hourly heartbeat when no other run is active. A duplicate-run guard suppresses overlapping manual, scheduled, and recovery triggers. Scheduled mode supports exactly 1, 2, 4, 6, 12, or 24 hours. There is no overall task-count or run-count cap; each individual GitHub Actions job remains bounded by the six-hour platform limit.
- The Windows checkpoint watcher persists allowlisted worktree changes and the structured agent plan outside the repository. Recovery restores only against the exact immutable base SHA. Manual tasks are persisted in a repository Actions variable until a confirmed merge. Failed/timed-out cycles retry indefinitely with exponential backoff of 30, 60, 120, then 240 seconds; only the owner's explicit Pause control stops the queue.
- Dashboard controls include settings, manual task dispatch, pause, resume, emergency cancel, live plan/phase progress, and scorecard history. Progress is reconciled with the actual single-job workflow; legacy awaiting_review status no longer freezes the dashboard.
- The code and GitHub-hosted checks are verified on the exact head abdbf7ba738a1ec72078bc4c5acb834e29c7a270; this does not prove the user's Windows host is provisioned or that a real self-hosted cycle has completed. Runner service/account, shared-storage ACL, GitHub CLI browser authorization for the local dashboard, Ollama model/context readiness, first live cycle, soak/recovery/rollback, human acceptance, and independent security review remain external operational gates. No deployment or database mutation is performed.
- Classic branch-protection details could not be read through the connected GitHub integration. No branch-protection bypass or disabling was attempted; the controller will fail closed if repository policy rejects the merge.



This file is the durable session handoff required by `docs/MASTER_ENGINEERING_PROMPT.md`. It records repository facts and evidence, not an assertion that the full project is accepted.


## 2026-11-01 — PR #680 final pre-pull engineering review

- Current base: `main` SHA `60597e13e70a3014f6a1871290cf843d188ca45e`. The feature remains isolated on `automation/codex-engineering-agent-rebased`; no direct-main write, merge, deployment, or history rewrite was performed.
- Exact reviewed PR head: `c7ec867df63baac9dec74b736b65a64284a525e4`; PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) is open, Draft, and unmerged.
- Final review corrected progress semantics: the displayed plan percentage is completed/total structured Codex plan items (equal-weight task count, not estimated effort). Workflow phase and active step are separate; plan completion may reach 100% before validation and PR publication finish.
- Project history is evidence-safe: the workflow snapshots the trusted `main` scorecard before Codex starts; the original baseline is persisted separately; new points are added only when accepted scorecard percentages change on `main`. Unmerged candidate scorecard changes and unchanged percentages do not create chart points.
- Live progress starts before prerequisite checks. The current plan percentage is retained through tests, quality gates, GitHub validation, and draft-PR publication. The workflow fails closed if progress telemetry cannot be persisted.
- Security hardening: candidate patches cannot modify `pyproject.toml`; Codex explicitly selects Ollama with `--oss --local-provider ollama`; app and non-admin Runner accounts have separate checks; the Runner is rejected if it is a local administrator; the Runner account does not use GitHub CLI authentication; the Runner receives Modify on telemetry while the app receives read/execute only.
- Windows setup documentation now distinguishes app and Runner accounts, includes separate readiness scripts, explains the 64k Ollama context requirement, and identifies target-host checks that remain external.
- Exact-head CI for `c7ec867df63baac9dec74b736b65a64284a525e4` passed:
  - Tests: **1,840 passed, 48 deselected**.
  - Deterministic lexical retrieval benchmark: passed.
  - Fail-closed claim-to-test coverage benchmark: **10/10**, zero failed cases.
  - Windows storage regressions: passed.
  - Chromium dashboard smoke: passed.
  - Dependency audit: passed.
  - Actions: [tests and Windows regressions](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589102), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589078), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41268589074).
- Pull readiness is limited to checking out the feature branch. The PR is not merged. Before enabling scheduled operation or merging, the owner must complete Windows Runner registration, verify the dedicated non-admin account and ProgramData ACLs, validate the 64k Ollama context and performance/soak on the target host, and obtain the independent security review. Manual keyboard/screen-reader and target-host usability reviews also remain open.

## 2026-10-31 — resumed engineering execution

### Source of instructions and baseline

- Operating protocol: [`docs/MASTER_ENGINEERING_PROMPT.md`](MASTER_ENGINEERING_PROMPT.md), read from branch `docs/master-engineering-continuity-prompt`, blob `f9b67598a3cec5efb5d63ecd7cb5496732576478`.
- Repository: `cognitive-kernel/Personal-AI-assistant`.
- `main` after PR #669 language-evaluator merge: `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`.
- Previous application-code baseline: `a23760805310154d83e47489eddf00fc9b91c7f6`.
- No production database, local user data, or target-host state was accessed or modified.

### Completed work

| Task | Root cause / purpose | Result | Exact evidence |
|---|---|---|---|
| Engineering status synchronization (PR #664) | Five status/acceptance documents lagged behind PR #666 and the verified CI baseline. | Merged documentation-only update. | Merge `48aafa2a2859c74c8fe3473b8f2f1e6dfe474dfe`; exact PR head `19a95d93702d6281bdf6ae065a309a9b133de746`. |
| Durable automatic lesson follow-up (PR #667) | `_continue_lessons` kept later approved topics in process memory and persisted each run only immediately before browser work. A provider error or process interruption could leave later topics without durable queue records. | Automatic follow-up now persists all eligible approved topics as independent FIFO runs before browser capture, then relies on the existing dispatcher/lease/retry/recovery path. Added a regression proving the whole batch is queued before provider work can start. No schema migration. | Merge `6f601e8cc210419392bfbd1affb9590db978dd3a`; exact PR head `810fe450668ff6c3e0e5b74c286533abb32dfb55`. |

### CI evidence

- PR #664 exact head `19a95d93702d6281bdf6ae065a309a9b133de746`:
  - Tests: **1,800 passed, 47 deselected** in 206.89 seconds.
  - Windows storage regressions: passed.
  - Chromium dashboard smoke: passed.
  - Dependency audit: passed.
  - Markdown links: 88 files passed.
  - Import-cycle checks: passed.
  - Deterministic claim-to-test coverage benchmark: 10/10.
  - Actions: [tests](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570053), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570102), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212570079).
- PR #667 exact head `810fe450668ff6c3e0e5b74c286533abb32dfb55`:
  - Tests: **1,801 passed, 47 deselected** in 214.33 seconds.
  - Windows storage regressions: passed.
  - Chromium browser E2E: passed.
  - Dependency audit: passed.
  - Markdown links: 87 files passed.
  - Deterministic claim-to-test coverage benchmark: 10/10.
  - Actions: [tests](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765586), [browser E2E](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765242), [dependency audit](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41211765399).
- Post-merge workflows for `48aafa2a2859c74c8fe3473b8f2f1e6dfe474dfe` and `6f601e8cc210419392bfbd1affb9590db978dd3a` were still running at the time this entry was written. Do not mark post-merge CI complete until exact-SHA runs finish successfully.

### Acceptance gates still open

- Issue [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) remains open.
- Issue [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52): independent security review of the Ollama loopback boundary is still required; implementation tests are not a substitute.
- Target-Windows-host baseline, load/soak, crash recovery, staging restore and rollback rehearsal remain unverified here.
- Live Persian/English model evaluation and human adjudication remain open. Deterministic/lexical CI benchmarks do not prove semantic correctness.
- Manual keyboard-only, screen-reader and rendered-state accessibility review remain open.
- Owner-reported legacy database migration completion remains owner-reported until independent target-host evidence is attached.

### Progress accounting

A provisional weighted scorecard is now defined in [`docs/ACCEPTANCE_SCORECARD.md`](ACCEPTANCE_SCORECARD.md). Using its published gate weights and stage factors, the current snapshot is **57.37% engineering completion** (`54.50 / 95 × 100`, excluding external-only gates) and **54.50% overall acceptance progress** (`54.50 / 100 × 100`). These are explicitly provisional progress measures, not release approval; weights and status assignments must be revised only with dated evidence and rationale.

### Next actions

1. Investigate source discovery/provenance reliability in the live-model answer pipeline; distinguish provider/environment failures from application defects and add a reproducible regression for any confirmed code defect.
2. Reconcile historical branches without deleting unmerged useful work.
3. Recalculate the scorecard only when new evidence changes a gate.
4. Keep target-host, human-adjudication and independent-review gates open until the responsible operator/reviewer supplies evidence.


### Continuation update — same session

- PR #668 merged as `eec03b39e53399bb8ee21a15b9e8cb4930159c25`; its final exact head was `0bcd2a93bbf4516f180ac9fc3d8c647380545ade`. Tests, Windows storage regressions, dashboard smoke, browser E2E and dependency audit passed on that head: [tests #41213673355](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673355), [browser E2E #41213673417](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673417), [dependency audit #41213673381](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41213673381).
- PR #668 adds this log, the weighted scorecard, and synchronizes five existing status/acceptance documents after PR #664 and #667.
- Current `main` is `eec03b39e53399bb8ee21a15b9e8cb4930159c25`; its dependency audit passed [#41215789470](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789470), while post-merge tests [#41215789440](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789440) and browser E2E [#41215789465](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215789465) were still running at this update.
- PR #669 is the next code workstream: wrong-language answers were not rejected by the offline evaluator. The 65% expected-script threshold now matches the `dominant_script` classification, with symmetric 60% mixed-script rejection and exact 65% acceptance regressions. Latest head `bedf5f54bb55dd2cf64b267b9b5561436820ac61`; tests/browser E2E are running, dependency audit passed [#41215830502](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830502).


### Verified main CI completion — 2026-10-31

- Post-merge CI on `6f601e8cc210419392bfbd1affb9590db978dd3a` completed successfully: 1,801 passed / 47 deselected; Windows storage regressions; 88 Markdown files; import-cycle checks; deterministic benchmark 10/10; Chromium browser E2E; dependency audit.
- Evidence: [tests #41212956247](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956247), [browser E2E #41212956268](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956268), [dependency audit #41212956295](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41212956295).
- This verifies merged PR #664/#667; external target-host, live-model, human, staging/rollback, and independent-security gates remain open.


### Post-merge and PR #669 checkpoint — 2026-10-31

- PR #668 is merged. No application code or user data changed in that PR.
- At this historical checkpoint PR #669 was open; it subsequently merged as `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` after all exact-head checks passed.


### Historical CI note clarification

The earlier sentence saying PR #664/#667 post-merge workflows were still running describes the initial checkpoint only. Those workflows later completed successfully on `6f601e8cc210419392bfbd1affb9590db978dd3a`, as recorded in the verified-main CI section.


### PR #669 completion — 2026-10-31

- Root cause: the offline evaluator had no expected-language check, so a generated answer could be lexically complete while responding in the wrong language.
- Added optional Persian/English expected-language diagnostics. Natural-language Arabic-script and Latin-script counts exclude fenced/inline code and URLs; insufficient evidence fails closed. The pass threshold is 65%, matching the existing dominant-script classification; 60% mixed-script examples fail symmetrically, while exactly 65% passes.
- Added positive and negative Persian/English benchmark cases, URL/code exclusion, insufficient-evidence and unsupported-language tests, and integration coverage. Existing evaluation cases without `expected_language` retain prior behavior.
- PR [#669](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/669) merged as `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`; exact head `bedf5f54bb55dd2cf64b267b9b5561436820ac61`. CI: **1,807 passed / 47 deselected** in 210.52s; Windows storage regressions, dashboard smoke, browser E2E, dependency audit, Markdown validation (90 files), import-cycle checks and deterministic benchmark 10/10 passed. [Tests #41215830531](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830531) · [Browser #41215830524](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830524) · [Audit #41215830502](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41215830502).
- Limitations: script-ratio diagnostics do not identify natural languages semantically and do not distinguish Persian from other Arabic-script languages or English from other Latin-script languages. Live-model evaluation and human adjudication remain open.
- Current `main` is `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6`.
- Current-main post-merge CI on `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` completed successfully: tests [#41216212310](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212310), browser E2E [#41216212276](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212276), and dependency audit [#41216212245](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41216212245).


### CI completion reconciliation — 2026-10-31

- The earlier pending/queued wording was accurate only at the time of its original snapshot. All three current-main workflows on `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` subsequently completed successfully (tests, browser E2E, dependency audit).
- PR #670 documentation synchronization exact head `1d00000055573acb1edc30e402b7a8692e16ce69` also passed tests, browser E2E and dependency audit. Its changes remain documentation-only; merge after review of the final diff.
- Next implementation investigation: source discovery/provenance and live-model provider error classification. Do not claim live-model quality until a pinned model run and human adjudication exist.


## 2026-11-01 — Cloud discovery diagnostic privacy (PR #671)

- Revalidated the live repository and the master engineering prompt before continuing. `main` baseline before this change was `759ff6d25528177f234d6fb6223e6362cb055a4d`; PR #671 targeted `main` from `47ddaa7973c59115e6e41aed7ebf70ebd3778bd6` and was one documentation-only commit behind; GitHub reported it mergeable.
- Root cause: `app/cloud_resources.py` persisted free-form exception messages and unfiltered provider diagnostics into discovery-run query results and error summaries. Those messages could contain request URLs, query parameters, proxy/network details, or other untrusted text.
- Change: persist only a bounded exception class name; allowlist provider names, endpoint/query variant labels, known failure codes, and nonnegative bounded counters on both failed and successful search paths; apply the same rule to official-reference fallback errors. Added regressions for secret-bearing URLs in search exceptions, fallback exceptions, and provider diagnostic fields.
- PR [#671](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/671) merged by squash as `2a5c83bf0ba924f4a2c8f206338a04872562d72d`. PR exact-head checks passed on `5f0df14ab092ed1f39fbcabd1e35ac46241973d6`: tests [#41221895391](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895391), browser E2E [#41221895422](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895422), dependency audit [#41221895550](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41221895550). The tests workflow included Windows storage regressions; both jobs completed successfully.
- Post-merge CI on exact `main` SHA `2a5c83bf0ba924f4a2c8f206338a04872562d72d` is in progress at this checkpoint: tests [#41239355370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355370), browser/dashboard smoke [#41239355374](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355374), and dependency audit [#41239355466](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355466). Dependency audit and Windows storage jobs have passed; the main test job and dashboard smoke remain in progress. Do not record post-merge CI as complete until those two jobs finish.
- Source-provenance follow-up: static inspection of `app/chat_research.py`, `app/web_sources.py`, and `app/chat_audit.py` confirms the research path caps payloads at three HTTPS sources and the audit layer separately allowlists provider/fetch diagnostics without persisting raw query, page text, or failed-page URLs. Existing tests cover no-source fallback and diagnostic privacy. Static inspection does not explain the previously reported live run with zero structured sources; a pinned live-provider run with redacted diagnostics is still required before changing source discovery behavior.
- Open acceptance issues remain [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) and [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52). Issue #52 still requires an independent reviewer. Target-host, staging/rollback, live-model, human adjudication, and manual accessibility gates remain open.
- At the initial post-merge inventory, no active pull requests were open. Documentation follow-up PR [#672](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/672) was subsequently opened to persist this checkpoint. Historical branches were inventoried and retained; no branch was deleted because unmerged work was not proven disposable.
- Weighted progress is unchanged: **60.47% engineering completion** and **57.45% overall acceptance progress**. PR #671 improves an already CI-verified security implementation gate but does not satisfy any external acceptance gate; no score increase is justified.


### Post-merge CI completion clarification — 2026-11-01

- The initial PR #671 checkpoint above accurately recorded the workflows as running at that time. They have since completed successfully on the exact `main` SHA `2a5c83bf0ba924f4a2c8f206338a04872562d72d`: tests [#41239355370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355370), dashboard/browser smoke [#41239355374](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355374), and dependency audit [#41239355466](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41239355466). The tests workflow's Windows storage regression job also passed.
- This closes the post-merge CI follow-up for PR #671 only; it does not close the live-source, target-host, staging/rollback, accessibility, human-adjudication, or independent-security gates. Progress remains unchanged at 60.47% engineering / 57.45% overall.


## 2026-11-01 — Engineering delivery baseline and schedule control

- PR #672 was merged by squash as `348be1d2bd9f69e91f9631911f889e8ab6f442d2`; the merged checkpoint records PR #671 and its exact post-merge CI evidence.
- Current baseline for this estimate: `348be1d2bd9f69e91f9631911f889e8ab6f442d2`.
- Repository tree inventory at baseline: 412 tracked files, 285 Python files, 157 Python test files, and 83 Markdown files under `docs/`. This is inventory evidence, not proof of a completed line-by-line audit.
- A dedicated estimate was added at [`docs/ENGINEERING_DELIVERY_ESTIMATE.md`](ENGINEERING_DELIVERY_ESTIMATE.md).
- **Baseline commitment: 22 working days / 176 engineering hours**, calculated as 144 task hours plus 32 contingency hours, at 8 engineering hours per working day. Baseline start 2026-11-02; target delivery 2026-12-01, excluding public-holiday adjustments.
- Work-package estimates: repository/architecture audit 20h; architecture/API/persistence contracts 18h; AI/research/learning engineering 22h; UI functional parity and automated accessibility coverage 22h; durable-task resilience/fault injection 18h; security implementation hardening 12h; performance/dependency/CI 8h; integration/final review/documentation 24h. Subtotal 144h. Contingency 32h (22.2% of task estimate). Total 176h = 22 days.
- Scope excludes owner-run local tests, manual acceptance, human adjudication, target-host operator rehearsals, and the independent security review itself. Automated engineering simulations/tests and any code remediation remain included.
- The previous 12-day estimate is withdrawn because it had no task-level effort calculation, contingency, or auditable schedule controls. It is retained only as an unsupported historical estimate.
- The 60.47% score in the previous scorecard is not converted into hours and is not used to calculate this schedule; it remains a historical evidence-stage score.
- Forecast-change rule: preserve this original baseline; for each discovered scope change or estimate overrun, record evidence, task ID, planned/actual/remaining hours, contingency consumption, schedule impact, and linked PR/issue. Remaining days are `ceil(remaining approved hours / 8)`.
- This is a defensible planning baseline, not a measured guarantee. The estimate is intentionally subject to reforecast if the full audit identifies work beyond the 32-hour reserve. Do not silently change the original date or claim completion solely because the date passes.

## 2026-10-31 — Engineering baseline reconciliation and DuckDuckGo redirect parsing (E-03)

- PR #674 merged to `main` as `d876b3f568ddb588f66a3b6718970d5b38c41ab0` (parent `348be1d2bd9f69e91f9631911f889e8ab6f442d2`). Its exact head `826a73accc91d515e53c77f7286c4fa8de185a97` passed tests, Windows storage regressions, dashboard smoke, and dependency audit (runs #41246237596, #41246237597, #41246237622). The Codex review attempt reported a usage-limit failure; GitHub formal reviews and review threads were empty, `main` was unprotected, and the repository rulesets endpoint returned no rulesets. No independent-review approval is claimed.
- PR #673 then merged to `main` as `bcb04de842faab596d31c3955fa5046a407c9fc7` (parent `d876b3f568ddb588f66a3b6718970d5b38c41ab0`), adding the estimate referenced by PR #674. Exact-head checks passed (tests/Windows storage #41246032321, dashboard smoke #41246032340, dependency audit #41246032319). All four post-merge checks on current `main` `bcb04de842faab596d31c3955fa5046a407c9fc7` passed (tests/Windows storage #41246877787, dashboard smoke #41246877793, dependency audit #41246877791).
- E-03 static review found a reproducible URL-integrity defect in `app/web_sources.py`: `urllib.parse.parse_qs` already decodes DuckDuckGo's outer `uddg` parameter, but the parser decoded the target URL a second time. A target query such as `q=alpha%2Bbeta%26mode%3Dstrict` was changed into separate query parameters during normalization. The Google parser already documents why a second decode must not occur.
- PR #676 (draft): [preserve encoded DuckDuckGo redirect targets](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/676). Implementation commit: `f0ff075e9474817cd6fdf643f30087c98b93761f`; regression-test commit: `1b1f0229cd62b3109928da3455a445992d209d7f`. The test exercises redirect parsing through the URL normalizer and verifies encoded reserved characters remain one query value. At this checkpoint, exact-head `pip-audit`, `dashboard-smoke`, and Windows storage checks passed; the main test workflow was still running. The branch remains draft until final-head CI and review gates are revalidated.
- The old roadmap HTTPS-policy row was corrected in the same PR: PR #622 merged as `c46e136bb00e4dd56627e98990b80d27f73b93e9`; its implementation is not still in review.
- E-03 baseline allocation remains 22 h. The planned start is 2026-11-02; this pre-start automation run does not book baseline hours. Runtime engineering time is not metered here, so no actual-hour figure is invented; no contingency consumption or schedule reforecast is recorded.
- External acceptance remains open: the pinned-model live Persian/English evaluation and human adjudication, target-host operations/recovery, staging restore/rollback, and independent security review in Issue #52. The parser regression does not establish live provider availability or resolve the historical zero-source evaluation by itself.

## 2026-11-01 — Local Ollama autonomous engineering console (PR #675)

- Replaced the paid OpenAI API workflow design with a Windows self-hosted runner using Codex CLI `--oss` and local Ollama; no `OPENAI_API_KEY` is required.
- Added a dedicated `/autonomous-engineering` operations page, local read-only diagnostics, explicit GitHub workflow dispatch/cancel actions, and a PowerShell readiness check.
- Added the agent destination to the main dashboard navigation and shared primary navigation to the standalone AI-learning and autonomous-engineering pages.
- The workflow runs local Codex only on the labeled trusted-main self-hosted runner; candidate validation and draft-PR publication remain separate GitHub-hosted jobs.
- Implementation and CI are in progress on `automation/codex-engineering-agent`. No test pass, runner installation, or target-host operation is claimed yet. The local runner must be registered and kept online by the repository owner.


### Follow-up — live progress telemetry and scorecard history

- Added a dedicated progress API and compact dashboard panel. The current cycle reports the active Codex plan item, completed/total plan steps, workflow phase, and progress percentage; later GitHub-hosted validation/publication stages are reconciled from the run's actual job and step states.
- Codex JSONL events are reduced to bounded activity breadcrumbs. Raw command output, credentials, and model reasoning are not persisted or shown. The temporary `.agent-progress.json` plan is excluded from the candidate patch.
- Added daily, weekly, and custom date-range SVG charts for the weighted engineering-completion and overall-acceptance scorecard metrics. The existing 2026-11-01 scorecard is the only historical baseline; new snapshots are recorded on worker-run dates, with no fabricated backfill.
- Activity events and project score snapshots use separate bounded local files under `%ProgramData%\\PersonalAIAssistant\\autonomous-engineering`. A one-time ACL script grants access only to the dedicated Runner account, local application account, SYSTEM, and local administrators. The UI polls the small progress endpoint every five seconds; logs remain collapsed by default and no charting dependency is added.
- Added API, scorecard parsing, plan-progress, GitHub step reconciliation, and compact UI regression tests. Exact-head CI and Windows ACL/runner verification remain pending; no operational telemetry is claimed until the shared directory is configured and a real workflow run reports events.


### Branch-continuity correction — 2026-11-01

- Two progress helper files were inadvertently committed directly to `main` while a branch argument was omitted from two GitHub Contents API updates: `f7d38e99ec717c35404c95eea535171e4c6e3280` added `app/autonomous_engineering_progress.py`, and `60597e13e70a3014f6a1871290cf843d188ca45e` added `scripts/autonomous_engineering_progress.py`. These commits changed only those two new helper files; they did not alter existing application routes or activate the feature.
- The mistake was not hidden or force-rewritten. The replacement PR #680 is based on the resulting current-main SHA and updates both helpers together with the full UI, API, workflow, tests, and documentation integration. The superseded PR #675 was closed after #680 was opened.
- All subsequent writes explicitly target `automation/codex-engineering-agent-rebased`. No direct-main write, force-push, or history rewrite is planned.


## 2026-11-01 — Local Ollama autonomous engineering console: exact-head verification (PR #680)

- Revalidated live repository state: `main` is `60597e13e70a3014f6a1871290cf843d188ca45e`; PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) targets that exact base from `automation/codex-engineering-agent-rebased` at head `e3c8702db7eb21689f15f01232dca7c76ea137c7`. The PR is mergeable and remains unmerged.
- Reviewed the complete feature implementation surfaces: FastAPI status/settings/dispatch/cancel/progress routes, loopback dependency, Ollama diagnostics, bounded progress reader/writer, Windows Runner preflight and ACL scripts, RTL dashboard JavaScript/HTML, workflow isolation, regression tests, and setup documentation.
- Exact-head automated verification passed on `e3c8702db7eb21689f15f01232dca7c76ea137c7`: tests workflow [#41269501876](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501876) including `windows-storage-regressions` and the main test job; real Chromium dashboard smoke [#41269501826](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501826); dependency audit [#41269501856](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41269501856). Every job completed with `success`.
- No local target-machine test, human acceptance test, human model adjudication, or independent security review was performed. These are intentionally deferred to the owner/reviewer after engineering handoff; Issue [#52](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/52) remains open until independent review evidence is recorded.
- Operational prerequisites remain external: register the Windows self-hosted Runner under a dedicated non-administrator account; configure the shared ProgramData ACL for the exact Runner and app identities; ensure Ollama and the configured model are available to the Runner account; execute the target-host soak/recovery and rollback rehearsal. CI smoke tests do not prove these host-specific prerequisites.
- No acceptance-score increase is recorded: the PR adds a new operations path, but it does not close project-wide UI parity, operational, human, or independent-review gates. The historical scorecard values are not inflated.
- The two accidental helper commits on `main` remain documented in the prior branch-continuity entry; no history rewrite or force-push was performed.

## 2026-11-01 — Autonomous engineering console hardening and direct task submission (PR #680)

- Added the missing direct-task form to /autonomous-engineering. A bounded request (maximum 2,000 characters) is sent through the local app's authenticated GitHub CLI as a workflow_dispatch input; the workflow validates it again and places it in the ephemeral untracked request file. Codex is explicitly instructed to treat the task as untrusted data, and the existing allowlisted patch/independent-validation boundaries remain unchanged.
- The page warns that task text is part of GitHub workflow event metadata; users must not submit passwords, tokens, API keys, private user data, or secrets. The periodic worker continues selecting work from the project ledger when no direct task is supplied.
- Security review found the one-time progress ACL script only applied inheritance removal to the root directory, not existing descendants. Updated it to apply the restricted ACL recursively (/T /C) and added a regression assertion. Existing descendants are now included when the script is rerun; new files inherit the configured directory ACL.
- Final exact-head verification on 016f0004afa7443660868d0ba93eca9fdad7f649: tests [#41312855384](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855384) passed **1,842 tests / 49 deselected** in 199.52 seconds; Windows storage regressions passed; browser E2E [#41312855370](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855370) passed, including the real-browser manual-task submission regression; dependency audit [#41312855311](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41312855311) passed. Generated learning artifacts, Markdown links (92 files), import-cycle scan, lexical retrieval benchmark, and claim-to-test benchmark (10/10) also passed.
- The exact-head tests workflow had one intermediate failure on the preceding SHA caused by misplaced test assertions (NameError in a test); the assertions were moved to the test that defines the workflow fixture, and the final exact SHA above is green. No production-code failure remained from that intermediate run.
- No local target-machine test, human acceptance test, human model adjudication, or independent security review was performed. Owner-side Windows Runner registration, dedicated non-admin identity, Ollama/model readiness, target-host soak/recovery/rollback, and independent Issue #52 review remain external acceptance gates.
- No scorecard increase is claimed: this console and its automated regressions do not close the project-wide UI parity, target-host, human-quality, staging/rollback, or independent-review gates. The project remains below 100% overall acceptance.

### Exact-head verification update — implementation SHA `91542f14ad51b2662528b45b602d43ac40d03e35`

- The exact implementation head passed all four GitHub checks: tests [run 41319480167](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480167), browser E2E [run 41319480147](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480147), dependency audit [run 41319480179](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319480179), and Windows storage regressions in run `41319480167`.
- Test suite: **1,860 passed, 49 deselected** in 142.52 seconds. The Windows storage regression job passed. Browser dashboard smoke passed. Dependency audit passed. Learning artifact validation, Markdown links (92 files), import-cycle check, lexical retrieval evaluation, and claim-to-test acceptance benchmark (10/10) passed.
- The retry regression test verifies that a failed full test suite causes a fresh Codex session to repair the same task before publication. Token-isolation and protected-path tests also passed.
- These results verify the implementation SHA above. Documentation-only checkpoint updates are being added separately and must receive their own exact-head CI before pull readiness is declared. PR #680 remains open and unmerged.

### Final exact-head verification — `9018fefb128738a0c22a92a25482ec6393b4c29e`

- Latest PR head `9018fefb128738a0c22a92a25482ec6393b4c29e` passed all four checks: tests + Windows storage [run 41319954134](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954134), browser E2E [run 41319954115](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954115), and dependency audit [run 41319954116](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/41319954116).
- Full suite: **1,860 passed, 49 deselected** in 202.78 seconds. Windows storage regression job passed. Browser dashboard smoke and dependency audit passed. Generated learning artifacts passed; Markdown links passed for 92 files; AST import-cycle checker found no cycles; lexical retrieval and claim-to-test benchmark (10/10) passed.
- The test suite includes both local full-suite failure retry and GitHub-hosted CI failure retry coverage. No task advances until the same task passes again and its PR merges.
- PR [#680](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/680) remains open, unmerged, and ready for the owner's pull/local acceptance test. No merge or direct-main write was performed by this session.
## 2026-11-05 — ریشه‌یابی و اصلاح Checkpoint Watcher (PR #689)

- اجرای واقعی Windows workflow run 42020328969 روی main در SHA c31dd8cd0dbac4f85672e07ef82f41a9cb4d3329 فایل Metadata دارای run_id، task و watcher_pid را ثبت کرده بود، اما controller به‌دلیل الزام هم‌زمان فایل جداگانهٔ .ready پس از ۳۰ ثانیه شکست خورد. علت دقیق OS-level برای منتشرنشدن Marker از آن لاگ اثبات نشد؛ اصلاح بر حذف وابستگی معماری به آن عملیات دوم متمرکز شد.
- قرارداد Metadata به ماژول مستقل scripts/autonomous_engineering_checkpoint_contract.py منتقل و schema به نسخهٔ ۳ ارتقا یافت. آمادگی تنها با یک atomic replace ثبت می‌شود و controller همان run/task/base SHA/PID را اعتبارسنجی می‌کند. نوشتن .ready از مسیر watcher حذف شد؛ markerهای قدیمی همچنان در شروع/پاک‌سازی حذف می‌شوند. Metadataهای نسخهٔ ۲ برای بازیابی قبلی همچنان خوانده می‌شوند.
- یک race مستقل و مرتبط نیز رفع شد: snapshot قبلاً برای شناسایی فایل‌های جدید git add -N را روی index مشترک اجرا می‌کرد، درحالی‌که Codex هم‌زمان روی همان worktree کار می‌کند. اکنون هر snapshot یک Git index موقت و مستقل از base SHA می‌سازد و پس از diff حذف می‌کند؛ .git/index مشترک دست‌نخورده می‌ماند.
- قفل بین‌فرایندی repository_execution_lock در controller حفظ شد؛ watcher عمداً آن قفل را نمی‌گیرد، چون باید هنگام تغییر worktree توسط Codex snapshot بگیرد. مالکیت watcher از Metadata run/task/PID و بازیابی از controller تحت قفل، base SHA ثابت، بررسی process command line و git apply --check پیروی می‌کند. این قرارداد در ADR-014 ثبت شده است.
- Regressionها شامل readiness بدون marker، تطبیق run/task/base/PID، عدم تغییر shared Git index، process integration، جداسازی checkpointها، قفل بین‌فرایندی و restore هستند.
- PR #689 باز و به main هدف‌گذاری شده است. اجرای focused regressions روی head میانی 1a979cbf04855ec3264a2559970b9cb193a2ea8a موفق شد؛ اجرای full suite، Windows storage، browser E2E و dependency audit برای head نهایی هنوز باید تأیید شوند. هیچ ادغام یا موفقیت روی میزبان واقعی ادعا نمی‌شود.
- این کار بخشی از E-05 است؛ baseline 176 ساعت و forecast تغییر نکرده‌اند. ساعت واقعی مهندسی در این checkpoint ثبت نشده و از مدت مکالمه به‌عنوان actual استفاده نشده است.


## 2026-11-06 — Autonomous engineering queue durability and dispatch-state hardening (PR #701)

- Root-caused a manual-task loss path: the workflow previously persisted a submitted task only after Python/Ollama/Codex/sandbox preflight. A failure before capture meant the recovery workflow dispatched an empty input with no durable copy of the task. Added a dedicated PowerShell persistence step before every runner prerequisite check; the later Python capture remains a second validation boundary.
- Prevented task replacement and cross-task cleanup: a different pending manual task is rejected; a new manual task is rejected while a controller-authored autonomous PR remains open. Empty recovery dispatches continue loading the durable pending task. The persistence helper is protected from Codex edits.
- Removed the obsolete `AUTONOMOUS_ENGINEERING_FAILURE_STREAK` write from the resume route. Recovery now derives the streak from workflow history, so resume no longer depends on a variable that no consumer reads.
- Aligned the dashboard and cancellation run windows with the schedule gate's 30-run window. The UI displays the five newest runs plus any older active runs, avoiding a stale queued run disappearing behind newer completed runs.
- Exact-head verification for implementation SHA `c8379f694c503a32ecabab0f53ff306fc26f840c`: tests [run 42248513636](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248513636) passed **1,899 tests / 50 deselected**; Windows storage regressions passed; browser smoke [run 42248513521](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248513521) passed; dependency audit [run 42248515763](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42248515763) passed. Learning artifacts were current, Markdown links passed for 93 files, no import cycles were detected, and the deterministic acceptance benchmark passed 10/10.
- The exact-head CI above predates a final test-only assertion correction. The subsequent current branch head must receive its own exact-SHA CI before this PR is considered ready.
- PR [#701](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/701) remains open and unmerged. No merge or direct-main write was performed.
- The independent Windows service-account Codex sandbox smoke remains pending under PR [#699](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/699). GitHub-hosted CI does not prove the real self-hosted Runner can execute the Codex workspace tool. No target-host success is claimed.
- Actual engineering hours for this checkpoint were not measured; no time-based actual is inferred from conversation duration. No acceptance-score increase is recorded.

## 2026-11-07 — Fix manual-task persistence on clean Windows Runner workspaces

- Root cause: the workflow invoked `scripts/persist_autonomous_manual_task.ps1` from `GITHUB_WORKSPACE` before running `actions/checkout`. A newly provisioned or cleaned self-hosted Runner could therefore lack the script at the point of invocation, preventing the durable task from being saved.
- Correction: move the pinned, trusted-`main` checkout ahead of the persistence step while keeping persistence ahead of system-Python, Ollama, and Codex preflight. Checkout uses `persist-credentials: false`; the workflow token is not persisted in Git configuration.
- Regression: extend `test_manual_task_persistence_precedes_every_runner_prerequisite_check` to require the order checkout < persistence < Python preflight < live-state capture, and assert checkout credential persistence remains disabled.
- Implementation commit: `e1d47d05bc30cf536e1f8a98bd8e272d4590b53a`; regression commit: `0745b50e30a38a08421d6083af8b16eaa750e0c0`.
- Static source/order validation passed. Full pytest, Windows storage regressions, browser E2E, dependency audit, and exact-head CI for the updated branch are pending; no test or target-host success is claimed for these follow-up commits.

## 2026-11-07 — Persist manual tasks before schedule gating and serialize only Codex execution (PR #701)

- Additional root cause: manual-task persistence was inside the Codex job, which depended on `schedule-gate`. A paused schedule or active-run suppression could skip that job entirely, losing the submitted task before any durable copy existed.
- Correction: move persistence into a dedicated Windows job that checks out pinned trusted `main` with `persist-credentials: false` and writes the task to the ProgramData pending-task file before `schedule-gate`. The gate proceeds only when persistence succeeded or was intentionally skipped for a non-manual event; the Codex job requires both persistence and gate completion. Manual persistence is restricted to non-empty `workflow_dispatch` events targeting `main`.
- Additional queue-loss prevention: remove workflow-level concurrency, which permits a newer pending workflow dispatch to replace an earlier dispatch before its persistence job runs. Keep serialization at the Codex job, and retain the active-run gate plus `repository_execution_lock` to prevent overlapping engineering work.
- Regression coverage asserts persistence-job ordering before the schedule gate, trusted-main checkout, disabled credential persistence, exact Windows Runner labels, Codex job dependencies, main-only dispatch, and the absence of workflow-level concurrency.
- Integrated the verified JSONL Codex command-execution evidence parser, regression tests, and service-account sandbox diagnostic from PR #699. The diagnostic uses the same `self-hosted, Windows, X64, ollama` labels as the autonomous Codex job and checks the non-admin service identity, MXC compatibility, explicit `cmd.exe` execution, workspace create/read/delete, final agent response, and cleanup.
- Exact-head verification for implementation SHA `71d5fcb5e5be9c451c9c5da5273b0bbd058d2b11`: tests [run 42339427554](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427554) passed **1,911 tests / 50 deselected**; Windows storage regressions passed; browser E2E [run 42339427715](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427715) passed; dependency audit [run 42339427722](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339427722) passed. Learning artifacts, 93 Markdown files, import-cycle checks, lexical retrieval benchmark, and claim-to-test benchmark 10/10 with zero false accepts passed.
- A subsequent main-ref guard and documentation reconciliation are being committed after that verified code SHA; they require their own exact-head CI before merge readiness is declared.
- The real Windows service-account Codex smoke has not yet passed. Preliminary run [42338759730](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338759730) remains in progress; strict-label run [42339406012](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339406012) is queued. No target-host success is claimed.
- Owner-side local Windows validation, soak/recovery/rollback, human acceptance, and independent security review remain open. PR #701 remains unmerged; no acceptance-score increase is recorded.

## 2026-11-07 — Codex context allocation root cause and enforced preflight

- The real Windows Runner diagnostic [run 42346702200](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42346702200) established the exact mismatch: model metadata advertised 131,072 tokens, but Ollama's active `/api/ps` allocation was only **8,192 tokens**. The strict diagnostic correctly failed before starting Codex; its follow-up independently reported the same 8,192-token runtime allocation.
- Root cause was the warm-up/preflight not requesting a larger runtime context. Ollama's API supports the `options.num_ctx` generation parameter and exposes the actual loaded allocation as `/api/ps.models[].context_length`; see [API request options](https://github.com/ollama/ollama/blob/main/docs/api.md) and [API schema](https://github.com/ollama/ollama/blob/main/docs/openapi.yaml).
- Updated `scripts/verify_ollama_context.ps1` to explicitly request `options.num_ctx=64000`, keep the model resident, and fail closed unless the loaded runtime actually reports at least 64,000 tokens. Both production and diagnostic workflows run this gate before any Codex task. The regression test asserts the explicit request and gate ordering.
- The Windows diagnostic has not yet been rerun against this updated preflight; it must prove that the target host can allocate 64k and then pass the real Codex JSONL tool-execution smoke. If the host cannot allocate the requested context, no task is dispatched to Codex.
- No PR has been merged. The current PR head must pass its complete exact-head CI and a new real Windows Runner diagnostic before acceptance.

## 2026-11-07 — Real Windows Runner result and Codex provider diagnosis

- Preliminary service-account diagnostic [run 42338759730](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338759730) failed closed. It confirmed the Runner is non-admin (`runner-svc`), Codex CLI `0.167.0`, Ollama `0.40.13`, and direct MXC plus `cmd.exe`/Python execution succeed. The actual Codex turn completed without a final agent message or a command-execution event; this is not a successful sandbox result.
- The diagnostic now records safe JSONL event/item types, command/agent counts, and token usage. An `if: always()` post-step reads Ollama `/api/ps` and `/api/show` metadata to inspect the active context and model `num_ctx` after the Codex attempt. The Ollama integration documentation requires at least a 64k-token context window; the target Runner's actual context has not yet been verified.
- Strict-label service-account run [42338994817](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42338994817) is in progress; context/evidence follow-up [42339968999](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42339968999) is queued. No Codex tool-execution success is claimed.
- Exact-head CI for code checkpoint `81464adea1ae37ed745b37ecb4c2010a87d9c273` passed: **1,911 passed, 50 deselected**; Windows storage regressions, browser/dashboard E2E, dependency audit, generated artifacts, 93 Markdown files, import-cycle scan, lexical benchmark, and claim-to-test benchmark 10/10 with zero false accepts passed. Subsequent documentation-only updates require fresh CI on the resulting head.
- PR #701 remains unmerged. Owner-side Windows acceptance, soak/recovery/rollback, and independent security review remain open; no acceptance-score increase is recorded.


## 2026-11-07 — Runtime context gate and owner-reviewed PR lifecycle

- Real Windows diagnostic [run 42340997965](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42340997965) established the Codex failure's root cause: Ollama `/api/ps` allocated only 8,192 tokens to `gpt-oss:20b`, although `/api/show` metadata advertised a 131,072-token maximum. The Codex turn emitted no final agent message and four command-execution items. Direct non-admin MXC and `cmd.exe`/Python probes passed; strict sandbox acceptance did not.
- Added `scripts/verify_ollama_context.ps1`. It warms the selected model on `127.0.0.1:11434`, reads `context_length` from `/api/ps`, and fails closed below 64,000 tokens. The production automation workflow and Windows diagnostic run this before any Codex session. The target host must set Ollama Context Length to at least 64k and restart/reload the server/model; the non-admin Runner cannot safely change the service configuration.
- Production and diagnostic probe paths are unique per workflow run and attempt; regression tests assert exact JSONL command evidence and no stale static probe path.
- Repository policy issue #290 explicitly prohibits automatic PR merges. Removed controller calls to the GitHub PR merge endpoint. Exact-head CI now results in an open PR for owner review. Added atomic durable `pending-autonomous-pr.json` state; task/checkpoint are retained until the owner manually merges. The next controller run verifies the exact merge SHA, runs tests/browser E2E/dependency audit against that exact post-merge SHA, then clears pending task/checkpoint and advances continuous mode. Closed-unmerged or changed PRs fail closed.
- Updated the early manual-task persistence script to reject new task replacement while pending PR/post-merge state exists. Updated workflow prompt and operations guide to reflect owner review and post-merge validation.
- Exact-head CI for the current PR head is recorded in the PR body. Strict real-runner Codex execution and owner-side Windows acceptance remain blocked until the 64k runtime context is configured. PR #701 remains open; no merge or acceptance-score increase is claimed.

## 2026-11-10 — Research-first local learning curriculum (feature branch)

- **Root cause:** the primary `learning-form` submitted a single lesson job. It could discover web sources for lesson generation, but it had no durable outline-first curriculum stage. Preset topics were exposed separately through the built-in curriculum selector. The Chrome/ChatGPT browser-learning implementation was a separate subsystem and was not the correct target.
- **Decision:** keep the browser-learning subsystem unchanged; make the primary local learning form research the requested topic, derive and validate a comprehensive ordered outline, persist source provenance, and generate lessons sequentially.
- **Implementation:** added durable task type `learning.plan_curriculum`, multi-query web research with a minimum of three usable pages across two domains, strict 8–40 topic validation, schema migration 42 for the outline/model/source provenance, and a per-course queue that advances only after the previous lesson succeeds. Failed/rejected/cancelled lessons block automatic advancement; explicit resume retries without deleting old lesson records.
- **Model policy:** default the dedicated learning model to `gpt-oss:20b`, install and verify it during bootstrap, and prevent cost-profile selection from silently switching to another model. Chat and programming model settings remain separate.
- **Data safety:** preset enrollment controls are removed from the primary UI, while legacy curriculum APIs, existing paths, lesson records, assessments, and history remain intact.
- **Validation status:** implementation and regression tests are being prepared on `feature/researched-learning-curriculum-gpt-oss-20b-20261110`. GitHub Actions and target-host validation have not yet completed. Do not merge until exact-head CI and the required host gate pass.


## 2026-11-11 — Unlimited, version-aware learning curricula (PR #710)

- Root cause: the previous curriculum workflow treated a single model response as the complete course and imposed a total 8–40 topic limit. This confused a safe per-request batch size with a syllabus-wide ceiling.
- Replaced the total ceiling with resumable, checkpointed batches. The course continues until the model explicitly reports comprehensive coverage; duplicate-only/no-progress batches fail closed instead of falsely completing. Batch size remains bounded per model request for predictable memory and output use, not as a limit on course size.
- Added structured per-topic applicability and provenance: product/version/build, edition, compatibility level, platform, execution mode, prerequisites, permissions, limitations, hierarchy, exact source URLs, retrieval timestamp, and publication/update dates when actually known. Unsupported source references downgrade applicability to unverified. Migration 43 adds backward-compatible fields and preserves existing learning data.
- Set the default learning model to `gpt-oss:20b`, while preserving explicit user model choices and environment overrides; model selection is pinned so the learning lane cannot silently substitute a different installed model.
- Lesson generation receives the course's exact source/version scope and is instructed to distinguish engine release from compatibility level, cite only supplied URLs, and mark unsupported conditions unverified. The prompt fingerprint and model/usage provenance remain recorded.
- Exact-head SHA `d18fceea301c51ef56e3731b03055af446c2be04` passed all required GitHub workflows: tests + Windows storage [#42992647418](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992647418), browser E2E [#42992648348](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992648348), and dependency audit [#42992647476](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/42992647476). The test workflow also completed generated-learning-artifact, Markdown-link, import-cycle, retrieval benchmark, and fail-closed claim-to-test coverage steps successfully.
- PR #710 remains open and unmerged. Per the repository's engineering contract, this CI evidence does not substitute for target-host validation. As requested, no local/human test was awaited or claimed; actual `gpt-oss:20b` loading, resource use, restart recovery, and live lesson quality remain explicitly unverified. Project-wide acceptance remains tracked by Issue #290; independent security review remains open under Issue #52.


## 2026-11-11 — Consolidation of learning implementation branches

- Consolidation target: `feature/unbounded-version-aware-learning-curricula` / PR #710.
- PR #710's branch is a direct descendant of the PR #709 branch: the merge-base equals PR #709 head `e7e2232a7c4e72de7706fc464129e7971793bc6d`; PR #710 contains the full #709 history plus 59 subsequent commits. Thus the research-first curriculum implementation from #709 is included rather than independently reimplemented.
- Audited `feature/learning-gpt-oss-20b-20261110` against the consolidated branch. The consolidated branch already contains the later/evolved model configuration, DB/bootstrap implementation, installer behavior, documentation, and download-resume regression changes. The one missing independent regression artifact, `tests/test_learning_model_pin.py`, was copied into the consolidated branch and is now included in CI.
- Kept the more complete consolidated implementations where both branches changed the same files; did not overwrite later implementations with earlier snapshots. No user learning records or existing schema data were deleted or rewritten.
- A CI failure on the prior head exposed a stale exact-source-URL prompt contract assertion (2 failures; 1,972 passed). The prompt's provenance policy was made explicit about a Sources section and exact source URLs; the next CI run is required to confirm the fix.
- PR #710 remains the single consolidation PR. PR #709 is superseded by #710 and must not be merged independently.


## 2026-11-11 — Exact-head validation completed after model-pin regression fixes (PR #710)

- Updated `tests/test_learning_model_pin.py` to assert the actual fail-closed error contract and to model Ollama's post-pull model list accurately. The test now verifies successful installation/verification of `gpt-oss:20b`, explicit custom-model override, and pull-failure handling without weakening runtime checks.
- Exact tested commit: `5e58301417767124ee01b9f4e331a6fd74354525`.
- GitHub Actions all passed on that exact commit: tests [#43001048500](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048500) — **1,980 passed, 50 deselected**; Windows storage regression job passed; generated learning artifacts, 94 Markdown links, import-cycle checks, deterministic retrieval benchmark, and claim-to-test coverage benchmark (**10/10**) passed. Browser E2E [#43001048937](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048937) passed. Dependency audit [#43001048856](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43001048856) passed.
- The consolidated PR branch has not been merged. PR #709 is superseded; PR #710 is the single consolidation target. No local target-host or human test was run or represented as passed. Continue other repository engineering work while the mandatory target-host gate remains open; do not merge to `main` until that gate is satisfied.


## 2026-11-11 — Remove arbitrary lesson-length constraints (PR #710)

### Root-cause analysis

- The curriculum had no total topic/lesson/batch ceiling, but the lesson-generation prompt still required 200–260 Persian words and 5–7 paragraphs. Its repair prompt repeated the same cap.
- app/learning_quality.py enforced a 180-word minimum, a 200-word target, and a 260-word maximum. It could reject a detailed lesson for being too long, independent of instructional quality.
- The model was allocated only 1,200 output tokens for initial generation and 1,400 for repair, with a 2,600-token in-memory pipeline ceiling. This was too restrictive for complex but coherent technical lessons.

### Corrective changes

- Prompt versions are now learning-lesson-v3 and learning-lesson-repair-v3; both require topic-appropriate depth, no arbitrary word/paragraph cap, no padding, and explicit decomposition when a topic is too broad for one coherent lesson.
- Removed all word-count minimum/maximum gates from the deterministic quality filter. It continues to evaluate repetition, technical specificity, examples, causal explanation, questions, answers, outcomes, and malformed language.
- Increased each generation/repair output allowance to 3,900 tokens and the two-call in-memory budget to 7,800. The existing durable 9,000-token per-job ceiling remains compatible and leaves 1,000 tokens for optional claim review. Hardware/context limits and fail-closed resource checks are preserved; this does not create an unbounded single inference.
- Added regression coverage for lessons longer than 260 words, length-independent quality decisions, prompt version changes, and the expanded generation/repair token allowances.

### Validation boundary

- Automated CI for the new code and documentation is pending. No live gpt-oss:20b inference, target-host resource measurement, or human quality adjudication is claimed.
- The total course remains unlimited through checkpointed batches; per-call token limits are resource-safety controls, not curriculum-size limits.


## 2026-11-11 — Chronological version learning and automatic release watch

- Extended curriculum and lesson prompts to require independent syllabus decomposition for any requested subject, release-history discovery from the earliest documented release through the latest, and oldest-to-newest teaching order. Version groups include year/date, exact version, and applicable build/edition/compatibility context.
- Added parser validation for ascending release-year/date arrays, real calendar dates, numeric version order, and chronological ordering across version-scoped topics. Prompt registry is now `learning-lesson-v5` / `learning-lesson-repair-v5`.
- Added migration 44 for durable `learning_release_watch` state. Existing researched curricula are seeded for monitoring without rewriting their saved lessons or provenance.
- The learning worker's existing 30-second maintenance cycle processes up to three due watches, queries release notes/history/patch/security/changelog sources, establishes a recurring-query baseline, and checks every six hours. Changed URL/content fingerprints enqueue a deduplicated refresh job; old course paths remain intact and their watches are superseded only after a replacement path is persisted.
- Added regression coverage for release metadata validation, chronology ordering, source-change detection, baseline behavior, migration seeding, and historical path preservation.
- Latest exact-head CI is running on the branch head recorded by PR #710; earlier successful CI does not validate these new changes. No local target-host test is claimed. PR #710 remains unmerged pending the requested local test.


## 2026-11-11 — Configurable LLM providers, temporary switching, and lesson retention

- Added independent provider profiles for chat, research planning, learning, programming, factual review, and embeddings. Supported inference providers are Ollama and OpenAI-compatible Chat Completions; embeddings use the matching OpenAI-compatible `/embeddings` endpoint. This covers local compatible servers (LM Studio, vLLM, llama.cpp server, LocalAI) and hosted endpoints/gateways without hard-coding a vendor SDK.
- Added endpoint validation: HTTPS is required for non-loopback hosts; HTTP is restricted to loopback; URL credentials/query/fragment and redirects are rejected; `localhost` is pinned to `127.0.0.1`. API-key values are never stored in settings; only an environment-variable name is stored, and key header control characters are rejected.
- The dashboard can switch provider, endpoint, model, and key-env name per lane; non-local endpoint selection explicitly discloses that prompt/history/context are sent to that service. Settings can be persisted or applied in-memory until process restart. Existing per-lane model fields remain the storage-compatible model identifiers.
- Routed `ollama.chat`, curriculum generation, lesson generation and repair, claim review, programming, chat/research planning, and semantic embeddings through the selected provider. Remote-provider lesson generation does not fail because the host cannot reserve local RAM for remote model weights. Ollama startup/model pulls are skipped when all active LLM and embedding lanes have migrated away from Ollama.
- Saved settings now remain authoritative over environment defaults after first initialization; environment model values seed a new profile but no longer overwrite an operator's saved UI selection on every restart.
- Non-JSON/free-form model answers are retained as unverified lesson content even if the model also fails the structured assessment schema and the repair attempt is malformed. Quality scores trigger diagnosis/repair and remain attached to the candidate; they do not delete the lesson or source evidence. Low-quality lessons remain `unverified` and staged as `awaiting_test`, not promoted as trusted factual knowledge.
- Added regression tests for compatible-provider routing, local endpoints, API-key environment lookup, embedding order, provider switching, temporary non-persistent settings, optional Ollama startup, and free-form lesson retention.
- Versioned curriculum generation remains independent of learner examples: the prompt requires complete subject taxonomy, release history from earliest documented release to latest, and chronological teaching order; parser validation enforces the order and actual calendar dates.


## 2026-11-11 — PR #710: remove source-count admission gate

- Root cause: _collect_sources required at least three usable pages across two domains and retried indefinitely otherwise. This made source availability a prerequisite for learning, contrary to the requested policy to retain incomplete/unofficial evidence and continue with model knowledge when necessary.
- Change: source count and publisher authority are now provenance/quality signals, not curriculum admission gates. All usable results are retained; zero-source and sparse-source research can proceed. Lesson provenance remains unverified when it is model-only or lacks adequate evidence.
- Prompt: curriculum research now explicitly collects relevant official, unofficial, community, archived, partial, and conflicting material without authority-based exclusion; source type, freshness, corroboration, and uncertainty are classified separately.
- Regression: replaced the old retry-on-one-source test with parameterized zero-source/one-source continuation coverage and added assertions for the prompt's non-exclusion policy.
- Documentation: updated docs/LEARNING.md and docs/PROJECT_STATUS.md to describe the new contract.
- Commits: 1dcdae6ffdab24d1bce47c413f282506b8f0fb94, 3c6eb85c29f84afcb319457ab98164cde162a924, b9b159a53893f0b7a0e0fd7a1f6210f231e6f258, e1d17548514d1d655c8ca5720c1e8c2d432bd2a9, 38fbbbf564be6948f8aa70b25710a696a9486d8e.
- Validation: no exact-head CI result is available yet for the latest commit. Do not infer success from earlier PR runs. Local target-host validation remains a separate pre-merge gate.

- Follow-up: removed the 40-document aggregate cap and three-documents-per-domain cap as well. Every usable result returned by each research query is now retained with provenance; the prompt still selects a bounded representative excerpt set per model call to respect context limits, without deleting the persisted source inventory. Added a regression with four sources from one domain per query.

- Regression found during follow-up call-site audit: the release-watch collector still referenced the removed aggregate source-cap constant. Removed those stale cap checks too; otherwise the first valid release-watch result would raise NameError. Existing release-watch baseline/change/deduplication tests exercise this path. Exact-head CI is the next verification step.

- Second checkpoint audit found another stale source-cap reference in `_valid_checkpoint`, which would have failed when resuming any checkpoint containing source records. Removed the slice and added a regression that recovers 45 source records with query provenance intact. This preserves the entire accumulated source inventory across restart/resume.

- Prompt audit also removed an authoritative-only condition from version-change coverage. Relevant unofficial reports are now collected and attributed alongside official material; unsupported or conflicting claims stay unverified rather than being omitted or promoted. Added a regression preventing the authoritative-only wording from returning.


## 2026-11-11 — Universal learning contract and cross-batch chronology

- Added the universal subject-agnostic learning contract to the linked master engineering prompt branch and copied it into this PR branch. It covers complete subject taxonomy, earliest-to-latest version/year sequencing, evidence provenance/retention, non-blocking assessment, additive automatic correction, release monitoring, and provider/model migration.
- Code audit found a chronology gap: `_parse_outline` validated version order inside each model batch, but `handle_curriculum_task` appended batches without validating the merged course. A later batch could therefore introduce an older release after newer topics.
- Added `_validate_chronological_topics` and invoke it after all batches have been merged and before persistence/lesson queueing. Added regression coverage for individually valid but globally out-of-order batches.
- Commits: prompt `fcece2b2a7aa81a215d32e1b79ccdf7959605d2e`; implementation `28e1917e924962086dc143a4deb58b76312933b3`; regression `377fe87b76a31e61eee03ecb95453f65f3e2bab9`.
- Validation: exact-head CI for the latest implementation commit has not yet returned; no local target-host or GPT-OSS 20B runtime validation is claimed.

- Added `tests/test_master_engineering_prompt_contract.py` to guard the new subject-agnostic learning contract against accidental removal. The assertion wording was checked against the actual prompt text after the first draft exposed a mismatch; the final test now checks the exact phrase used by the prompt.


## 2026-11-11 — Lesson self-audit and semantic assessment prompt v6

- Added a pre-delivery self-audit instruction covering version/date chronology, commands/APIs/code against the stated release, prerequisites, missing steps, contradictions, unsafe side effects, and expected outputs. Detected defects must be corrected before returning; execution must never be claimed without actual execution evidence.
- Added explicit semantic assessment guidance: accept valid paraphrases and alternative correct approaches; distinguish partial correctness from factual error and explain missing concepts rather than relying on exact-string matching.
- Preserved additive correction/history behavior. Bumped the lesson-generation prompt registry to `learning-lesson-v6`; lesson-repair remains `learning-lesson-repair-v5` because its prompt text did not change. Updated registry/self-correction tests and learning documentation.
- Commits: `aae86acb589e159235519821505c805fc8551c5d`, `f94ffc4403b4a39ba8c79dfd6f34efb9117c0bef`, `97d6d11050ef2576c0d0f2c5457ecae943e9e959`, `6fb7808786655024f4242df63fe1ae19ff0f7c21`, `144b7eb6d3d3e54e4f52b22de63f9a3eb45c4e5a`.
- Validation: prompt/registry/test/documentation references were cross-checked. Exact-head CI and target-host execution remain unverified.


## 2026-11-11 — Remaining acceptance gaps identified (not closed)

- The lesson prompt now asks for semantic assessment, but `submit_assessment` still uses deterministic `accepted_phrases` rubric scoring as its progress source. The separate semantic reviewer is opt-in/advisory and does not change score or progress. This does not yet fully satisfy automatic acceptance of semantically correct paraphrases; a safe, auditable integration remains open.
- General research/chat answers are persisted in conversation history, and the separate browser-learning workflow stores ChatGPT lesson outputs as unverified lessons. General chat/research responses are not yet automatically ingested as subject-scoped learning candidates for later curriculum correction. This remains open; do not claim the prompt change alone implemented it.


### 2026-11-11 — اصلاح خطای indentation در اعتبارسنجی ترتیب سرفصل‌ها

- CI دقیق SHA قبلی `9b5b1731e39fbc8d1500f7b0b83ad72f1cf14841` شکست را نشان داد: `app/learning_curriculum_tasks.py:689` به‌دلیل خروج ناخواستهٔ validator ترتیب نسخه‌ها از بلوک `with` دارای `IndentationError` بود. همین خطا باعث شکست collection در ۲۹ ماژول تست و شکست تست Windows storage شد.
- فراخوانی `_validate_chronological_topics` و ساخت مجموعهٔ URL منابع دوباره داخل همان بلوک تراکنش قرار گرفتند؛ metadata همان متغیر `topic_metadata` را استفاده می‌کند. تغییر کد در commit `ff84957543644d74a04169a1bf13b57f6f6c1b8b` ثبت شد.
- روی SHA جدید، workflowهای tests و browser-e2e در حال اجرا هستند؛ تا پایان آن‌ها نتیجهٔ موفق اعلام نمی‌شود. شکست browser-e2e در SHA قبلی در مرحلهٔ نصب Chromium و به‌علت DNS ناموفق مخازن Ubuntu بود، پیش از اجرای smoke test؛ این شکست به‌عنوان خطای برنامه طبقه‌بندی نمی‌شود.


## PR #710 — semantic assessment execution and chat-to-learning ingestion

- Exact-head CI audit found that lesson prompt v6 requested semantic equivalence but `submit_assessment` still persisted only deterministic phrase/rubric scoring. The assessment path now saves the deterministic attempt first, closes the database transaction, then invokes the configured independent semantic reviewer. Only an all-`matches` result can promote that attempt to 100/completed; partial, incorrect, uncertain, unavailable, malformed, or identity-invalid reviews retain the deterministic baseline. The final score, score provenance details, path progress and idempotent replay are regression-tested. This is model-assisted grading, not factual certification.
- General assistant answers persisted through `append_assistant_message` are now staged locally as `learning_chat_candidates` under migration 45. Candidates retain the query hint, conversation/message/task identifiers, SHA-256 hashes and provenance, begin as `unverified`, and are never automatically promoted to trusted factual knowledge or sent to an external provider. Very short answers and obvious credential-bearing exchanges are skipped. The candidate capture is best-effort after chat persistence, so staging failure does not discard a saved conversation.
- The subject hint is the originating user query, not yet a canonical taxonomy label; candidate-to-course promotion remains a separate workflow. The ingestion path covers assistant messages persisted in local chat history, not transient responses that are never stored.
- Exact-head CI on `e62342e79d882c44e07340e28a728bcbf03846ab`: main suite **2028 passed / 50 deselected**; Windows storage **11 passed / 47 deselected**; browser E2E and dependency audit succeeded; generated learning artifacts, Markdown links, import-cycle guard, retrieval benchmark and claim-to-test coverage benchmark all succeeded. The claim-to-test benchmark passed 10/10 with zero false accepts and zero false rejects.
- Target-host execution and a live `gpt-oss:20b` benchmark were intentionally excluded from the merge gate at the user's direction and are not claimed as completed.


## Universal learning contract v2 — source coverage and delivery policy

- Branch: `feature/universal-learning-contract-v2`, based on post-PR-710 main commit `9e198a0640593bcc3892f3a97aa8956ba522653c`.
- Master prompt strengthened with subject-map and release-ledger requirements, exact per-lesson/per-claim source and applicability provenance, true release-date ordering (not lexical version ordering), resumable evidence processing with no total source/version/year/lesson caps, release monitoring and additive correction revisions, and persistent/temporary provider/model selection acceptance.
- Prompt merge policy now distinguishes reproducible exact-SHA automated gates from owner-local, target-host, physical-device, and human acceptance. Unavailable tests remain NOT RUN/PENDING and are not silently passed; they do not block routine code delivery by default. Repository-enforced checks and independent security approval are not bypassed.
- Curriculum source delivery changed from repeatedly sending the same first eight sources to round-robin source batches. The task forces continuation until all retained source records have been presented to the learning model, even if the model prematurely returns `has_more=false`. Evidence-only continuation batches can complete without inventing duplicate topic titles.
- Removed fixed caps on topic source URL count, version/year/date array count, and coverage-area count. The JSON response and prompt budgets remain per-request safety bounds; the full curriculum remains checkpointed and resumable.
- Initial curriculum research now requests up to 30 fetched pages per query request. Release-watch polling retains its previous five-result page to preserve existing source-fingerprint semantics; its query set now also covers documentation errata, compatibility changes, security CVEs, deprecations, removals, and EOL. Neither per-query page size caps the total course.
- Added regression tests for 103-source round-robin pagination, complete review of 17 sources across three batches despite premature model completion, metadata arrays with 45 releases/source URLs, and web retrieval above five pages.
- Exact-head CI has not yet run for this branch. The tests and implementation are pending automated verification; no local/target-host/human test is claimed. Remaining known gaps include a durable canonical subject/release coverage ledger, automated candidate-to-course promotion, lesson correction/revision workflow, and verification of all provider-role settings/temporary overrides.



### Full-source retention and publication-date provenance

- Added learning schema migration 46, `complete-curriculum-source-body-retention`, with `learning_research_source_text`. Full fetched page text is stored once per task/source hash and linked to the resulting immutable research path; repeated task checkpoints and `learning_path_research.sources_json` retain only source metadata/excerpts.
- Curriculum research now rehydrates complete bodies from the source-text table. Legacy checkpoints with excerpt-only evidence attempt to re-fetch their exact known HTTPS URLs; if unavailable, the excerpt remains explicitly incomplete and is never represented as a complete page.
- Each full source body is split into ordered 1,000-character evidence chunks. Chunks are interleaved across research query angles and source records, and the existing source-batch continuation now covers every chunk before the model may finish the curriculum.
- HTML metadata extraction records common publication and modification fields (`article:published_time`, `datePublished`, `DC.date.issued`, `article:modified_time`, `dateModified`, `last-modified`, and `time[itemprop]`). Unknown dates remain null; retrieval timestamps are stored separately.
- Migration tests now assert schema version 46 and source-body table structure; curriculum tests cover full-body persistence/chunk order; web-source tests cover publication/update metadata. Exact-head CI is pending.
- The web retrieval page remains capped at 30 results per query request by provider/request safety limits; the number of queries, source bodies, source chunks, and total course batches is not capped by that page size.



### Release chronology validator refinement

- Curriculum chronology now uses the recorded release date first, then release year, and product-specific version order when dates are unavailable. This avoids relying only on lexical version labels and supports prerelease ordering before stable releases.
- Added regressions for release dates that conflict with otherwise ascending version labels and for release-candidate versions sorting before the matching stable release.
- These changes are awaiting exact-head CI.



## Current-state correction — PR #710 merged; PR #711 is the active learning continuation

- Any earlier dated entry in this log stating that PR #710 was open, Draft, or waiting for local/target-host testing describes a historical snapshot and is superseded. PR #710 merged into `main` on 2026-11-11 as `9e198a0640593bcc3892f3a97aa8956ba522653c`.
- The current follow-up is PR #711, branch `feature/universal-learning-contract-v2`. Its exact head and CI status must be read from live GitHub; no earlier SHA or test result applies to it.
- The source-body retention and common HTML publication/modified-date extraction work is implemented in this follow-up with migration 46. It must not continue to be listed as an outstanding gap once its exact-head CI passes.
- Historical note: the release watch previously polled five results per query to preserve the initial fingerprint baseline. PR #714 expands each recurring query to the maximum supported search page (30 results); existing watches may therefore enqueue one intentional additive refresh as their baseline expands. This increases coverage but does not claim exhaustive internet-wide detection.



## 2026-11-12 — Non-destructive learning admission and cursor-based chat evidence

- Clarified the master engineering contract: data retention/admission is independent from source authority, lesson completeness, test pass, semantic-review verdict, and learner mastery. Low-confidence or malformed material remains preserved with provenance/status; assessment is not a deletion gate.
- Extended chat-observation retrieval with a stable candidate-ID/content-offset cursor. Search now matches both the original user query and answer content, and long answers are delivered in bounded chunks without losing their remaining text.
- Curriculum synthesis checkpoints the cursor and continues across additional batches until all matching prior assistant observations have been delivered. This is separate from external source pagination and does not promote observations to trusted facts.
- Added regression coverage for content-only topic matches and reconstructing all chat observations from bounded pages.
- Local test execution is unavailable in this editing session; exact-head GitHub CI is required before merge. No local/target-host/model runtime pass is claimed.


## 2026-11-12 — Wider automatic release-watch discovery

- Increased each recurring release-watch query from five results to the full 30-result page supported by the public-source discovery adapter.
- Added a regression where the changed release note appears after the first five results; the watch must detect it and enqueue a versioned curriculum refresh.
- Existing watch fingerprints may trigger a one-time additive refresh after this coverage expansion. Historical curricula and lessons remain unchanged.
- The 30-result limit is the search adapter's per-query page bound, not a total curriculum/source-retention cap; exhaustive detection across all public websites is not guaranteed by search alone.

## 2026-11-12 — Autonomous Engineering ownership, recovery, and modularization

- Reused the existing ownership/recovery implementation from the earlier unmerged PR #707 and ported it onto the current main baseline `461c0a2b1deaf5f8af8486846f167da8185c580a`, preserving the concurrently merged release-watch improvements.
- Kept ownership boundaries explicit: repository worktree execution lock, checkpoint-watcher lifetime lock, watcher process identity, and durable task/PR state mutex are separate modules with separate responsibilities.
- Durable manual-task and PR state transitions are serialized across Python and PowerShell. The local state directory uses one shared path contract, and sequential local-state operations are pinned to the unique `autonomous-state-owner` Windows Runner label.
- Checkpoint metadata binds readiness to run/task/base SHA and process identity. Ambiguous process identity, access-denied inspection, failed termination/reaping, malformed metadata, and patch-size mismatch fail closed and preserve existing state.
- Fixed pending PR URL validation: the prior raw regular expression escaped the dot twice, rejecting valid GitHub URLs. Validation now parses the URL, enforces HTTPS and the GitHub host, rejects credentials/query/fragment, validates path segments, and requires the path PR number to match the durable record.
- Updated workflow contract tests to reflect the concurrency-safe design: manual task persistence executes inside the serialized controller job on the single state-owning Runner, rather than in an independent pre-gate job.
- Renamed exported PowerShell functions to approved verbs. The previous module import warning polluted stdout and caused the cross-language SHA-256 equality test to fail despite the digest being correct.
- Extracted GitHub REST/GraphQL transport and exact-SHA workflow polling into `autonomous_engineering_github.py`.
- Extracted PR discovery, validation, owner-review handoff, post-merge verification, and durable pending-PR publication into `autonomous_engineering_pull_requests.py`. The cycle controller retains its public CLI and compatibility functions and injects dependencies; the new modules do not import the controller.
- Exact-head CI on the corrected architecture head has not yet been rerun. Prior heads demonstrated passing Windows storage/recovery, Browser E2E and dependency audit, but Linux failed on stale static assertions that have been corrected. No green result is inferred from a prior SHA.
- The live Codex/Ollama run remains a separate runtime blocker: the previous target-host run failed because Codex CLI rejected a reserved built-in `model_providers.ollama` override. It must be fixed and tested before claiming live Autonomous Engineering operation.
- Target-host crash/restart, soak, staging restore/rollback, and owner acceptance remain external acceptance gates. No automatic deployment, destructive state cleanup, or user-data migration is introduced.

## 2026-11-12 — Codex/Ollama runtime and context validation

- Removed the implicit `gpt-oss:20b` fallback. The dashboard lists installed original Ollama models, excludes generated context variants, and saves only a model that exposes an architecture-specific context limit of at least 64k tokens and the `tools` capability.
- Added hardware-aware context selection from model KV-cache metadata, installed model size, and measured free physical RAM. The selector fails closed on missing metadata or insufficient headroom and persists a context-specific model variant without mutating the original model.
- Replaced the rejected reserved built-in provider override with the documented custom provider ID `ollama-local`, configured for the local Ollama Responses endpoint and no authentication. Timeout and retry settings now belong to this unique custom provider ID.
- Fixed the PowerShell-to-Python context bridge by writing JSON to an explicit temporary file and invoking `app/ollama_context.py --input-file`; the previous native stdin pipeline could reach Python as empty input and raise `Expecting value: line 1 column 1`. The temporary file is removed in a `finally` block.
- Added model metadata, context selection, explicit-file bridge, Codex provider, settings API, and browser UI regressions. Exact-head CI and the real Windows Codex/Ollama diagnostic remain pending.

- The first exact-head Linux focused run exposed two test-fixture issues: the low-memory case failed earlier than the intended 64k-capacity gate, and one metadata test accessed persistent settings without isolating its database dependencies. The test now uses a 10 GiB boundary case and mocks settings/hardware explicitly. A fresh exact-head CI run is still required.


## 2026-11-12 — PR #719 exact-head integration corrections

- Active implementation: PR [#719](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/719), branch `feat/autonomous-engineering-complete-final-20261112`, based on main `461c0a2b1deaf5f8af8486846f167da8185c580a`.
- The first combined runtime head `581ba179b2303a88bd2a1a8737479e38946aeeb6` exposed regressions in the shared LLM adapter: provider-routing helpers and model identity had been removed, and `chat()` no longer accepted output/context overrides. Follow-up commits restored OpenAI-compatible chat/embedding routing, provider-scoped model identity, direct learning-lane routing, and the bounded `num_predict`/`num_ctx_override` contract. The Codex regression was aligned with the documented custom provider ID `ollama-local`; the reserved built-in `ollama` namespace remains untouched.
- A subsequent focused checkpoint test exposed a real refactor defect in `scripts/autonomous_engineering_cycle_checkpoints.py`: the extracted watcher function referenced module globals (`os_name`, `sys`, `subprocess`, `ROOT`) instead of its injected dependencies. The watcher now uses `os_module.name`, `sys_module`, `subprocess_module`, and the injected `root`; `restore_checkpoint` retains its own `os_name` argument. The focused regression suite must pass on the new exact head before acceptance.
- Issue [#290](https://github.com/cognitive-kernel/Personal-AI-assistant/issues/290) explicitly prohibits automatic PR merge. The previous sentence in section 9 of `MASTER_ENGINEERING_PROMPT.md` that pre-authorized autonomous merge conflicted with that constraint; it has been replaced with owner-only manual merge and exact post-merge verification. Regression tests guard the UI and operations guide against reintroducing automatic-merge claims.
- Corrected user-facing page and operations documentation that incorrectly described automatic PR merging. The controller leaves validated PRs open for owner review, never calls the PR merge API, and advances only after the owner manually merges and exact post-merge CI succeeds. Manual task persistence documentation now matches the serialized concurrency-slot implementation.
- Exact-head CI snapshot on `92db74af655253f90caf7747c9ec2b87ed76ef9e`: focused checkpoint ownership/concurrency tests passed; Windows Storage (including real watcher start/stop/recovery, PowerShell-to-Python context bridge, fault injection, lock exclusion, PowerShell parsing, and SQLite restore/migration checks) passed; Browser E2E passed; dependency audit passed. The full Python suite was still running at the time of this snapshot. Subsequent prompt/status/log edits require fresh exact-head CI. No target-host Codex/Ollama tool-call smoke, soak, crash/restart acceptance, or staging restore/rollback is claimed.
- The full-suite run on that SHA subsequently completed with **2,127 passed, 2 skipped, 51 deselected, 7 failed**. Five failures shared a callable-shadowing defect in `ollama_status` (the injected context-variant predicate was overwritten by a bool and then used again); one dashboard test referenced documentation variables declared in a different test; one Codex test still expected the removed `--oss` arguments instead of the current custom-provider config. These were corrected in the follow-up commits; exact-head CI must verify them.
- No direct main write, auto-merge, deployment, destructive state reset, or user-data deletion was performed. Independent security review and target-host acceptance remain open.


## 2026-11-12 — PR #719 exact-head verification complete

- Exact tested head: `1528b86cdc0c0f70a17be2434e374ec7ede2c61c`, based on main `461c0a2b1deaf5f8af8486846f167da8185c580a`.
- Focused checkpoint/context/provider suite: **11 passed**.
- Full Python suite: **2,135 passed, 2 skipped, 51 deselected** in 226.49 seconds. No failures.
- Windows Storage regressions: **passed**, including explicit PowerShell-to-Python context-file bridge, real watcher start/stop/recovery, checkpoint fault injection, cross-process repository lock exclusion, PowerShell parsing, and SQLite migration/restore/staging cleanup.
- Browser E2E: **passed**. Dependency audit: **passed**. Deterministic lexical retrieval benchmark: **passed**. Fail-closed claim-to-test coverage benchmark: **passed**.
- Follow-up defects closed before this run: preserve the injected context-variant predicate in `ollama_status`; import `OllamaModelMetadataError` in the service module; place documentation fixtures in the correct dashboard test; align Codex argument tests with the custom `ollama-local` provider; include a human `merged_by` actor in the accepted-merge fixture; reject bot merge actors before post-merge validation or state cleanup.
- Issue #290 remains authoritative: no automatic PR merge, deployment, cloud provisioning, or remote execution. The controller never calls the merge API and accepts only a human merge actor; owner review and manual merge remain required.
- This CI proves repository tests and the configured Windows storage regression job only. A real target-host Codex/Ollama tool-call smoke, long-duration soak, crash/restart acceptance, staging restore/rollback, and independent security review (Issue #52) remain pending and are not claimed.
- No direct write to `main`, force-push, deployment, destructive state reset, or user-data deletion occurred. This verification snapshot is for the exact SHA above; any subsequent commit requires its own exact-head CI.

## 2026-11-13 — PR #742: enforce server-side confirmation for destructive AI-learning reset

### Root-cause analysis

- `POST /api/ai-learning/reset-learning-data` deleted captured topics, lessons, content versions, run history, and query traces after checking browser-worker quiescence.
- The exact confirmation phrase was enforced only by the browser UI. The API accepted a bodyless POST, so a local caller bypassing the UI could invoke the destructive operation without the confirmation step.
- Worker quiescence prevented concurrent writes but did not establish explicit user intent; these are separate safety invariants.

### Corrective change

- Add a strict Pydantic request contract requiring the exact phrase `RESET AI LEARNING DATA` and rejecting missing, legacy, or extra fields before the reset function is called.
- Update the active AI-learning UI to submit that phrase to the server.
- Add regressions proving invalid requests do not call the reset operation and a valid request invokes it once.
- Update the operator/testing instructions. The existing worker/lease checks and reset data semantics are unchanged.

### Data safety and validation

- No database, migration, stored lesson, course, task, or user data was modified by the implementation.
- Exact-head GitHub Actions for PR #742 are pending; no local or human test is claimed.
- Residual risk: the operation remains intentionally destructive after explicit confirmation and worker-quiescence checks. This fix does not replace backup/restore acceptance or independent security review.


## 2026-11-14 — Windows Codex sandbox mutex diagnosis (PR #757)

- Re-read target Runner logs and the upstream Codex Windows sandbox helper. The elevated helper opens `Global\CodexSandboxSetup` using a protected DACL granting full access only to LocalSystem and Builtin Administrators; the helper source explicitly describes the lock as limited to those identities. The configured Runner is deliberately non-admin, so the elevated helper is not a valid execution backend for it. This matches the exact `open sandbox setup mutex` runtime failure and upstream Codex issue #50163.
- The same run's standalone MXC probe passed. The subsequent MXC agent smoke was inconclusive because the prompt supplied Python `-c` syntax to `cmd.exe`; the log shows malformed quoting and command errors. The later elevated fallback produced the mutex error. These are separate failures and are no longer conflated.
- Replaced the smoke command with a shell-native workspace create/read/delete sequence, removed elevated mode from the default non-admin backend candidates, retained MXC first and restricted-token unelevated only as a smoke-tested fallback, added a 15-minute workflow-step timeout, and classified the mutex error in sanitized diagnostics.
- Added regression coverage for the explicit unelevated backend contract and mutex error classification.
- No Runner elevation, ACL modification, Codex binary patch, unsandboxed execution, Pause change, dispatch, task/checkpoint mutation, or direct write to main was performed.
- Validation is running on exact head `bace36d997d57a2063cc6123ca2902c6c8f5f967` and subsequent documentation commits will require a fresh exact-head CI pass. The target-host operational smoke remains pending while the durable Pause is enabled; this log does not claim the sandbox is operational yet.


## 2026-11-14 — Autonomous recovery circuit breaker (PR #757)

- Root cause: per-run retry limits alone did not bound repeated workflow-level recovery. A persistent runner/Codex failure could trigger another workflow after each bounded backoff indefinitely; the delay capped at 240 seconds but the retry count did not.
- Change: the recovery workflow now opens a circuit breaker after three consecutive failed/timed-out autonomous runs and exits without dispatching another run. Existing Pause checks remain first. The pending task and checkpoint are left untouched; an owner must inspect the first failing run and explicitly resume after the cause is corrected.
- Regression coverage: static workflow-contract tests verify the threshold, breaker-before-dispatch ordering, durable-state preservation, Pause gate, and bounded backoff.
- Safety: no Pause setting, Runner identity, ACL, sandbox policy, secret, task/checkpoint data, or main-branch content was changed. No autonomous run was dispatched by this change.


## 2026-11-14 — POSIX owner-loss regression follow-up (PR #757)

- Exact-head CI on `8f54402e4ef4bcb5041a9a890e78d841630b54ea` found two failures after 2,236 tests passed and 13 were skipped: the temporary owner harness could not import the repository's `scripts` package because Python placed the temporary script directory first on `sys.path`; and the early-child-exit test double had no `pid`, while the POSIX cleanup path dereferenced it unconditionally.
- Root causes were distinct from the process ownership design: a test-harness import assumption and an undocumented optional-process-identity assumption at the cleanup boundary.
- Corrective changes: the harness explicitly inserts the repository root derived from the test file's absolute path; POSIX cleanup now invokes process-group draining only when a valid positive PID is exposed. A missing PID cannot trigger cleanup against an unrelated process group.
- The regression remains enabled; no tests were skipped, deleted, or weakened. The POSIX owner-loss test still verifies that a live descendant is terminated after the output owner disconnects.
- Follow-up exact-head CI on commit `395e73df8d39449e77116e3a080deca770762e34` was started; dependency audit completed successfully, while full tests, Windows storage regressions, Browser E2E, and CodeQL were still running at the checkpoint. A further portability refinement changed the harness root derivation to use `Path(__file__).resolve().parents[1]`; its new exact-head matrix must be checked independently.
- Runtime safety: durable Pause remains enabled. No Runner, service, local process, task dispatch, or autonomous execution was started. No task/checkpoint/user data was changed.
- Residual acceptance: full exact-head CI, real target-host Codex sandbox smoke/soak, crash/restart acceptance, and independent security review remain open. The target-host gates are intentionally not run while the system is paused.


## 2026-11-14 — bounded checkpoint Git execution

- Deep review found a remaining unbounded subprocess path in `autonomous_engineering_checkpoint.py`: watcher snapshots and checkpoint restore used direct `subprocess.run` calls for Git commands and binary `git apply`. These operations bypassed the shared process-tree owner and had no hard deadline.
- Root cause: process ownership/deadline enforcement had been applied to controller and Codex commands, but the checkpoint module retained its older local subprocess helper.
- Corrective change: route checkpoint Git status/diff and patch-check/apply operations through `autonomous_engineering_command_runner.run_command`, with a 120-second per-command deadline and the same Windows Job Object/POSIX process-group cleanup contract.
- The command runner now accepts explicit text or byte stdin. Binary patch input is passed in byte mode and captured output is decoded only at the result boundary; the saved patch is never newline-translated or re-encoded.
- Regression coverage: byte-for-byte stdin preservation and an assertion that checkpoint Git delegates to the bounded process-tree runner. Existing checkpoint restore/recovery integration tests remain enabled.
- Operator documentation was corrected: recovery is no longer described as indefinite; it is bounded by two attempts/two hours per workflow run and a three-consecutive-failure circuit breaker. The pending task/checkpoint remain preserved while the breaker is open.
- Exact-head CI for these follow-up changes is required. Durable Pause remains enabled; no Runner, service, local process, task dispatch, or autonomous execution was started. No task/checkpoint/user data was modified.


### Binary stdin regression precision

The binary-input regression was tightened to include actual NUL, CRLF, and non-UTF-8 bytes, ensuring the test detects text-mode conversion rather than merely exercising a byte-looking payload. The test remains byte-for-byte and the exact-head CI must include this final test fixture.


## 2026-11-14 — exact-head repository validation passed (PR #757)

- Exact tested code/documentation head before this evidence-only update: `5a8a405e0141be2978a9a92a596d82a32174c73b`.
- Full Python suite: **2,240 passed, 13 skipped, 51 deselected in 176.72 seconds**. Focused checkpoint ownership/concurrency regressions: **11 passed in 5.61 seconds**.
- Windows storage/process/checkpoint regression job: **passed**, including real checkpoint watcher startup/stop/recovery, ownership and recovery fault injection, and process/lock checks.
- Browser E2E: **passed**. Dependency audit: **passed**. CodeQL: **passed**. Generated learning artifacts, repository-local Markdown links, module-time import-cycle guard, deterministic lexical retrieval benchmark, and fail-closed claim-to-test coverage benchmark: **passed**.
- Exact workflow evidence: [tests run 43627292329](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292329), [Browser E2E run 43627292307](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292307), [dependency audit run 43627292331](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292331), [CodeQL run 43627292305](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43627292305).
- This evidence covers GitHub-hosted CI and the configured Windows storage regression environment. It does not prove the actual user's non-admin Runner sandbox, live Codex/Ollama calls, long-duration soak, or target-host crash/restart acceptance.
- PR #757 remains draft and unmerged. Durable Pause remains enabled; no Runner/service/process or autonomous dispatch was started. No task/checkpoint/user data was modified.
- A status-document evidence update follows this tested head and therefore requires a fresh exact-head CI run; the prior green result is not attributed to the later SHA.


## 2026-11-14 — Windows identity and session portability audit

A portability audit after the process-ownership CI pass found that the durable-state lock
still used a `Local\\` named mutex with the creator token's default object ACL. That
contract was not suitable for cross-session/cross-account use. Python and PowerShell now
share a byte-range lock on `autonomous-durable-state.lock` in the configured state
directory (`msvcrt.locking` and `.NET FileStream.Lock`, byte 0, length 1). The lock file
is persistent metadata only; ownership is the kernel lock and is released on process exit.
A Windows PowerShell/Python interoperability regression and a static session-independence
contract test were added.

The main autonomous workflow and Windows sandbox diagnostic no longer pin Python to
`C:\\Program Files\\Python311` or Ollama to an individual user's profile. They resolve
both executables from the PATH of the actual Runner service identity. The default Runner
root now derives from `%ProgramData%`, not a fixed drive path. A regression test prevents
these account-specific paths from returning. Operational documentation now requires
Python/Ollama to be visible in the Runner identity's PATH and explains the separate
shared-state ACL contract.

The configured Runner and application identities remain installation parameters and
are resolved to SIDs on the target host at provisioning time. Unqualified names and
dot-local names resolve to the current machine; DOMAIN\\name and UPN identities remain
external identities and are not silently converted to local accounts. The application
principal may be a user or group. ACLs are granted only to the configured SIDs; the
built-in Administrators role is inspected solely to reject an elevated Runner, not
granted access to the data directories. The Runner remains non-administrator.

A follow-up source audit also found an undefined `$ollamaPath` reference in the Runner
preflight after `Get-Command ollama` had already resolved `$ollama.Source`; this is now
consistent. Windows identity normalization and ACL operations were extracted into
`scripts/AutonomousWindowsIdentity.psm1`, and Windows CI now exercises local, dot-local,
domain-qualified, and UPN normalization. No local Runner, service, process, or
autonomous task was started. Actual domain-account resolution, service logon, ACL
effective-access checks across two real accounts, and target-host crash/restart acceptance
remain pending.


## 2026-11-14 — Prevent per-user state-root fallback

The portability audit found one additional source of split-brain state: when PROGRAMDATA was absent on Windows, execution_state_directory() silently fell back to the current user's home directory. A relative AUTONOMOUS_ENGINEERING_PROGRESS_DIR could also resolve differently under different working directories. Windows now fails closed if PROGRAMDATA is unavailable, configured state roots must be absolute, and the existing POSIX default path is preserved to avoid stranding prior state. Regression tests cover both rejection cases.


## Final exact-head CI evidence — 2026-11-14

Exact tested code head: ab703a284752c80531e9f25e0b7ad53a04c453a0.

- Full Python suite: 2,244 passed, 13 skipped, 51 deselected in 243.29 seconds.
- Focused checkpoint ownership/concurrency regressions: passed.
- Windows storage/process/checkpoint regressions: passed, including Python/PowerShell shared file-lock interoperability and PowerShell parser checks.
- Browser E2E, dependency audit, and CodeQL: passed.
- Generated learning artifacts, repository-local Markdown links, import-cycle guard, deterministic lexical retrieval benchmark, and fail-closed claim-to-test coverage benchmark: passed.

Evidence: Tests/Windows regressions https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863471 ; Browser E2E https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863440 ; Dependency audit https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863452 ; CodeQL https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43629863507 .

The subsequent documentation-only evidence update does not change runtime code and is followed by a fresh exact-head CI run. Target-host cross-account ACL verification, non-admin sandbox smoke/soak, crash/restart acceptance, and independent security review remain pending. Durable Pause remains enabled; no Runner, service, or autonomous process was started.

## 2026-11-15 — Dashboard admission, recovery phase boundary, and shared state core

The full module audit found that the workflow's durable single-task guard was correct, but the dashboard submitted non-empty manual tasks without checking that guard. A previous durable task could therefore cause the workflow to reject a task after the dashboard had already accepted the dispatch. The dashboard now checks task, owner, pending-PR, and interrupted-cleanup markers while holding the same durable-state lock; it never reads task text. It also checks the controller-owned open-PR list. If state or GitHub cannot be verified, the dashboard fails closed. Empty dispatch remains the explicit resume/reconcile path for already-persisted work; no replacement, deletion, or automatic abandonment is performed.

A second split-brain defect existed because the dashboard and Runner could resolve different state roots on Windows. The canonical machine-aware resolver and finite-timeout OS lock primitive now live in the installed `app/autonomous_engineering_state.py` package. Dashboard and Runner compatibility facades delegate to that same implementation. The four shared state/lock source files are byte-identical on PR #760 and PR #761, preserving either merge order. App/Runner lock contention is tested across separate processes.

Recovery classification now uses the exact controller task-execution step as the boundary. Admission, schedule gate, prerequisite/setup, sandbox, dependency installation, pause-gate, post-execution, and ambiguous job-level timeout failures do not increment the task-execution circuit breaker or dispatch a duplicate task. Unknown/malformed evidence fails closed. This does not bypass the durable pending-task contract.

### Exact-head CI evidence

- PR #761 head `d976b639314bfe1bd4da74d8f316e30ba274eacc`: **2,302 passed, 13 skipped, 51 deselected** in 251.95 seconds; Windows storage regressions, Browser E2E, Dependency Audit, CodeQL, generated artifacts, Markdown links, import-cycle guard, retrieval benchmark, and claim-to-test coverage benchmark all passed.
- PR #761 evidence: tests/Windows [run 43703252064](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703252064); Browser E2E [run 43703252121](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703252121); CodeQL [run 43703252128](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703252128); Dependency Audit [run 43703252113](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703252113).
- PR #760 head `82d02119191b99d0ba071e8fd6f08841db2c7d7b`: **2,257 passed, 13 skipped, 51 deselected**; Windows storage regressions, Browser E2E, Dependency Audit, and CodeQL all passed.
- PR #760 evidence: tests/Windows [run 43703140738](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703140738); Browser E2E [run 43703140734](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703140734); CodeQL [run 43703140730](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703140730); Dependency Audit [run 43703140767](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43703140767).

Both PRs remain Draft and unmerged. No live recovery dispatch or autonomous task was started. The existing Runner pending task/owner/checkpoint/Pause/ACL state remains untouched. Target-host full Windows suite, cross-account ACL/effective-access verification, non-admin sandbox smoke/soak, crash/restart, real Ollama/Codex execution, and owner acceptance remain pending. The next live verification must resume the existing durable task with an empty dispatch; a new non-empty manual task is correctly rejected until that state is owner-approved and cleared by the verified post-merge lifecycle.

### Documentation-snapshot exact-head revalidation

After the operational status and delivery-estimate documentation was synchronized, both documentation snapshots were revalidated at their exact heads:

- PR #761 documentation head `e61f3053f074f46cc920ac2c75e0c877b6785928`: **2,302 passed, 13 skipped, 51 deselected** in 261.39 seconds; Windows storage, Browser E2E, Dependency Audit, CodeQL, artifact/link/import-cycle checks, and both benchmarks passed. Runs: tests/Windows 43703825228, Browser 43703825221, Dependency 43703825269, CodeQL 43703825225.
- PR #760 documentation head `72146234785a34a6e11c15177a17a088a615e0c3`: **2,257 passed, 13 skipped, 51 deselected** in 257.92 seconds; Windows storage, Browser E2E, Dependency Audit, and CodeQL passed. Runs: tests/Windows 43703785105, Browser 43703785108, Dependency 43703785127, CodeQL 43703785100.

These are hosted CI results only. Target-host Windows/ACL/sandbox/restart and live Ollama/Codex acceptance remain outstanding.

## 2026-11-16 — Autonomous Engineering dashboard status and dispatch responsiveness

A review of the Windows report and the dashboard/API path identified several coupled UI responsiveness defects:

- The status endpoint called the normal Ollama readiness path. When model capabilities metadata was absent, that path could perform a real /api/chat tool-call inference with a 45-second timeout during an ordinary status refresh. This made the initial dashboard status request unexpectedly expensive.
- GitHub run inventory and repository-variable reads were sequential even though they are independent, adding both CLI timeouts to one status request.
- The browser had no single-flight guard for status refreshes and no request deadline. Manual refreshes and the 30-second poll could overlap while the backend was still checking local components.
- After a successful dispatch response, the UI could re-enable dispatch before GitHub's workflow-run list exposed the new run, creating a duplicate-submission window.

Corrections on this branch:

- Dashboard status checks never start live model inference. They reuse a still-valid cached tool-capability probe; when no evidence exists, the UI reports that explicit model verification is required. Saving model settings remains the explicit path that performs the real tool-call probe.
- GitHub run and repository-variable reads now execute concurrently.
- Browser requests use an abort deadline; status refreshes share one in-flight promise instead of creating overlapping requests.
- Accepted dispatch/resume actions hold the dispatch controls for a bounded visibility window, and action handlers refresh the authoritative server state before releasing controls.
- Added unit and browser regressions for non-inference status checks, cached probe reuse, single-flight refresh, and the delay before a dispatched Actions run becomes visible.

The shutdown trace supplied during diagnosis contains CancelledError while Uvicorn was shutting down. That trace is consistent with in-flight requests being cancelled by the operator's Ctrl+C; it does not by itself establish an independent application exception or explain the original long status request.

**Validation boundary:** source changes and regression tests are committed on the dedicated branch. Exact-head GitHub CI and live acceptance on the owner's Windows machine are pending. No local Runner, autonomous workflow, account, ACL, durable task, checkpoint, or user data was started, reset, or modified by this change.

## 2026-11-16 — Runner dependency preflight ordering

The owner's live Run #43818491529 exposed a separate prerequisite-ordering defect after the dashboard changes: the workflow invoked the real Codex workspace smoke test with the system Python before creating the project virtual environment. The smoke test's process-identity guard imports `psutil`, which is a declared project runtime dependency, but the workflow installed project dependencies only after the smoke test. The result was a deterministic `ModuleNotFoundError: psutil`; Ollama context verification itself succeeded.

The workflow now creates the isolated `.venv` immediately after resolving system Python, installs the project's runtime dependencies there, verifies `psutil`, FastAPI, and Uvicorn imports, and prepends that environment to subsequent step PATH resolution before any Codex smoke test. The later development-dependency step reuses the same environment instead of recreating it. This keeps runtime dependencies isolated from system Python and preserves the existing fail-closed sandbox policy; no weaker or unsandboxed fallback was enabled.

Validation: workflow change committed for exact-head CI. The owner-run failure is confirmed by the captured Job log; successful live Codex workspace smoke and target-host acceptance remain pending.


## 2026-11-16 — Follow-up UI audit: dispatch admission and progress rendering

A second pass over the dashboard found additional client-side edge cases adjacent to the original duplicate-dispatch defect:

- The manual-task form's submit handler relied on the submit button's disabled state. Keyboard/form submission can invoke the form handler independently of a normal button click, so the handler now rechecks the same authoritative dispatch admission predicate as the workflow button: a successful status snapshot must exist, the server must permit dispatch, no active run may be present, no dispatch may be in flight, and the post-acceptance visibility window must have expired.
- The shared dispatch lock now covers both manual-task and empty dispatch paths. A timer synchronizes the controls when the bounded visibility window expires instead of waiting for the next 30-second poll. A successful dispatch remains locked until an active run appears or the bounded window expires.
- A failed status refresh now invalidates the cached UI admission snapshot. The finalizer of an in-flight action can no longer re-enable dispatch based on stale readiness data after the authoritative refresh failed; the UI stays fail-closed until a later successful status response.
- Progress chart conversion previously treated a JSON `null` percentage as numeric zero because JavaScript converts `Number(null)` to `0`. Missing and out-of-range values are now omitted from chart series and displayed as unavailable, not as 0%.
- The browser regression now waits for the post-dispatch status request before asserting that the authoritative refresh occurred. The earlier CI failure was a test synchronization issue: the assertion ran immediately after the buttons were disabled, before the dispatch response/finalizer had necessarily completed. The full Python suite also exposed a stale static assertion after the handler was consolidated; that assertion has been updated to the new shared guard contract.

**Validation boundary:** the prior exact-head run identified one stale source assertion and one premature browser-test assertion; both were corrected on this branch. The subsequent UI follow-up commits have not yet received exact-head CI evidence. No merge, live dispatch, Runner operation, durable task/checkpoint mutation, or user-data change was performed.


A final dispatch-path review covered the ambiguous-outcome case as well: if the browser times out or loses the connection after the server may have accepted a workflow dispatch, the client cannot safely assume that nothing started. The request layer now retains HTTP status information and marks transport/timeout failures as ambiguous. Dispatch and resume handlers apply the same bounded visibility lock after ambiguous or server-side failures, while definitive client-side rejections remain immediately retryable. This closes the retry window where a user could unknowingly submit a duplicate after a lost response.

## 2026-11-16 — Checkpoint watcher support for read-only sandbox workspaces

The first isolated Docker suite after the Runner dependency-ordering fix exposed a separate checkpoint-watcher defect. The test container intentionally mounts the repository read-only and runs as an unprivileged UID. Although the watcher already used a separate temporary Git index, `git add -N` still writes the empty-blob object to the repository's normal `.git/objects` directory. That made real watcher startup fail with `Read-only file system` before it could publish readiness.

The watcher now resolves the repository's actual object directory, creates a per-snapshot temporary object database under its writable checkpoint-state directory, and passes that directory through `GIT_OBJECT_DIRECTORY`. The original repository object database is configured only as `GIT_ALTERNATE_OBJECT_DIRECTORIES` for reads. The temporary index and object database are removed after each snapshot. This preserves the read-only checkout contract and avoids modifying the shared Git index or object database.

A regression test creates an uncommitted project file, verifies that the checkpoint diff is captured using the temporary index/object database, and confirms that the source repository's object counts remain unchanged. The real process tests also execute in the read-only Docker workspace.

Validation on the PR head before this log-only update: **2,321 passed, 13 skipped, 55 deselected** in the complete standard test suite; full isolated Docker sandbox suite passed; Windows storage regressions, browser dashboard smoke, CodeQL, and dependency audit passed. These results apply to the source/test commit that introduced this fix; the final documentation commit is being revalidated separately.

### 2026-11-16 — Windows Codex Job Object completion detection

Run [#43877152580](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/43877152580) reached the real Codex workspace smoke on the trusted `main` commit. The standalone MXC probe returned `MXC_SERVICE_OK`; the Codex JSONL evidence reported a completed turn, successful command exit, the required workspace create/read/delete fragments, and the exact expected agent message. The job nevertheless failed because the progress controller interpreted a zero-time `WaitForSingleObject` timeout on the Job Object as evidence that a descendant was still active.

Windows Job Objects do not provide a general signaled-state barrier for ordinary successful process exit. A further Windows regression also showed why neither an empty job PID list nor `ActiveProcesses == 0` alone proves that every process object has reached its signaled state after a forced job termination. Microsoft guidance for this edge case recommends retaining identity-bound process handles for observed members, terminating members individually, repeatedly collecting newly observed descendants, and waiting on each retained process handle. The process object becomes signaled only when that specific process has terminated; `TerminateJobObject` is asynchronous and is retained only as the final safety net.

`WindowsProcessJob` now queries `JobObjectBasicProcessIdList`, opens each process with synchronization/termination/query access, verifies membership with `IsProcessInJob`, and retains the handle so the PID cannot be reused while it is being supervised. Natural drain waits on those process handles and checks the live PID list repeatedly. Forced drain calls `TerminateProcess` through each retained handle, continues collecting descendants that were spawned before their parent stopped, waits until the PID list is empty and every retained process handle is signaled, and only then invokes `TerminateJobObject` as a final safety net. If process identity, termination, or the bounded drain cannot be confirmed, the attempt fails closed; it does not claim that an uncertain stop succeeded.

The tests also distinguish an exited process object from a PID that remains momentarily discoverable: they check `Process.is_running()` / the stopped process state instead of treating `pid_exists()` alone as proof of execution. Regression coverage verifies natural exit, forced process-tree cleanup, owner exit after supervisor crash, and a real Windows Job Object case in which a child outlives its wrapper.

### 2026-11-17 — Retry Codex task when final report omits its completion marker

Workflow [#44029134044](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44029134044) passed the Runner Python runtime installation, Ollama context preflight, standalone MXC probe, and real Codex workspace create/read/delete smoke. The autonomous task step then failed after Codex exited successfully because the file supplied through `--output-last-message` did not contain exactly one standalone `TASK_COMPLETE`, `QUEUE_EMPTY`, or `TASK_BLOCKED` marker. The existing cycle raised immediately on this validation error, so its bounded two-attempt retry policy did not apply.

The controller now treats an unreadable, missing, or marker-invalid final report as a retryable verification failure. It preserves the same task branch and checkpoint, records the reason, and starts a fresh Codex session for the same task with explicit instructions to write the final report to the supplied output path and place exactly one unquoted marker on its own final line. The task still cannot be published unless the marker is unambiguous and all existing path, test, diff, and exact-SHA validations pass. The report validator also records the number of valid markers found, without logging report contents.

A regression test simulates a Codex turn that exits successfully but omits the marker, verifies that the controller creates a repair prompt and starts a second session, and proves the task prompt/checkpoint are not cleared. Exact-head CI and the next self-hosted Runner acceptance run are pending; no claim of test success or merge is made here.

### 2026-11-17 — Codex task tool arguments must match the sandboxed exec schema

Recovery workflow [#44030146704](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44030146704), job [#133859877159](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44030146704/job/133859877159), ran on `main` at `1552bb0e3edea9dc3c0f5fd303d6dc57ae5d5fa7` before PR #770 was opened. Runner setup, Ollama context verification, and the isolated Codex workspace smoke passed. The task session emitted this Codex tool-router error: `justification requires an explicit sandbox_permissions`; its final report then failed the completion-marker gate.

The successful isolated smoke prompt already specified the complete safe `exec_command` argument contract (`yield_time_ms=10000`, `sandbox_permissions="use_default"`, and omission of `justification`, `prefix_rule`, and `additional_permissions`). The production task prompt only said not to request escalation and did not state these schema fields explicitly. The Ollama-backed task model therefore produced a malformed tool call even though the standalone smoke could succeed.

PR #770 now places the same explicit, non-escalating argument contract in every task prompt and adds a static regression assertion so the production prompt cannot drift away from the tested smoke contract. This does not enable `require_escalated`, widen workspace access, or change the MXC sandbox. The separate missing-report retry remains necessary because a rejected tool call can still leave the final report absent or invalid. Exact-head CI and a post-merge live Runner run are required before accepting this as resolved.


## 2026-11-17 — Persist and surface autonomous-run failure diagnostics

- The post-merge Windows run exposed a diagnostics gap: the trusted controller reduced a Codex `TASK_BLOCKED` report to a generic RuntimeError, while the final report remained in ephemeral `RUNNER_TEMP` and disappeared after the job. The existing run-log panel showed raw GitHub logs but did not preserve or foreground the model's explanation.
- The controller now writes bounded per-run diagnostic records to the shared machine-scoped state directory under `run-diagnostics/<run_id>.json`. Records include run attempt, task/attempt, stage, category, summary, and the final Codex report excerpt when present. Values are length-bounded and redact bearer/GitHub tokens and common secret assignments; files are atomically replaced and keep only the latest 8 entries per run; the diagnostic directory retains at most 100 recent run files.
- Codex process exits, invalid final reports, `TASK_BLOCKED`, local verification failures, GitHub required-workflow failures, and otherwise-unhandled controller exceptions are captured. A generic controller wrapper does not replace a more specific diagnostic for the same run attempt.
- The local API adds a sanitized failure summary to failed run cards and combines persistent diagnostic details with the GitHub job/step and raw workflow logs. The UI displays the cause in the run card, then shows the failure stage, attempts, saved Codex explanation, failed workflow steps, and collapsible raw logs. Historical runs without persisted diagnostic files explicitly state that their former model explanation was not retained.
- Added regression coverage for durable redacted diagnostic writes, shared-state reads, log-based root-cause extraction, API combination, UI wiring, and a real-browser smoke case for a blocked Codex run.
- This change does not alter task-selection, sandbox, retry, or merge policy. Exact-head CI and browser validation are required before merge.

## 2026-11-17 — Autonomous Runner job-local runtime bootstrap

- The coding workflow previously required Python and Node.js to be installed system-wide and visible in the self-hosted Runner service PATH. This made a clean Runner host fail before the autonomous task could start, even though both runtimes are downloadable and can be provisioned within the job.
- The workflow now uses pinned actions/setup-python v7 and actions/setup-node v6 commits to provision Python 3.11 and Node.js 22 into the current Actions job before the existing virtual-environment and pinned Codex CLI installation steps. It no longer treats preinstalled system Python/Node as a prerequisite.
- Added static regression coverage for bootstrap ordering and the pinned Codex version.
- Scope boundary: this is job-local bootstrap on the existing Windows self-hosted Runner. GitHub CLI authentication, Ollama service/model provisioning, Runner registration/ACL setup, and Linux/macOS workflow support remain open; no cross-platform acceptance is claimed. Exact-head CI is pending.
## 2026-11-17 — Dashboard-driven Ollama model provisioning

- The autonomous dashboard previously listed only models already installed in Ollama; a missing selected model had to be downloaded manually outside the UI.
- Added a background model-pull service that calls only the configured loopback Ollama API, disables proxies and redirects, validates model identifiers, limits progress-record size, sanitizes failure details, and serializes model pulls to one active job.
- Added POST/status API endpoints and a dashboard action with explicit user confirmation, progress display, completion refresh, and error reporting. Hardware-safe context and tool-capability checks remain mandatory before saving the model for autonomous execution.
- Added regression coverage for API target/method, progress parsing, single-download admission, identifier validation, and dashboard wiring. Exact-head CI is pending; this feature does not install the Ollama application or provision privileged host services.
## 2026-11-17 — Verified GitHub CLI bootstrap for autonomous jobs

- The autonomous controller invokes GitHub CLI commands, but the workflow previously assumed `gh` was already installed on the self-hosted Runner.
- Added a job-local bootstrap for pinned GitHub CLI 2.104.0. The step downloads the official Windows x64 release and checksum manifest, verifies the archive SHA-256 before extraction, and exposes the executable only through the current Actions job PATH. Existing matching installations are reused; mismatched versions do not silently pass.
- Added regression assertions for bootstrap ordering, pinned version, and checksum verification. The local dashboard still requires GitHub CLI authentication for the application account; this workflow bootstrap uses the scoped Actions token and does not create a user login.
## 2026-11-17 — POSIX shared state root and non-destructive legacy migration

- The autonomous state resolver used a per-user home-directory fallback on POSIX, so the app and a separately running Runner could resolve different task, checkpoint, and diagnostic stores.
- POSIX now resolves its default through platformdirs.site_data_path(), rejects an explicit or platform-derived path inside the current user's home, and retains the machine-scoped Windows resolver.
- Existing legacy POSIX state is copied—not moved or deleted—under the durable-state, repository-execution, and checkpoint-store locks. Symlinks and conflicting file contents fail closed; identical files are accepted. Lock files are recreated under the shared root rather than replacing an actively held lock inode.
- Added platformdirs as a runtime dependency and regression tests for shared path selection, legacy migration, conflict preservation, per-user path rejection, and lock-file safety. ACL provisioning for app/Runner identities remains a separate prerequisite; exact-head CI is pending.
- Dashboard readiness now performs a temporary write probe in the shared state directory instead of treating directory enumeration as proof of write access. The probe is removed immediately and a regression test verifies read-only state is not considered dispatch-ready.
## 2026-11-17 — Enable durable checkpoint lifecycle on POSIX

- The controller previously disabled checkpoint restore, watcher startup, final snapshot, and cleanup unless the host was Windows and PROGRAMDATA was set. This meant POSIX hosts could run without the same durable recovery guarantees.
- Checkpoint lifecycle operations now use the shared state-root resolver on all supported platforms. The watcher launches in a new POSIX session; Windows keeps its detached process-group behavior. Restore and cleanup no longer silently skip because PROGRAMDATA is absent.
- Added regression tests for POSIX watcher session creation, readiness metadata, restore, stop/final snapshot, and cleanup. Exact-head CI is pending.
- POSIX shutdown now signals the watcher's dedicated process group, not only its parent PID, so a Git child cannot continue writing checkpoint state after the watcher exits. The Windows termination path is unchanged.
- Shared state resolution no longer requires HOME/USERPROFILE to exist; home discovery is optional and used only to locate a legacy POSIX state tree for migration. A service identity with no home can still resolve the OS-wide data directory.

## 2026-11-18 — Pin the tested Windows shell in the production Codex prompt

Run [#44296129799](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44296129799) completed the Runner setup and the isolated Codex workspace-tool smoke, but the production task session reported that shell commands could not be executed. The task prompt already specified the non-escalating sandbox arguments added in the earlier tool-schema fix, but it still did not pin the Windows `shell` and `login` fields. The preceding smoke prompt did pin both: the absolute `C:\Windows\System32\cmd.exe` executable and `login=false`. That left the successful smoke and the real task using different tool-call contracts.

The production prompt now requires the same explicit Windows shell fields for every `exec_command`, and requires a bounded read-only Git probe before the agent can report that shell execution is unavailable. The prompt regression test now asserts the shell executable, login mode, PowerShell exclusion, and probe command. This does not enable elevated execution or change the `workspace-write` sandbox.

Validation boundary: exact-head CI and a new self-hosted Runner execution are pending. The prompt alignment is implemented, but the autonomous module is not yet considered operationally verified.

## 2026-11-18 — Codex no-event progress visibility

- Run [#44305904911](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44305904911) completed with failure on exact main SHA `2f7072447ebf50ab22f757ee5b16a468ea7e404e`; it was already completed, so no cancellation was necessary.
- The Windows sandbox smoke test passed. The real task consumed two bounded Codex attempts: attempt 1 returned without a valid final report after 1,762 seconds; attempt 2 hit the 1,800-second supervisor deadline and its owned process tree was drained. The controller preserved the task/checkpoint and correctly refused to publish unverified work.
- The user-facing progress stream only updated when Codex emitted JSONL. During long Ollama prefill/inference with no emitted event, the dashboard could therefore look frozen even while the supervised process remained alive.
- Fix branch `fix/codex-stall-progress-heartbeat-20261118` adds a 60-second heartbeat to the progress stream and workflow log, distinguishing “waiting for first Codex/Ollama event” from a session that has emitted events. It does not misrepresent a heartbeat as model progress or change the 1,800-second hard deadline.
- Focused heartbeat regressions were added. Exact-head CI and a live Windows Runner execution are required before claiming the fix is verified. This observability fix does not by itself prove the local model can complete the selected engineering task.

## 2026-11-19 — Avoid nested retries on slow local Ollama task streams

- Runs [#44406937550](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44406937550), [#44416480675](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44416480675), and [#44451977452](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44451977452) repeatedly passed the real workspace sandbox smoke, then failed in the production Codex task session. Logs show long task sessions ending without a valid final agent report; one run also emitted Codex session-store errors after the supervisor timeout.
- The production Ollama provider used a 5-minute stream-idle timeout, two stream reconnect retries, and one request retry. These nested retries can consume most or all of the 30-minute Codex supervisor budget when a local model is slow to produce its first stream event. The Codex provider configuration documents this setting as the maximum wait for activity on a streaming response.
- Change task sessions to a 15-minute stream-idle window and disable provider-level request/stream retries. The existing controller-level bounded retry remains responsible for retrying the same durable task/checkpoint. The sandbox smoke profile remains unchanged at 2 minutes with retries disabled; the 30-minute process deadline, Windows sandbox, process ownership, and checkpoint behavior are unchanged.
- Added regression tests proving the task and smoke profiles remain separate. Exact-head CI and a real Windows Runner task are required before claiming this addresses the underlying inference failure.

- Follow-up regression found after PR #782 merge: the new heartbeat persisted Persian text correctly for the dashboard but also printed it directly to the Windows Actions console. On the Runner's active code page this raised `UnicodeEncodeError` during the Codex smoke and aborted the smoke process before any model/tool conclusion. Console heartbeat output is now ASCII-only while persisted dashboard activity remains Persian; added regression tests for both heartbeat states. This fix is included in the still-open PR #783 branch so the stream-profile change is not merged with the console regression.


## 2026-11-21 — Durable task ownership fencing (in progress)

- Root cause: task ownership previously depended on a reusable worker ID and lease expiry; after reclaim, a stale process using the same ID could pass owner-string validation. The task queue also combined storage, lease lifecycle, controls, and shared contracts in one large module.
- Change in branch `fix/durable-task-ownership-fencing-20261121`: split queue contracts/storage/lease/control behind the stable `app.task_manager` facade; add additive learning-schema migration 48 for monotonic `lease_epoch`; increment epoch atomically on claim; require owner+epoch+expiry checks for worker mutations; assign each TaskWorker instance a unique owner token; propagate the epoch through TaskContext and runtime.
- Added regression coverage for same-label reclaim, stale mutation rejection, worker-token uniqueness, and existing restart/retry/control behavior.
- Validation status: exact-head GitHub CI has not yet run. The prior closed PR #747 is not used as proof: its old head had 24 full-suite failures and the real-Docker sandbox job timed out; those failures included unrelated baseline drift and must not be hidden.
- Residual scope: domain-level learning transaction fencing, full UI isolation/failure recovery, and target-host Windows acceptance remain open. No database migration has been run against user data; the migration is only defined in code and is additive.

## 2026-11-21 — Windows broker PR rebased after dashboard merge
- PR #806 was rebased onto the updated `main` after PR #805 added its own engineering-log section at the top of the same file.
- The rebased tree retains both PR #805's dashboard record and this PR's LocalService ACL evidence; the broker source and Windows regression tests are unchanged.
- The PR branch now has `main` as its direct parent so it can be merged without carrying duplicate dashboard changes.


## 2026-11-21 — Learning evidence PR retargeted after dashboard merge
- PR #807 now targets `main` after PR #805 was merged. Its base includes the tested autonomous-dashboard refresh changes; the evidence-preservation patch and its regression tests remain unchanged.
- This commit records the re-targeting so the full validation matrix, including main-target CodeQL, runs against the current PR head.


## 2026-11-21 — Autonomous UI modules rebased onto learning evidence head
- PR #808 now builds directly on PR #807's updated head. The module files and their tests were carried forward unchanged; the engineering log retains both preceding PR records.
- Exact-head validation is being rerun against this ancestry before the stacked PR is promoted.


## 2026-11-21 — Recover missing Codex final report from the completed JSONL turn

- Evidence from failed workflow run [44907149358](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/44907149358): attempt 1 ran for 205.1 seconds; attempt 2 ran for 2,872.6 seconds and received 146 JSONL events. The process exited successfully, but the controller rejected the absent/invalid `--output-last-message` completion marker and exhausted its two-attempt budget. The durable task/checkpoint was retained.
- Root-cause gap in the controller: production `run_codex` consumed the JSONL stream for progress telemetry but discarded completed `agent_message` events; the cycle controller then relied exclusively on the separate report file. Thus a successfully completed JSONL turn had no report-recovery path if that file was missing or empty.
- Fix: retain only the last completed `agent_message` in the current turn, track successful `turn.completed` versus failure events, and recover the report only when the process exits successfully, the turn completed without a failure event, the final message is non-empty, and the `--output-last-message` file is absent or empty. Existing non-empty report files are never overwritten; failed/incomplete turns are never promoted.
- Regression tests cover successful fallback, fail-closed behavior for incomplete/failed/empty turns, and preservation of an existing report. Exact-head CI and a real Windows Runner execution are still required; this patch is not yet accepted as a verified fix.


## 2026-11-21 — Correlated diagnostics for autonomous Workflow dispatch failures

- UIE-02 reproduction: `POST /api/autonomous-engineering/dispatch` converted every `gh workflow run` failure into the same generic HTTP 502 message. The browser therefore could not distinguish a definitive CLI rejection from a timeout where GitHub may already have accepted the request, and there was no correlation identifier for support logs.
- Fix: attach a UUID correlation ID and stable error code to dispatch failures; log only sanitized/truncated CLI stderr on definitive nonzero exit; classify a missing process result as an ambiguous outcome. The UI detail explicitly tells the operator to refresh run history before retrying. Both paths set `X-Retryable: false` to prevent unsafe blind retries.
- Regression tests verify safe redaction, correlation headers, stable error codes, and ambiguous-timeout messaging. Exact-head CI is pending; no dispatch was sent while developing this patch.


### 2026-11-21 — Distinguish GitHub CLI launch failure from dispatch timeout

- Review of PR #817 identified that _run collapsed OSError (the CLI never started) and TimeoutExpired (the request may already have reached GitHub) into the same None result. Treating both as ambiguous incorrectly blocked a safe retry after a definite local launch failure.
- Added an opt-in raise_os_error mode used only by the workflow-dispatch call; all other _run callers retain their existing fail-closed behavior. A launch error now returns a correlated WORKFLOW_DISPATCH_LAUNCH_FAILED response marked retryable, while timeout remains ambiguous and non-retryable.
- Added a regression that simulates the executable disappearing after lookup and asserts the distinct safe response. Exact-head CI remains required.


### CI correction: dispatch test doubles

- Exact-head CI completed 2,466 tests successfully and found one test-only failure: a legacy `_run` fake did not accept the new opt-in `raise_os_error` keyword used only by workflow dispatch. Updated all dispatch-safety fakes in that file to accept the optional keyword; production behavior is unchanged. The full suite must pass again on the new HEAD.


## 2026-11-21 — Uniform structured API errors for Autonomous Engineering

- Extended the API router with a route-level error boundary. HTTP errors, request-validation errors, and unexpected exceptions now return additive `code`, `message`, `correlation_id`, `retryable`, and `safe_details` fields plus matching `X-*` headers while preserving the existing `detail` field for compatibility.
- Validation details expose only field location/message/type and never echo submitted values. Unexpected exceptions are logged with correlation ID and returned as a redacted 500. Existing explicit dispatch headers are preserved.
- Removed raw GitHub CLI stderr from the run-delete error response; only a bounded safe warning (run ID, return code, stderr-present boolean) is logged.
- Added API contract tests for HTTPException compatibility, validation redaction, and unexpected-exception redaction. Exact-head CI is required.


## 2026-11-22 — Codex no-final-message diagnosis and dispatch error boundary

- Reproduced from Windows Runner workflow `44932980718`, job `137009509972`: attempt 1 ran for about 25 minutes and emitted 95 JSONL events; attempt 2 ran for about 6 minutes and emitted 26 events, then the Runner reported `Warning: no last agent message` and wrote an empty `--output-last-message` report. The controller rejected the report because it contained no completion marker and stopped after its bounded two-attempt budget. The task was not discarded or published as verified; no artifact was produced.
- The dashboard's workflow-failure summarizer now recognizes that exact warning and prioritizes a clear diagnosis over the generic retry-budget error. It explicitly tells the operator to preserve the durable task/checkpoint and inspect terminal events before retrying; it does not claim to repair the Codex stream.
- The `/resume` endpoint now distinguishes a definitive local CLI launch failure (correlated, retryable) from an ambiguous dispatch timeout (correlated, non-retryable) and a nonzero CLI result (correlated, non-retryable), preventing an automatic duplicate workflow dispatch. Unmatched 404/405 responses under `/api/autonomous-engineering` now use the same structured error contract; unrelated API routes retain their existing responses.
- Regression tests cover missing final agent message, resume timeout/launch failure, structured unmatched 404/405, and non-Autonomous route isolation. Exact-head CI is pending. No workflow, task, checkpoint, branch, or user data was cancelled or deleted.


### Follow-up hardening — invalid non-empty report handling

- The validator reports `found 0` for both an absent report and a non-empty report with no valid marker. Recovery therefore now preserves an existing report only when it already contains exactly one valid completion marker. Otherwise it may replace that temporary report only when the final JSONL `agent_message` itself contains exactly one valid marker and the Codex turn completed successfully without failure events.
- Regression tests cover invalid non-empty replacement, preservation of an already valid report, and rejection of missing/duplicate markers in the JSONL message.


### 2026-11-21 — Recover from an undecodable temporary Codex report

- Review found that a non-empty report containing invalid UTF-8 was classified as an I/O failure, preventing the already validated successful JSONL final message from repairing it.
- Treat Unicode decoding failure as an invalid temporary report; preserve the existing fail-closed requirements for the final turn and exactly-one completion marker. Filesystem I/O failures still stop recovery.
- Added a regression using invalid UTF-8 bytes and verifying replacement only from a successful final message with one valid marker. Exact-head CI and target-host acceptance remain required.

## 2026-11-22 — Autonomous Engineering UI resilience on current main

- Ported the isolated Autonomous Engineering UI feedback and fault-isolation changes onto the current main baseline after PR #817 and the Codex report-recovery replacement PR #827 were merged.
- Structured API error metadata is consumed by the UI; terminal action feedback remains visible after authoritative status refresh; module-load failures are surfaced without status polling overwriting the warning.
- Added an HTTP integration regression against the real `/api/autonomous-engineering/dispatch` route. It proves the structured response body and `X-Error-Code`, `X-Correlation-ID`, and `X-Retryable` headers are produced by the backend route class now present on main, rather than only mocked in the browser test.
- Browser coverage retains RTL, keyboard, responsive layout, module fault isolation, and pause/resume feedback checks.
- Codex review could not complete because the GitHub review quota was exhausted. Manual review and exact-head CI remain required; no task or checkpoint state is modified.


### 2026-11-22 — Windows repository-lock owner metadata

- Exact-head #834 browser E2E، CodeQL، Analyze، pip-audit و bootstrapهای سه سیستم‌عامل را گذراند؛ Linux test suite سه failure و Windows storage regressions دو failure داشتند.
- علت محصولی Windows: parent byte صفر فایل repository lock را با msvcrt قفل می‌کرد و child برای اعتبارسنجی مالک همان byte را می‌خواند؛ Windows خواندن byte قفل‌شده را با PermissionError رد کرد.
- owner JSON به محدودهٔ بعد از byte صفر منتقل شد؛ byte صفر همچنان primitive مشترک قفل Python/C# باقی می‌ماند.
- دو failure لینوکس مربوط به تست‌ها بود: patch نشدن execution_state_directory در ماژول lock برای تست cleanup و assertion متنی قدیمی دربارهٔ compatibility facade checkpoint lock؛ هر دو تست اصلاح شدند.
- تغییرات در branch جایگزین fix/autonomous-engineering-first-module-validation-20261122 آماده شده‌اند. هنوز CI دقیق روی branch جدید اجرا نشده و merge ممنوع است تا CI کامل و پذیرش Windows target انجام شود.

### Cross-model Ollama legacy Codex alias cleanup (2026-11-23)

- Replaced the selected-base-only PowerShell cleanup with `scripts/ollama_legacy_cleanup.py`, which audits numeric Codex context aliases across every installed model family.
- A candidate must match the reserved `<base>-codex-ctxN` name shape and Ollama `/api/show` must independently declare the same positive `num_ctx=N`. Base models, stable `-codex-ctx` aliases, `-codex-64k` aliases, unverified tags, and aliases currently loaded by `/api/ps` are preserved.
- Uses the documented Ollama `DELETE /api/delete` method and verifies each deletion by re-reading `/api/tags`; a tag still present after bounded verification fails the preflight.
- Added an audit-only mode and tests with multiple model families, including Qwen legacy aliases, loaded-model preservation, marker mismatches, and post-delete verification.
- This changes cleanup behavior only on a normal verified preflight; `-VerifyOnly` never deletes models. No user-host model was removed during this change. Exact-head CI and target-host audit remain required.

## 2026-11-24 — serialize Cancel and fail closed on ambiguous targets

- Cancel now shares the dispatch/resume lock, preventing a run-list inspection from racing a concurrent workflow submission.
- Target selection prefers exactly one in-progress Codex job. Multiple in-progress Codex jobs or multiple queued Codex candidates fail closed; when no Codex job is identifiable, fallback is allowed only if exactly one workflow is active. Ambiguous active sets are never resolved by choosing the newest run.
- Added tests for multiple active/queued Codex candidates, ambiguous workflow fallback, the single-run fallback, and lock contention. Exact-head CI and Windows target-host acceptance remain pending.

### Autonomous Engineering backend, retry and dashboard hardening (2026-11-24)

- Replaced gh workflow run --field with --raw-field for manual_task, correlation_id and the one-shot resume_once input. This prevents @path file expansion and preserves literal string values.
- Routed /dispatch and /resume through one admission path. Resume rechecks readiness, Pause, active runs, pending work and checkpoint integrity; if a run is already active it clears Pause without dispatching a duplicate. Otherwise it clears Pause immediately before the one-shot dispatch so the workflow's post-concurrency live gate sees the resumed state. Definite launch/rejection failures attempt to restore Pause=true; ambiguous dispatch outcomes keep Pause=false because GitHub may have accepted the run and require run-history reconciliation.
- Moved the persistent cross-worker grace window into the protected State Broker. The two-phase acquire/complete reservation is serialized under the broker durable-state lock, uses a 120-second lease, treats abandoned leases conservatively, and commits a 30-second post-acceptance grace. Both POSIX and Windows broker transports validate the exact request schema; the application does not access protected Windows state files directly.
- Changed /cancel to require the run_id from the UI snapshot, fetch that exact run directly, verify its workflow path and active state, inspect the Codex job for in-progress runs, and cancel only the same canonical ID.
- Limited _workflow_runs diagnostic reads to failed runs on the current result page. _verified_workflow_run now performs one workflow-scoped GET for the selected ID instead of refetching the full run list.
- Cleanup responses expose only logical filenames, not absolute user paths. Workflow and Codex diagnostic sanitizers redact Bearer, Basic, GitHub tokens, sk- API keys, JWTs and named secrets.
- On Windows, cleanup delegates admission to the protected broker, which checks repository ownership, active progress, durable state and checkpoint blockers while holding its own locks. The dashboard no longer relies on an unlocked GitHub preflight. POSIX retains its active-run recheck inside the repository execution lock.
- Codex stdout/stderr are captured and redacted, persisted failure details are included in the next same-task retry prompt, and report-only repair is capped at 600 seconds. Typed report failures distinguish no final agent message, missing terminal marker, and marker not on the final non-empty line. A missing final agent message is recorded with terminal-turn/event metadata and stops blind retries while preserving the checkpoint.
- Completion markers are accepted only as an exact plain-text final non-empty line. A marker quoted in a bullet or followed by prose is not accepted.
- UI changes separate sticky action feedback from polled service status, fix the refresh click callback, preserve keyed run/log panel DOM across polls, keep Cancel/Pause/Resume available after transient poll failures, cancel by snapshot run ID, and correct retryable semantics, cleanup partial-failure styling, invalid dates, interval fallback, response-body timeout handling and the Windows provisioning command path.
- Added broker contract and service tests, dispatch reservation/grace tests, resume/cancel regressions, retry classification and report-marker tests, and UI contract assertions. Exact-head Linux/Windows CI, browser E2E, C# Broker compilation/integration, and target-host operational acceptance remain required; no result is claimed before those runs complete.

## 2026-11-25 — integrated startup readiness and Broker portability

- Startup performs read-only Broker and Ollama readiness checks; it does not request UAC, install/repair a service, start Ollama, or pull a model.
- The dashboard exposes explicit Broker setup and refreshes readiness after the operation. Runner provisioning remains a separate privileged operation and is not required to install/use the local Broker.
- The Windows Broker package is built and SHA-256 verified in CI; the target host no longer compiles C# or requires a local compiler.
- PowerShell host selection is capability-based; the elevated child owns the machine mutex, abandoned setup is fail-closed, and ACL changes are transactional with rollback.
- Ollama/model readiness is checked per capability. Missing models are not silently downloaded or substituted.
- GitHub workflow dispatch uses --raw-field for task and correlation input; literal @path text remains data.
- Final acceptance still requires exact-head CI on the combined branch and live Windows target-host verification.

## 2026-11-25 — harden read-only Variables permission verification

- GitHub may return HTTP 404 both for an absent repository variable and for a token that cannot access the variable endpoint. Repository metadata access alone does not prove the fine-grained token has Variables: read.
- The live workflow gate, cycle controller, and recovery coordinator now verify the repository Variables collection endpoint before treating a named-variable 404 as an unset value. The collection response must have a valid non-negative total_count and a variables array.
- This verification is read-only and only runs on the missing-variable path; the dedicated fine-grained credential is never used for Actions, PR, or repository mutations.
- Invalid, inaccessible, malformed, or revoked read permission fails closed; no task or recovery dispatch is accepted.


## 2026-11-25 — یکپارچه‌سازی ماژول مهندسی و CI دقیق

- شاخهٔ integration: `fix/autonomous-engineering-backend-ui-hardening-20261124-rebased`؛ head کد `583f482af18b2921225ce91ae1d3ebdc5d765aec`؛ مبنای `main` برابر `8b7c20c50ef4fd9346e924d212a35f36ff646515` است. مقایسهٔ زندهٔ GitHub وضعیت `ahead` با `behind=0` و 69 فایل تغییرکرده را نشان می‌دهد.
- PR اصلی: [#872](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/872)، همچنان Draft و باز؛ هیچ merge انجام نشده است.
- چهار workflow روی exact head موفق‌اند:
  - Tests شامل Linux/Windows، Windows storage/Broker integration و managed Python bootstrap: [run 45595886385](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/45595886385).
  - Browser E2E: [run 45595886850](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/45595886850).
  - CodeQL: [run 45595886382](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/45595886382).
  - Dependency audit: [run 45595886307](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/45595886307).
- در Windows storage job، build/attestation بستهٔ Broker، LocalService و Named Pipe، ACL، PowerShell Desktop/Core، identity portability، checkpoint/recovery، process lock و SQLite restore موفق شدند.
- اصلاحات اصلی: `--raw-field` برای workflow inputs؛ durable cross-process dispatch admission؛ Resume یک‌باره با live Pause/Mode gate؛ exact-run Cancel؛ Broker setup صریح و startup فقط‌خواندنی؛ Broker package قابل‌راستی‌آزمایی؛ Codex report/retry diagnostics؛ UI state/polling hardening.
- بررسی فقط GitHub/کد/CI بوده است. هیچ task، checkpoint، Runner، service، ACL، secret، repository variable یا مدل Ollama روی میزبان مالک تغییر نکرده و workflow اجرای واقعی Codex dispatch نشده است.
- گیت‌های target-host همچنان بازند: اجرای UI روی Windows واقعی با حساب non-admin، UAC/Broker/Runner واقعی، Ollama/Codex واقعی، task غیرمخرب تا PR، Pause/Resume/Cancel، crash/restart و checkpoint preservation؛ همچنین scope توکن Variables: read و پذیرش دستی accessibility/مالک.
- نتیجه: Gateهای repository CI و Browser E2E روی این SHA موفق‌اند؛ ماژول هنوز به‌عنوان operationally accepted یا ready-to-merge اعلام نمی‌شود. PR تا تکمیل گیت‌های میزبان Draft می‌ماند.


## 2026-11-25 — رفع تکرار بارگذاری PowerShell Security

- Root cause: دو مسیر مستقل (scripts/AutonomousWindowsIdentity.psm1 و probe در app/windows_powershell.py) ماژول Microsoft.PowerShell.Security را بدون بررسی وضعیت بارگذاری قبلی Import می‌کردند. در PowerShell 5.1، بارگذاری مجدد type data می‌تواند با خطای duplicate member در System.Security.AccessControl.ObjectSecurity متوقف شود.
- اصلاح: هر دو مسیر ابتدا Get-Module را بررسی می‌کنند؛ فقط در صورت نبود ماژول آن را از $PSHOME\Modules import می‌کنند. مسیر ماژول بارگذاری‌شده باید متعلق به همان PowerShell host باشد؛ مسیر PSModulePath پس از import در finally بازیابی می‌شود. دستورات Get-Acl و Set-Acl نیز صریحاً بررسی می‌شوند.
- Regression: تست Windows PowerShell 5.1 با PSModulePath آلوده به مسیر PowerShell 7، ماژول identity را دو بار با -Force import می‌کند و مسیر ماژول Security و بازیابی PSModulePath را بررسی می‌کند. تست discovery نیز وجود guard جلوگیری از import تکراری و کنترل مسیر host را assert می‌کند.
- Code head تحت اعتبارسنجی: abb2e7b8007e173b8c4116919e5051c36bf5c25b. در زمان ثبت، Tests و Browser E2E و Dependency audit در صف بودند و CodeQL لغو شده بود؛ بنابراین هیچ نتیجهٔ موفقی برای این head ادعا نمی‌شود.
- پذیرش Windows واقعی هنوز باز است: CI نمی‌تواند وضعیت module/type data و runspace موجود روی میزبان مالک را کامل بازتولید کند. تا اجرای تست روی همان میزبان و مشاهدهٔ Broker health، این مشکل operationally closed محسوب نمی‌شود.

- تست دوم Windows اکنون سناریوی مهم‌تر را نیز پوشش می‌دهد: Security module ابتدا از مسیر خود PowerShell 5.1 بارگذاری می‌شود، سپس PSModulePath آلوده به مسیر PowerShell 7 بازمی‌گردد و identity module باید بدون re-import و بدون خطای duplicate TypeData بارگذاری شود.


## 2026-11-25 — بازیابی مدل گفتگو پس از حذف Codex context موقت

- ریشهٔ دوم مشکل مدل: tag موقت Codex می‌توانست در `chat_ollama_model` باقی بماند؛ چون بعد از task حذف می‌شود، اجرای بعدی به مدل ناموجود اشاره می‌کرد.
- `db.init_databases` اکنون مقدار ذخیره‌شدهٔ chat را می‌خواند و فقط suffix رزروشدهٔ Codex را به base tag تبدیل می‌کند؛ این کار برای پروفایل موجود و default واردشده از environment نیز انجام می‌شود. مدل‌های عادی کاربر و کلید legacy عمومی تغییر نمی‌کنند.
- Startup preflight نیز اگر base model نصب باشد، این وضعیت را recoverable تشخیص می‌دهد و هشدار unavailable/pull تولید نمی‌کند؛ اگر base نصب نباشد، قابلیت chat unavailable گزارش می‌شود و pull خودکار اجرا نمی‌شود.
- Regression در `tests/test_db_schema.py`، `tests/test_core.py` و `tests/test_startup_model_preflight.py` اضافه/به‌روزرسانی شده است.
- Code head: `d1514c636365ee807775aed101a07d9b1e983bd5`; documentation head after integration snapshot: `ee58b9ea37ff732bd174f1ea2f813ad1ca30b95c`. Exact-head CI is pending; target-host acceptance remains open.


## 2026-11-26 — تصمیم وضعیت PR #872 و ممیزی معماری Backend

- وضعیت زندهٔ GitHub بررسی شد: PR #872 تنها PR باز مخزن است؛ Draft و unmerged باقی مانده و head فعلی آن `18bcba48e843a5920e27c33f51f4bf98ec1728aa` است.
- چهار workflow روی همین SHA موفق‌اند: Tests `45759899919`، Browser E2E `45759899887`، CodeQL `45759899837` و dependency audit `45759899799`.
- تصمیم: PR #872 به‌عنوان PR یکپارچه‌سازی حفظ می‌شود؛ نه merge و نه cancel. God Module در Backend و پذیرش Windows واقعی دو گیت مسدودکننده‌اند.
- `app/autonomous_engineering.py` هنوز ۱۶۲۶ خط و چندمسئولیتی است. تست موجود `tests/test_autonomous_engineering_module_boundaries.py` عمدتاً UI JavaScript را بررسی می‌کند و برای اثبات مرزهای Python کافی نیست.
- شاخهٔ مستقل `fix/autonomous-engineering-modular-boundaries-20261126` از SHA دقیق PR ایجاد شد. برنامهٔ مرزبندی و حل تعارض دو master prompt در `docs/AUTONOMOUS_ENGINEERING_MODULARIZATION_PLAN_2026-11-26.fa.md` ثبت شده است.
- این مرحله فقط audit و مستندسازی بود؛ هیچ task/checkpoint، Runner، Broker، service، ACL، secret، repository variable، دیتابیس کاربر، مدل یا state میزبان تغییر نکرد.
- وضعیت operationally fixed یا ready-to-merge اعلام نمی‌شود تا refactor و architecture fitness tests، CI دقیق head نهایی و پذیرش واقعی Windows موفق شوند.

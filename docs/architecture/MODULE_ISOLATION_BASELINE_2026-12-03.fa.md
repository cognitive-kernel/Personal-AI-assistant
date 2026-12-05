# خط مبنای ممیزی استقلال ماژول‌ها — ۲۰۲۶-۱۲-۰۳

- شاخه: `refactor/independent-module-layout`
- SHA ممیزی‌شده: `193aa8e4d831ec29b5a917665c2412b88c74b6ce`
- منبع: artifact با نام `module-isolation-audit` از workflow ممیزی همین SHA.
- ابزار بازتولید: `python scripts/module_migration/audit.py --output artifacts/module-isolation-audit.json`

## نتیجهٔ ممیزی در SHA مبنا

| شاخص | نتیجه |
|---|---:|
| فایل‌های tracked در inventory | ۱٬۳۴۱ |
| فایل‌های واردشده به تحلیل محتوایی audit | ۱٬۰۶۳ |
| فایل‌های بی‌مالک در inventory | ۰ |
| خطاهای manifest مالکیت | ۰ |
| فایل‌های متعلق به ماژول خارج از پوشهٔ مالک | ۵۲ |
| فایل‌های Legacy در Host که audit به ماژول نسبت داده | ۵ |
| یال‌های کاندید import بین ماژول‌ها در تعریف فعلی audit | ۰ |
| نقض مرز import ماژول‌ها | ۰ |
| یال‌های Host composition | ۱۷۹ |
| محل‌های dynamic import شناسایی‌شده | ۲۹ |
| محل‌های حساس به مسیر فایل | ۴۶۹ |
| خطاهای parse | ۰ |
| فایل‌های UI ماژول‌ها | ۲۱ |
| نقض مرز UI | ۰ |
| خطاهای قرارداد دیتابیس | ۰ |

**تفسیر:** صفر بودن فایل‌های بی‌مالک یا نقض import به معنی استقلال کامل نیست. ۵۲ فایل ماژول‌مالک هنوز بیرون پوشهٔ مالک‌اند و ۵ فایل Legacy در Host باقی است. همچنین «۰ یال کاندید» فقط نتیجهٔ طبقه‌بندی فعلی اسکریپت audit است و جایگزین بررسی فراخوانی‌های runtime، subprocess، filesystem و قراردادهای داده نیست. عددهای ۱۶۲، ۶۱ و ۳۳۸ در درخواست اولیه با این ممیزی SHA فعلی تأیید نشدند و نباید به‌عنوان baseline جاری استفاده شوند.

## فهرست کامل ۵۲ فایل خارج از پوشهٔ مالک

### Learning — ۵ فایل

- `app/browser_learning.py`
- `app/curriculum_evolution.py`
- `app/learning_candidate_channels.py`
- `app/learning_candidates.py`
- `app/learning_knowledge_graph.py`

### Autonomous Engineering — ۴۷ فایل

- `scripts/AutonomousOllamaRuntime.psm1`
- `scripts/AutonomousStateBroker.psm1`
- `scripts/AutonomousStateBrokerInstall.psm1`
- `scripts/AutonomousStateBrokerService.cs`
- `scripts/AutonomousStateBrokerService.csproj`
- `scripts/AutonomousStateBrokerSetupLock.psm1`
- `scripts/AutonomousWindowsIdentity.psm1`
- `scripts/AutonomousWindowsPaths.psm1`
- `scripts/autonomous_engineering_admission.py`
- `scripts/autonomous_engineering_checkpoint.py`
- `scripts/autonomous_engineering_checkpoint_contract.py`
- `scripts/autonomous_engineering_checkpoint_lock.py`
- `scripts/autonomous_engineering_checkpoint_process.py`
- `scripts/autonomous_engineering_clear_queue.py`
- `scripts/autonomous_engineering_codex_config.py`
- `scripts/autonomous_engineering_codex_diagnostics.py`
- `scripts/autonomous_engineering_codex_runner.py`
- `scripts/autonomous_engineering_command_runner.py`
- `scripts/autonomous_engineering_cycle.py`
- `scripts/autonomous_engineering_cycle_checkpoints.py`
- `scripts/autonomous_engineering_cycle_workspace.py`
- `scripts/autonomous_engineering_execution_lock.py`
- `scripts/autonomous_engineering_file_lock.py`
- `scripts/autonomous_engineering_github.py`
- `scripts/autonomous_engineering_pending_pr_recovery.py`
- `scripts/autonomous_engineering_pending_pr_state.py`
- `scripts/autonomous_engineering_pending_task.py`
- `scripts/autonomous_engineering_pending_task_state.py`
- `scripts/autonomous_engineering_prerequisites.py`
- `scripts/autonomous_engineering_process_group.py`
- `scripts/autonomous_engineering_process_job.py`
- `scripts/autonomous_engineering_progress.py`
- `scripts/autonomous_engineering_pull_requests.py`
- `scripts/autonomous_engineering_recovery.py`
- `scripts/autonomous_engineering_recovery_policy.py`
- `scripts/autonomous_engineering_retry_policy.py`
- `scripts/autonomous_engineering_state_lock.py`
- `scripts/autonomous_engineering_state_paths.py`
- `scripts/autonomous_pending_task_lifecycle.py`
- `scripts/autonomous_state_broker_service_posix.py`
- `scripts/engineering_runner_python.json`
- `scripts/ensure_autonomous_state_broker.ps1`
- `scripts/ensure_autonomous_state_broker_posix.py`
- `scripts/provision_autonomous_runner.ps1`
- `scripts/test_autonomous_state_broker.ps1`
- `scripts/test_autonomous_state_broker_service.ps1`
- `scripts/test_autonomous_windows_crash_recovery_host.ps1`

## وضعیت manifest ماژول‌ها در SHA مبنا

تمام ۱۷ ماژول فعلی دارای `standalone = false` هستند و در این مرحله هیچ‌کدام مستقل اعلام نمی‌شوند:

`ai_learning`, `autonomous_engineering`, `chat`, `cloud_quota`, `cloud_resources`, `experience`, `knowledge`, `learning`, `llm_runtime`, `platform_adapters`, `programming`, `quality`, `research`, `sandbox`, `self_improvement`, `storage`, `task_runtime`.

## گام بعدی

۱. بررسی مصرف‌کننده‌ها و وابستگی‌های runtime برای ۵۲ فایل بالا؛
۲. انتقال عمودی Learning و Autonomous Engineering با اصلاح تمام entrypointها، workflowها، مسیرها و package data؛
۳. تکمیل قراردادهای API/CLI و migration داده؛
۴. اجرای تست مستقل و نصب در پروژهٔ خالی برای هر ماژول؛
۵. تکرار ممیزی روی SHA جدید و مقایسهٔ قابل‌بازتولید.

این گزارش صرفاً baseline است؛ هیچ انتقال یا تست استقلالی در آن ادعا نشده است.

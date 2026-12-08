[object Object]

### 2026-12-08 — Cloud Quota / PR #920

- وضعیت: `ISOLATED_LINUX_WINDOWS_PASS / HOST_INTEGRATION_REVIEW_PENDING`.
- شاخه: `module/cloud-quota-independence`؛ base: `refactor/independent-module-layout`.
- آخرین commit ثبت‌شده: `bdfbc9943cb12e474525f3f8064800f5fb52d667`.
- Distribution: `portable-cloud-quota-module`؛ import: `cloud_quota`؛ server command: `portable-cloud-quota`.
- تغییرات: حذف FastAPI/Pydantic از mandatory runtime؛ تعریف HTTP/server/test extras؛ تکمیل package-dir mapping؛ اصلاح Host-only test imports؛ AST boundary test؛ core/http/server clean-install tests؛ private schema v2 validation.
- شواهد: [Cloud Quota Standalone run #48124157002](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124157002)؛ Linux **63 passed** و Windows **63 passed**؛ core clean-install smoke test در هر دو موفق.
- Independent Module Tests: job `cloud_quota (isolated)` موفق در [run #48124165253](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124165253).
- Dependency Audit موفق در [run #48124165025](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48124165025).
- شکست job جداگانه Legacy schema registry مربوط به Learning migration fingerprint و ownership جدول Self Improvement است؛ به‌عنوان نقص Cloud Quota ثبت نمی‌شود.
- موارد باز: بازبینی Host consumerها و legacy Cloud Resources migration؛ رفتار CLI در حالت active/unavailable؛ loopback/token security؛ full-project integration؛ local Windows validation و بازبینی نهایی PR.
- مستندات: [گزارش تکمیل Cloud Quota](CLOUD_QUOTA_MODULE_COMPLETION.md).
- تصمیم: `standalone=false` باقی می‌ماند. PR #920 باز و draft است؛ merge به `main` انجام نشده.

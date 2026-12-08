[object Object]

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

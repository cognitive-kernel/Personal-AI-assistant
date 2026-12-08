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

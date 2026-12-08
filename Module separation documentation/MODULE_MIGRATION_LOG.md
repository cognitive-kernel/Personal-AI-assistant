# گزارش مهاجرت ماژول‌ها

## 2026-12-08 — Quality

- وضعیت: `IN_PROGRESS / QUALITY_TESTS_PASS / GLOBAL_GATE_BLOCKED`
- شاخه: `module/quality-independence`
- مبنا: `refactor/independent-module-layout` در SHA `c742432f2dc1d281ac0b9c928832330f3d77394f`
- هدف: تکمیل بسته‌بندی و ارتباط بیرونی مستقل ماژول Quality، بدون تغییر ماژول‌های دیگر.
- تغییرات: افزودن HTTP/JSON adapters و قراردادهای `quality.answer.v1`، `quality.audit.v1` و `quality.models.v1`؛ افزودن CLI مستقل `quality-evaluate`؛ ثبت CLI و adapters در بسته؛ تقویت تست‌های مرز معماری، HTTP contract و نصب ایزوله؛ مستندسازی.
- تست اجراشده در این مرحله: تست‌ها به مخزن commit شده‌اند؛ job مستقل Quality: ۵۲ تست موفق؛ Dependency Audit موفق. Workflow کلی شکست خورد چون job جداگانه Legacy schema registry Host orchestration در دو تست خارج از محدوده Quality شکست خورد.
- تصمیم standalone: مقدار `false` حفظ شد تا CI، Windows clean install و مسیر legacy بررسی شوند.
- موارد باز: Windows clean install و بررسی wheel/package-data؛ تعیین تکلیف `scripts/run_answer_quality_eval.py` که هنوز Host/Chat/Ollama را import می‌کند؛ سپس بازبینی نهایی manifest.
- گام بعدی: بازبینی patch و اجرای CI از طریق PR به شاخه فعال #905.

- نکته تکمیلی: Full-project acceptance اجرا نشد؛ standalone gate برای ۱۷ ماژول هنوز بسته است. مسیر legacy runner همچنان blocker مستقل Quality است.

# گزارش مهاجرت ماژول‌ها

## 2026-12-08 — Quality

- وضعیت: `IN_PROGRESS / CI_PENDING`
- شاخه: `module/quality-independence`
- مبنا: `refactor/independent-module-layout` در SHA `c742432f2dc1d281ac0b9c928832330f3d77394f`
- هدف: تکمیل بسته‌بندی و ارتباط بیرونی مستقل ماژول Quality، بدون تغییر ماژول‌های دیگر.
- تغییرات: افزودن HTTP/JSON adapters و قراردادهای `quality.answer.v1`، `quality.audit.v1` و `quality.models.v1`؛ افزودن CLI مستقل `quality-evaluate`؛ ثبت CLI و adapters در بسته؛ تقویت تست‌های مرز معماری، HTTP contract و نصب ایزوله؛ مستندسازی.
- تست اجراشده در این مرحله: تست‌ها به مخزن commit شده‌اند؛ هنوز نتیجه اجرای CI روی HEAD جدید در دسترس نیست. هیچ تستی به‌عنوان موفق گزارش نمی‌شود.
- تصمیم standalone: مقدار `false` حفظ شد تا CI، Windows clean install و مسیر legacy بررسی شوند.
- موارد باز: اجرای کامل تست Quality روی HEAD جدید؛ بررسی wheel و package-data در Windows؛ تعیین تکلیف `scripts/run_answer_quality_eval.py` که هنوز Host/Chat/Ollama را import می‌کند؛ سپس بازبینی نهایی manifest.
- گام بعدی: بازبینی patch و اجرای CI از طریق PR به شاخه فعال #905.

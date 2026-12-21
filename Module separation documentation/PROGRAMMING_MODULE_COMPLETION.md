# گزارش تکمیل استقلال ماژول Programming

## وضعیت نهایی

- مسیر: app/modules/programming
- Distribution: portable-programming-assistance
- Import package: programming
- API: نسخه ۱، loopback-only
- Database: SQLite خصوصی، schema version 1
- Manifest: standalone = true
- PR: #1083

## مسئولیت‌های مستقل

- اعتبارسنجی bounded untrusted instructions و context.
- orchestration کمک برنامه‌نویسی از طریق LLM Runtime HTTP contract نسخه ۱.
- Task Runtime HTTP client برای queue، lease و checkpoint.
- optional Learning HTTP context با integrity validation و fallback.
- CLI stdin/stdout JSON و API versioned.
- ذخیره metadata redacted در دیتابیس خصوصی؛ prompt و پاسخ خام ذخیره نمی‌شوند.
- ماژول هیچ کد تولیدشده‌ای را اجرا نمی‌کند؛ code execution خارج از scope آن است و در صورت نیاز باید از Sandbox مستقل استفاده شود.

## پذیرش PR #1083

- clean-install، تست‌های مالکیتی و core smoke بدون Host روی Linux و Windows موفق.
- Host task handler، route registration و LLM Runtime HTTP active contract موفق.
- Task Runtime و optional Learning HTTP contracts در تست‌های ماژول موفق.
- Module Isolation Audit، Independent Module Tests، Dependency Audit و CodeQL باید روی SHA نهایی PR سبز باشند.
- Full Test Suite اجرا نمی‌شود تا ۱۷ ماژول مستقل و در main ادغام شوند.

## موارد باقی‌مانده خارج از این ماژول

- full-project integration و Full Test Suite در نقطه کنترل نهایی.
- استقلال ۹ ماژول دیگر.

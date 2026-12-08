# گزارش تفکیک و استقلال ماژول Storage

## وضعیت

- Module: `app/modules/storage`
- Branch: `module/storage-independence`
- Base: `refactor/independent-module-layout`
- Distribution: `portable-storage-primitives`
- Python import: `storage`
- CLI: `portable-storage` (در extra اختیاری `server`)
- وضعیت پذیرش: `IN_PROGRESS`
- `standalone = false` تا عبور از تمام دروازه‌های پذیرش

## مرز معماری

- هسته Storage فقط از Python standard library استفاده می‌کند.
- FastAPI، Pydantic و Uvicorn فقط برای API/server و در extra اختیاری `server` تعریف شده‌اند.
- Storage هیچ importی از Host یا ماژول‌های sibling ندارد؛ این مرز با تست AST کنترل می‌شود.
- دیتابیس کاتالوگ متعلق به Storage از `STORAGE_DB_PATH` استفاده می‌کند.
- مسیر دیتابیس‌های سایر قابلیت‌ها به‌صورت صریح از طریق متغیرهای محیطی به backup adapter داده می‌شود؛ Storage مالک connection یا schema آن پایگاه‌ها نیست.
- API مستقل، filesystem/database-path/restore/loopback-auth adapters خود را داخل ماژول می‌سازد و فقط روی loopback اجرا می‌شود.
- API factory سطح پایین همچنان portهای موردنیاز را دریافت می‌کند تا Host بتواند بدون import پیاده‌سازی داخلی آن را embed کند.
- قرارداد backup نسخه ۳ چهار store را شامل می‌شود: settings، learning، cloud_resources و task_runtime. فرمت‌های قدیمی v1 و v2 فقط برای restore سازگار باقی مانده‌اند.
- scheduler فقط manifest نسخه ۳ با چهار role دقیق و metadata معتبر را موفق اعلام می‌کند.

## تغییرات انجام‌شده

- همسان‌سازی نام distribution در `pyproject.toml` و `module.toml`.
- حذف dependency اجباری OpenTelemetry که در کد اجرایی Storage مصرف نمی‌شد.
- نگه‌داشتن فقط test-client در `requirements.txt`؛ HTTP/server dependencies در extras اختیاری هستند.
- افزودن AST architecture-boundary test برای منع import از Host و ماژول‌های دیگر.
- اصلاح scheduler برای الزام manifest نسخه ۳ و چهار store کامل.
- افزودن regression tests برای manifest کامل، ناقص، قدیمی و malformed.
- افزودن clean-copy CI اختصاصی Linux و Windows که فقط پوشه Storage را خارج از checkout نصب و تست می‌کند.
- افزودن core smoke test با نصب `--no-deps` و Python `-I -S` برای اثبات نبود dependency اختیاری و نبود import از `app`.
- به‌روزرسانی Host scheduler regression fixtures برای قرارداد backup v3.

## شواهد تست

- Linux isolated job: **31 passed**.
- Linux core clean-install smoke test: **passed**.
- Windows isolated job: **31 passed**.
- Windows core clean-install smoke test: **passed**.
- Independent Module Tests: ماژول `storage (isolated)` موفق، **31 passed**.
- اجرای dedicated workflow روی commit `49b80c64f27dfac9654d40464a840895c67e7a8b`: [run #48112964479](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/runs/48112964479) — هر دو job موفق.
- Full-project integration suite و local Windows validation هنوز به‌عنوان gateهای جداگانه بررسی نشده‌اند.

CI: [Storage Standalone workflow](https://github.com/cognitive-kernel/Personal-AI-assistant/actions/workflows/storage-standalone.yml)

## موارد باقی‌مانده

- [ ] بازبینی کامل diff و dependency/contract map
- [ ] بررسی consumerهای فعلی Storage و سازگاری backward-compatible
- [ ] اجرای integration tests مرتبط با backup/restore و migration
- [ ] اجرای full-project integration suite در شاخه integration
- [ ] اعتبارسنجی محلی Windows
- [ ] ثبت وضعیت نهایی در master checklist و migration log
- [ ] فقط پس از اثبات تمام معیارها، تصمیم درباره تغییر `standalone` به `true`

## محدودیت ادعا

موفقیت تست‌های مستقل، به‌تنهایی به معنی پذیرش نهایی Storage یا موفقیت کل پروژه نیست. تا پایان موارد بالا، این ماژول مستقلِ در حال اعتبارسنجی محسوب می‌شود، نه ماژول نهایی پذیرفته‌شده.

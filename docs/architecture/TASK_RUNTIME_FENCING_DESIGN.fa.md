# طرح جداسازی دیتابیس Task Runtime و حفظ Fencing

## وضعیت اجرایی در شاخهٔ مهاجرت

- [x] schema مستقل queue و event history با migration/checksum اختصاصی در `app/modules/task_runtime/migrations.py` پیاده‌سازی شده است.
- [x] repositoryهای queue، lease، fencing epoch، checkpoint، completion، retry و controls به دیتابیس خصوصی Task Runtime منتقل شده‌اند.
- [x] worker قابل‌حمل با handler registry تزریقی و usage-capture port در بسته قرار گرفته است.
- [x] قفل cross-process در POSIX و Windows و `mutation_guard` با اعتبارسنجی owner/expiry/epoch/type/payload پیاده‌سازی شده‌اند.
- [x] importer یک‌بارهٔ read-only و idempotent برای taskها و eventها ایجاد شده است؛ دادهٔ منبع حذف یا تغییر نمی‌کند.
- [x] Host queue facade، worker و route adapter به API و دیتابیس خصوصی Task Runtime متصل‌اند؛ Host فقط handler registry و usage telemetry را تزریق می‌کند.
- [x] Host `TaskContext` اکنون از mutation guard و دیتابیس خصوصی Task Runtime استفاده می‌کند و دیگر برای fencing به Learning DB متصل نیست.
- [x] benchmark صف به `app/modules/task_runtime/scripts/benchmark.py` منتقل شد؛ entrypoint قدیمی فقط compatibility wrapper است.
- [x] تمام کد اجرایی داخل بسته از Host و ماژول‌های دیگر مستقل است؛ ممیزی مرزها نقض مستقیمی در `app/modules/**` گزارش نمی‌کند.
- [x] تست نصب مستقل، تست‌های دیتابیس خصوصی، worker، mutation guard و benchmark فقط با وابستگی‌های اعلام‌شدهٔ خود بسته اجرا می‌شوند.
- [x] `standalone=true` برای بسته ثبت شد؛ Host فقط composition و handler/telemetry ports را فراهم می‌کند.
- [ ] تست crash/restart واقعی روی سیستم‌عامل‌های پشتیبانی‌شده همچنان برای پذیرش عملیاتی لازم است.
- [ ] importer اختیاری فقط در صورت وجود DB قدیمی واقعی اجرا می‌شود؛ در پروژهٔ بدون دادهٔ کاربر، نیازی به انتقال دادهٔ ساختگی یا اجرای importer در CI نیست.


## هدف

انتقال مالکیت کامل صف، رویدادها، lease و epoch به دیتابیس مستقل Task Runtime، بدون استفاده از ATTACH، foreign key بین فایل‌های SQLite یا transaction مشترک با دیتابیس ماژول‌های دامنه.

این سند قرارداد انتقال صف و حذف وابستگی Task Runtime به Learning DB را تعریف می‌کند. مسیرهای Host قدیمی اکنون facade/adapter هستند؛ هر writer واقعی باید از API عمومی و mutation guard خصوصی استفاده کند. ابزارهای state broker مربوط به Autonomous Engineering که فایل‌های checkpoint/owner را مدیریت می‌کنند، جزو Task Runtime queue نیستند و باید در inventory همان ماژول بررسی شوند.

## مالکیت داده

- Task Runtime: task queue، task events، owner، lease expiry، fencing epoch، retry/schedule metadata و checkpointهای متعلق به اجرای task.
- هر ماژول دامنه: فقط داده و transactionهای دیتابیس خودش.
- شناسه‌های task در دیتابیس دامنه صرفاً شناسه خارجی‌اند؛ هیچ FK یا join بین دیتابیس‌ها وجود ندارد.
- Host فقط Task Runtime را به writerهای دامنه از طریق port تزریق می‌کند؛ ماژول‌ها نباید Task Runtime یا ماژول دیگری را import کنند.

## قرارداد mutation guard

API موردنظر برای هر writer:

```python
with task_context.mutation_guard() as assert_current:
    with domain_database.connection() as conn:
        perform_domain_mutation(conn)
        assert_current()
```

قواعد الزامی:

1. mutation_guard ابتدا قفل cross-process مشترک Task Runtime را می‌گیرد.
2. در حالی که قفل نگه داشته شده، owner، task type، payload digest، fencing epoch و expiry از دیتابیس Task Runtime بررسی می‌شوند.
3. قفل تا پایان transaction دیتابیس دامنه نگه داشته می‌شود.
4. assert_current() باید داخل transaction دامنه و بلافاصله پیش از خروج موفق از آن اجرا شود؛ در صورت شکست، transaction دامنه rollback می‌شود.
5. claim، renew، reclaim، cancel و هر تغییر مالکیت نیز باید همان قفل را بگیرند.
6. هیچ writerی اجازه ندارد mutation را با یک بررسی lease خارج از guard انجام دهد.

این ترتیب یک نقطهٔ خطی برای mutation ایجاد می‌کند: reclaim نمی‌تواند هم‌زمان با mutation انجام شود و owner قدیمی پس از ثبت epoch جدید امکان نوشتن ندارد. اعتبار lease در لحظهٔ آخرین assert_current() سنجیده می‌شود؛ قفل تا commit دامنه نگه داشته می‌شود.

## قفل بین‌فرآیندی

- مسیر قفل از تنظیم مستقل TASK_RUNTIME_LOCK_PATH یا مسیر ثابت داخل state directory ماژول به دست می‌آید.
- Windows باید byte-range lock واقعی داشته باشد؛ POSIX باید از advisory file lock استفاده کند.
- فایل قفل باید regular file باشد؛ symlink/reparse point و مسیرهای ناامن رد شوند.
- پایان غیرمنتظرهٔ process باید قفل را توسط سیستم‌عامل آزاد کند.
- تمام adapterهای Python، PowerShell، C# و POSIX باید همین قرارداد و قالب epoch را رعایت کنند.

## پروتکل claim و reclaim

1. گرفتن قفل مشترک.
2. خواندن task و lease از Task Runtime DB.
3. بررسی expiry و owner فعلی.
4. افزایش fencing epoch به‌صورت monotonic و ثبت owner/expiry جدید.
5. commit در Task Runtime DB.
6. آزاد کردن قفل و سپس dispatch کردن worker.

هیچ workerی پیش از commit موفق claim و دریافت epoch جدید نباید شروع به اجرای task کند.

## رفتار crash و expiry

- crash قبل از commit دیتابیس دامنه: transaction دامنه rollback و قفل با مرگ process آزاد می‌شود.
- crash پس از commit دامنه: mutation کامل است؛ recovery باید task را با همان event/checkpoint معتبر ادامه دهد.
- task منقضی‌شده: ورود به mutation guard رد می‌شود.
- owner قدیمی پس از reclaim: epoch قدیمی رد می‌شود، حتی اگر process قبلی دوباره زنده شود.
- renew و mutation هم‌زمان: هر دو از قفل مشترک استفاده می‌کنند و ترتیب قطعی دارند.

## مهاجرت بدون از دست‌دادن داده

1. ایجاد schema و migration history مستقل Task Runtime.
2. افزودن importer یک‌باره و idempotent از Learning DB با batch محدود.
3. انتقال taskها، events، owner/lease، epoch و checkpointها؛ digest و تعداد رکوردها قبل و بعد مقایسه شوند.
4. تا پایان مهاجرت، هیچ writer جدیدی به schema قدیمی اضافه نشود.
5. پس از تأیید importer و انتقال تمام reader/writerها، Learning migration قدیمی را فقط در یک migration نسخه‌دار حذف کند.
6. حذف جدول قدیمی فقط پس از اثبات برابری داده‌ها و موفقیت تست recovery مجاز است.

## تست‌های پذیرش اجباری

- دو process هم‌زمان برای claim یک task؛ فقط یک owner برنده شود.
- reclaim پس از expiry و افزایش epoch؛ owner قدیمی در تمام مسیرهای mutation رد شود.
- expiry بین شروع mutation و آخرین assert؛ transaction دامنه rollback شود.
- crash واقعی process در Windows میزبان و POSIX؛ قفل آزاد و task قابل بازیابی باشد.
- crash بعد از commit دامنه و پیش از ثبت مرحلهٔ بعد؛ recovery دوباره‌کاری مخرب ایجاد نکند.
- restart واقعی Worker/Watcher و بازیابی checkpoint.
- اجرای تمام writerهای Python، PowerShell، C# و POSIX با guard مشترک.
- اثبات اینکه هیچ ماژولی به Learning DB یا دیتابیس ماژول دیگر برای task ownership متصل نیست.

## معیار تکمیل

Task Runtime فقط وقتی standalone = true می‌شود که صف و تمام state اجرای task در دیتابیس خودش باشد، همهٔ writerها guard مشترک را رعایت کنند، تست‌های crash/restart و fencing روی میزبان واقعی سبز باشند و هیچ import یا اتصال مستقیم به Learning/Storage باقی نمانده باشد.

# پذیرش Crash/Restart و بازیابی روی Windows میزبان

## هدف و مرز ایمنی

این runbook آزمون‌های واقعی process/lock روی Windows را روی همان میزبان اجرا می‌کند، اما تمام Task، Git repository و Checkpointهای آزمایشی در fixtureهای موقت pytest ساخته می‌شوند.

اسکریپت پذیرش:

`scripts/test_autonomous_windows_crash_recovery_host.ps1`

این اسکریپت:
- فرایندهای فرزند متعلق به خود تست را به‌صورت ناگهانی متوقف می‌کند.
- آزادشدن lock سیستم‌عامل، افزایش fencing epoch، رد مالک قدیمی و حفظ Task را بررسی می‌کند.
- Watcher واقعی را متوقف می‌کند، Watcher دوم را برای همان run/task بالا می‌آورد، ثبت patch پس از Restart را بررسی می‌کند و Patch را روی Git repository موقت restore می‌کند.
- گزارش pytest، JUnit XML، سیستم‌عامل، نسخه PowerShell/Python و commit دقیق را در پوشه Evidence ذخیره می‌کند.

این اسکریپت سرویس Broker یا Runner نصب‌شده را متوقف/پیکربندی نمی‌کند، ACL یا متغیر Machine را تغییر نمی‌دهد و به Task/Checkpoint عملیاتی دست نمی‌زند.

## اجرای پذیرش process-level روی میزبان هدف

از ریشه checkout همان commit موردنظر PR، در PowerShell اجرا شود:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\test_autonomous_windows_crash_recovery_host.ps1
```

در صورت نیاز به انتخاب Python:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\test_autonomous_windows_crash_recovery_host.ps1 -PythonPath "C:\Path\To\python.exe"
```

پذیرش این مرحله فقط وقتی موفق است که:
1. Exit code برابر صفر باشد.
2. فایل `environment.json` مقدار `result` برابر `passed` داشته باشد.
3. همهٔ تست‌های انتخاب‌شده در `pytest-crash-recovery.junit.xml` موفق باشند.
4. مقدار `commit_sha` در manifest با commit دقیق در حال پذیرش یکسان باشد.

پوشه Evidence در خروجی کنسول چاپ می‌شود. آن را برای بررسی نگه دارید.

## ماتریس شواهد

| گیت | آزمون/شاهد لازم | معیار قبولی |
|---|---|---|
| قطع ناگهانی مالک Task | `test_task_owner_epoch_recovers_after_abrupt_worker_process_exit` | Task باقی بماند؛ مالک جدید epoch را افزایش دهد؛ مالک قدیمی رد شود |
| Crash پیش از atomic replace | `test_crash_before_owner_atomic_replace_keeps_last_committed_epoch` | آخرین epoch ثبت‌شده حفظ شود؛ تلاش بعدی بدون reset یا wrap ادامه یابد |
| توقف و Restart Watcher | `test_checkpoint_watcher_recovers_after_abrupt_process_kill_and_restores_same_patch` | lock آزاد شود؛ Watcher جدید برای همان run/task مالک شود؛ تغییرات قبل و بعد از Restart در Patch موجود باشند |
| Restore واقعی Patch | همان تست Watcher | پس از reset کردن Git worktree موقت به base SHA، restore موفق و هر دو تغییر فایل بازیابی شوند |
| Lock بین‌پردازه‌ای | دو تست `checkpoint_store_lock` | lock هنگام زنده‌بودن مالک انحصاری باشد و پس از مرگ پردازه آزاد شود |
| Broker forced process restart | `windows-storage-regressions` در CI | سرویس آزمایشی LocalService پس از kill واقعی دوباره healthy شود و Task/Owner/Checkpoint byte-exact باقی بمانند |

## گیت‌هایی که این اسکریپت به‌تنهایی نمی‌بندد

- **Broker نصب‌شده روی میزبان:** تست بالا عمداً سرویس موجود را terminate نمی‌کند. پذیرش crash/restart سرویس نصب‌شده باید با بررسی سرویس، identity، ACL و اطمینان از نبود Worker فعال و پس از تأیید مالک انجام شود. تست CI از یک سرویس و State root موقت استفاده می‌کند و به‌تنهایی جای این شاهد را نمی‌گیرد.
- **Runner/Codex واقعی:** اجرای یک Task بی‌خطر از UI تا Runner، Watcher، Checkpoint، ادامه یا بازیابی، گزارش پیشرفت و نتیجهٔ نهایی باید با Runner و Codex واقعی روی میزبان ثبت شود. تست‌های pytest جایگزین این مسیر زنده نیستند.
- **Native state migration:** طبق ADR-025، Native state و Runner هم‌هویت هنوز مسیر جایگزین پیشنهادی هستند؛ migration فقط staged و غیر‌فعال است. سرویس و State قدیمی تا پذیرش مسیر جایگزین باید حفظ شوند و نباید از CI حذف یا تغییر داده شوند.

تا وقتی Exact-head CI، این Evidence میزبان، اجرای زنده Runner/Codex و تأیید مالک ثبت نشده‌اند، PR باید Draft باقی بماند و نباید Merge یا پذیرش نهایی اعلام شود.

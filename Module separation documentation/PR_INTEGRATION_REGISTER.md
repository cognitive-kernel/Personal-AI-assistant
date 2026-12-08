# دفتر ممیزی و تجمیع Pull Requestها

## هدف و قواعد تصمیم
این دفتر مرجع ممیزی PRها و انتقال تغییرات معتبر به شاخه integration است. هیچ PR صرفاً به دلیل باز بودن، سبز بودن CI یا تعداد تغییرات merge نمی‌شود. تصمیم باید بر اساس diff، مالکیت فایل‌ها، وابستگی‌ها، checks روی SHA دقیق و تست‌های مرتبط باشد.

کدهای تصمیم:
- `KEEP`: تغییر معتبر و آماده پذیرش در شاخه integration.
- `PORT`: منطق مفید است اما باید انتخابی به ساختار هدف منتقل شود.
- `FIX`: هدف معتبر است ولی patch قبل از پذیرش باید اصلاح شود.
- `DROP`: تغییر تکراری/منسوخ/ناسازگار؛ در نسخه نهایی وارد نشود. حذف branch بدون بررسی جداگانه انجام نشود.
- `WAIT`: شواهد کافی نیست یا blocker وجود دارد.
- `ALREADY_INCLUDED`: تغییر با تطبیق commit/diff در شاخه مقصد موجود است.

## Snapshot زنده GitHub — 2026-12-08
مبنای این snapshot واکشی مستقیم GitHub است. وضعیت PRها ممکن است تغییر کند؛ پیش از merge یا close دوباره بررسی شود.

### PRهای باز
| PR | عنوان | Base ← Head | تغییرات | CI روی SHA فعلی | تصمیم فعلی و دلیل |
|---|---|---|---:|---|---|
| [#913](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/913) | feat(quality): make Quality module independently installable via HTTP contracts | `refactor/independent-module-layout` ← `module/quality-independence` | 11 فایل، فقط Quality و مستندات | Dependency Audit موفق؛ job مستقل Quality با ۵۲ تست موفق؛ workflow کلی به‌علت دو تست schema registry خارج از محدوده Quality ناموفق | `WAIT` تا CI نهایی، Windows validation و تعیین تکلیف legacy runner |
| [#912](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/912) | Add files via upload (مستندات تفکیک) | `main` ← `docs/module-independence-roadmap` | 6 فایل، 425+ | CodeQL، dependency-audit، browser-e2e و tests همگی success | `KEEP` برای مستندات؛ فقط اسناد برنامه‌ریزی است و مجوز merge زودهنگام کد به main نیست |
| [#911](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/911) | fix: bulk delete completed autonomous engineering runs | `main` ← `fix/bulk-delete-completed-engineering-runs` | 8 فایل، 357+ / 3- | در زمان بررسی، CI هنوز اجرا نشده بود | `WAIT` تا اجرای CI و بازبینی کامل patch؛ عملیات حذف history برگشت‌ناپذیر است، هرچند PR محدودیت workflow/status و تأیید صریح را توصیف می‌کند |
| [#910](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/910) | ci: bump actions/setup-node from 7.1.0 to 7.2.0 | `main` ← Dependabot | 1 فایل، 1+ / 1- | CodeQL، dependency-audit، browser-e2e و tests همگی success | `KEEP` مشروط به بازبینی diff تک‌فایلی و سیاست نگهداری dependency؛ هنوز merge نشده |
| [#905](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/905) | Unified: independent module isolation, ownership audit and CI upgrades | `main` ← `refactor/independent-module-layout` | 1,482 فایل، 123,107+ / 66,079- | روی SHA `c742432f`: Module Isolation Audit و Independent Module Tests شکست؛ tests پروژه Skip؛ Sandbox integration، Node Runtime، dependency-audit و CodeQL موفق | `WAIT`؛ آماده merge نیست |

### PRهای بسته‌شده مهم و مرتبط
| PR | وضعیت | Base ← Head | تغییرات | تصمیم و شواهد |
|---|---|---|---:|---|
| [#909](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/909) | closed / not merged | `refactor/independent-module-layout` ← `refactor/module-isolation-completion-20261203` | 4 فایل، 172+ / 3- | `PORT` برای بررسی انتخابی؛ شامل manifest مالکیت 61 مورد و سخت‌گیری audit است، اما خود PR صریحاً انتقال 162 فایل legacy، بررسی dependencyها و CI نهایی را باز گذاشته است |
| [#904](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/904) | closed / not merged | `main` ← `engineering/native-user-runtime-replacement` | 135 فایل، 8,523+ / 3,912- | `DROP` به‌عنوان مسیر مستقل موازی؛ توضیح PR می‌گوید مسیر مهاجرت در #905 ادامه یافته و این شاخه برای مراجعه نگه داشته شده است. تغییر ارزشمند احتمالی فقط با مقایسه patch قابل انتقال است |
| [#903](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/903) | merged | `main` | — | قبلاً در main ادغام شده؛ دوباره منتقل نشود مگر تفاوت مشخصی کشف شود |
| [#902](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/902) | merged | `main` | — | قبلاً در main ادغام شده |
| [#901](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/901) | merged | `main` | — | قبلاً در main ادغام شده |
| [#900](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/900) | merged | `main` | — | قبلاً در main ادغام شده |
| [#899](https://github.com/cognitive-kernel/Personal-AI-assistant/pull/899) | merged | `main` | — | قبلاً در main ادغام شده |

> فهرست PRهای بسته بسیار بزرگ‌تر از یک صفحه است. این snapshot، همه PRها را ممیزی نمی‌کند؛ فقط PRهای باز فعلی و موارد بسته‌شده‌ای را که در مسیر استقلال ماژول‌ها مستقیماً مهم‌اند ثبت می‌کند. تکمیل ممیزی سراسری مستلزم پیمایش همه صفحات PRهای بسته، فهرست فایل‌ها، patchها و checks هر مورد است. تا آن زمان هیچ ادعای «ممیزی کامل همه PRها» ثبت نمی‌شود.

## اولویت اجرایی بعدی
1. تکمیل ممیزی PR #905 روی SHA دقیق فعلی؛ دریافت فهرست فایل‌ها و patchهای تغییرکرده، شناسایی overlap با #909 و PRهای قدیمی.
2. بررسی انتخابی #909 و انتقال فقط تغییرات audit/ownership که روی HEAD فعلی هنوز وجود ندارند؛ حفظ تاریخچه branch بسته‌شده.
3. ممیزی #911 و اجرای CI روی SHA آن؛ بررسی مسیرهای حذف، مجوزها، تأیید کاربر و محدودیت workflow.
4. بررسی diff و وضعیت #910 و سپس تصمیم merge مستقل، بدون وابسته‌کردن آن به پایان تفکیک ماژول‌ها.
5. ثبت تصمیم برای سایر PRهای باز و بسته، سپس ساخت شاخه integration از مبنای مشخص.
6. اجرای اصلاحات ماژول‌به‌ماژول طبق `MODULE_INDEPENDENCE_MASTER_CHECKLIST.md`.
7. `main` تا عبور تمام معیارهای معماری، CI و تست یکپارچه دست‌نخورده بماند.

## چک‌لیست ممیزی سراسری
- [x] دریافت فهرست PRهای باز فعلی (4 مورد)
- [ ] دریافت تمام صفحات PRهای بسته و تشخیص merged از closed-unmerged
- [ ] ثبت metadata، base/head و SHA برای تک‌تک PRها
- [ ] دریافت فهرست فایل‌های تغییرکرده برای هر PR
- [ ] دریافت diff/patch کامل و بررسی تغییرات مهم
- [ ] بررسی checks روی SHA دقیق هر PR
- [ ] استخراج ماتریس هم‌پوشانی فایل‌ها و وابستگی PRها
- [ ] ثبت تصمیم مستدل برای تک‌تک PRها
- [ ] تعیین شاخه integration و ترتیب انتقال
- [ ] اجرای تست‌های مرتبط پس از هر انتقال
- [ ] بازبینی diff نهایی نسبت به main
- [ ] عبور از دروازه نهایی پیش از هر merge کدی به main

## الگوی ثبت جزئیات هر PR
### PR #NNN — عنوان
- URL:
- وضعیت / merged:
- Base branch / SHA:
- Head branch / SHA:
- هدف و محدوده:
- فایل‌های تغییرکرده و خلاصه patch:
- PRها/commitهای هم‌پوشان:
- وابستگی‌ها و ترتیب اجرا:
- CI و تست‌ها روی SHA دقیق:
- اشکالات و ریسک‌ها:
- تصمیم و دلیل:
- اقدام/commit مقصد:
- تست پس از انتقال:
- وضعیت نهایی و شواهد:

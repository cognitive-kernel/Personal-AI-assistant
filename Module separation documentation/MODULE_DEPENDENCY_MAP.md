# نقشه وابستگی ماژول‌ها

## هدف و دامنه
این سند اصول معماری وابستگی را تعریف می‌کند. لایه‌بندی زیر یک **فرضیه اولیه** است؛ نقشه قطعی باید از import graph، `module.toml`، `pyproject.toml` و مسیرهای اجرای واقعی استخراج شود.

## اصول معماری

- قراردادها و مدل‌های پایدار در لایه contracts/primitives یا API عمومی مالک تعریف شوند.
- ماژول دامنه نباید implementation داخلی Host را import کند.
- اتصال به سرویس خارجی از طریق port/interface تعریف‌شده و adapter در مرز integration انجام می‌شود.
- وابستگی بین ماژول‌ها باید صریح، یک‌طرفه، حداقلی و نسخه‌پذیر باشد.
- چرخه‌هایی مانند A→B→A ممنوع‌اند.
- دسترسی مستقیم یک ماژول به private state، فایل‌ها یا تنظیمات ماژول دیگر ممنوع است.
- Host می‌تواند به‌عنوان composition root چند ماژول را به هم متصل کند؛ جهت وابستگی نباید از ماژول به Host برگردد.

## لایه‌بندی هدف (نیازمند تطبیق با شواهد)

| لایه مفهومی | ماژول‌ها | مسئولیت نمونه |
|---|---|---|
| پایه و قرارداد | `storage`، `task-runtime`، `platform-adapters` | persistence ports، task contracts و مرزهای platform |
| runtime و اجرا | `llm-runtime`، `sandbox`، `cloud-resources`، `cloud-quota` | اجرای مدل، ایزوله‌سازی، منابع و سهمیه |
| قابلیت‌های دامنه | `knowledge`، `learning`، `ai-learning`، `chat`، `programming`، `research`، `quality`، `experience` | منطق مستقل حوزه‌ای |
| orchestration | `autonomous-engineering`، `self-improvement` | گردش‌کار سطح بالا و ثبت بهبود |

## قواعد جهت وابستگی

| مصرف‌کننده | وابستگی مجاز | وابستگی ممنوع |
|---|---|---|
| هر ماژول | public contracts و third-party dependencies اعلام‌شده | Host private internals و private state ماژول دیگر |
| ماژول دامنه | ports و APIهای عمومی نسخه‌پذیر | import مستقیم پیاده‌سازی داخلی همسایه |
| `autonomous-engineering` | ports برای Git، اجرا و orchestration | coupling سخت به GitHub/Codex یا lifecycle میزبان |
| `self-improvement` | storage/task contracts از طریق interface | نوشتن مستقیم در state خصوصی دیگر ماژول‌ها |
| Host | public APIها و adapters ماژول‌ها | انتقال منطق دامنه و مسئولیت داخلی ماژول به Host |

## چک‌لیست ساخت نقشه واقعی

- [ ] استخراج import graph تمام ۱۷ ماژول
- [ ] استخراج dependencies، dev dependencies و optional extras از تمام `pyproject.toml`ها
- [ ] مقایسه imports واقعی با dependencies اعلام‌شده
- [ ] شناسایی importهای Host به ماژول و ماژول به Host
- [ ] شناسایی چرخه‌ها و وابستگی‌های بین‌ماژولی
- [ ] شناسایی دسترسی مستقیم به فایل، DB، cache و config خارج از مالکیت ماژول
- [ ] تعیین owner هر قرارداد عمومی و داده
- [ ] تعیین نسخه و policy سازگاری قراردادهای مشترک
- [ ] تعیین نقاط تزریق ports و محل پیاده‌سازی adapters
- [ ] تولید نمودار نهایی بر اساس داده واقعی و ثبت آن در این سند

## دفتر ثبت یال‌های وابستگی

| From | To | نوع (`runtime`/`dev`/`optional`/`port`) | دلیل | مجاز؟ | اقدام اصلاحی |
|---|---|---|---|---|---|
| TBD | TBD | TBD | پس از استخراج ثبت شود | TBD | TBD |

## ثبت چرخه‌ها و couplingهای ممنوع

| شناسه | مسیر/چرخه | فایل‌ها | شدت | اقدام | وضعیت |
|---|---|---|---|---|---|
| TBD | TBD | TBD | TBD | TBD | باز |


## یال‌های وابستگی ممیزی‌شده — Quality (PR #913)

| From | To | نوع | دلیل | مجاز؟ | اقدام/وضعیت |
|---|---|---|---|---|---|
| `quality` | Python standard library | runtime | JSONL، SQLite، HTTP client، CLI | بله | بدون third-party runtime dependency |
| `quality` | `quality.answer.v1` endpoint | HTTP contract | تولید پاسخ benchmark | بله | adapter متعلق به خود Quality |
| `quality` | `quality.audit.v1` endpoint | optional HTTP contract | metadata ممیزی منبع | بله | اختیاری؛ در نبود endpoint ادامه بدون audit |
| `quality` | `quality.models.v1` endpoint | HTTP contract | inventory مدل | بله | adapter متعلق به خود Quality |
| `quality` | SQLite اختصاصی | persistence | تاریخچه اجرای redacted | بله | `QUALITY_DB_PATH` و migration مستقل |
| legacy runner | Host / Chat / Ollama | in-process imports | مسیر اجرای قدیمی در `scripts/run_answer_quality_eval.py` | خیر برای استقلال نهایی | باقی‌مانده خارج از پوشه ماژول؛ تا تعیین تکلیف آن `standalone=false` |

**محدوده شواهد:** این ماتریس، قراردادهای بسته و مسیر legacy شناخته‌شده را ثبت می‌کند؛ CI و اجرای clean-copy هنوز باید روی SHA نهایی تأیید شوند.

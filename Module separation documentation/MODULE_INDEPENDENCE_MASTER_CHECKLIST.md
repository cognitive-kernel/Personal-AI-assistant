# چک‌لیست اصلی استقلال ۱۷ ماژول

## تعریف استقلال

یک ماژول زمانی مستقل است که بتوان آن را در محیط تمیز و بدون نصب کل Host نصب، import، پیکربندی، اجرا و تست کرد. وابستگی‌های runtime آن باید صریح و حداقلی باشند؛ قراردادهای تعامل با Host روشن باشند؛ و ماژول به مسیرها، state، تنظیمات یا چرخه‌عمر خصوصی Host وابستگی پنهان نداشته باشد.

وجود `module.toml`، `pyproject.toml` یا پوشه `tests` به‌تنهایی استقلال را اثبات نمی‌کند.

## معیارهای پذیرش اجباری برای هر ماژول

- [ ] `module.toml` معتبر و کامل است: شناسه، نسخه، وضعیت، قابلیت‌ها و قراردادهای لازم.
- [ ] `pyproject.toml` بسته قابل نصب مستقل تعریف می‌کند.
- [ ] نام توزیع و نام import مستند و قابل پیش‌بینی است.
- [ ] تمام runtime dependencies در بخش صحیح و با نسخه/محدوده مناسب تعریف شده‌اند.
- [ ] وابستگی‌های اختیاری به‌درستی در extras تعریف شده‌اند و در مسیر اصلی پنهان نیستند.
- [ ] نصب در virtualenv تمیز بدون نصب کل برنامه موفق است.
- [ ] import از working directory خارج از ریشه مخزن موفق است.
- [ ] ماژول entry point یا smoke test مستقل دارد.
- [ ] تست‌های ماژول به‌تنهایی قابل collection و اجرا هستند.
- [ ] تست‌ها در محیط تمیز پاس می‌شوند؛ skipها و دلیلشان ثبت شده است.
- [ ] قراردادهای ورودی/خروجی، خطاها و API عمومی مستند و در صورت نیاز versioned هستند.
- [ ] دسترسی به قابلیت‌های Host فقط از طریق ports/interfaces و dependency injection انجام می‌شود.
- [ ] ماژول به private internals یا فایل‌های اجرایی Host import وابسته ندارد.
- [ ] چرخه import و وابستگی ناخواسته بین ماژول‌ها وجود ندارد.
- [ ] مالکیت داده، فایل، cache، migration و تنظیمات روشن است.
- [ ] مسیرهای فایل و package data در سیستم‌عامل‌های پشتیبانی‌شده درست بسته‌بندی شده‌اند.
- [ ] اسرار، مجوزها، دسترسی شبکه و اجرای subprocess حداقلی و صریح هستند.
- [ ] تست architecture fitness/dependency boundary وجود دارد.
- [ ] مستندات نصب، پیکربندی، اجرا، تست و محدودیت‌ها کامل است.
- [ ] مقدار `standalone` فقط بعد از اثبات معیارهای لازم به `true` تغییر می‌کند.

## فهرست ۱۷ ماژول و اقدام اولیه

| ماژول | نام بسته | وضعیت اولیه/اولویت بررسی |
|---|---|---|
| `ai-learning` | `portable-ai-learning` | بررسی dependencies، extras، clean install، import و تست مستقل |
| `autonomous-engineering` | `portable-autonomous-engineering-primitives` | طبق بررسی قبلی `standalone=false`؛ انتقال orchestration و GitHub/Codex/Ollama/Host lifecycle به ports؛ رفع هشدارهای package-data |
| `chat` | `portable-chat-module` | بررسی مرز Host، public API و dependencies |
| `cloud-quota` | `portable-cloud-quota-module` | بررسی runtime dependencies و قراردادهای quota |
| `cloud-resources` | `portable-cloud-resource-primitives` | بررسی adapters و مالکیت منابع |
| `experience` | `portable-experience` | بررسی API و runtime dependencies |
| `knowledge` | `portable-knowledge-primitives` | بررسی storage ports و قراردادهای داده دانش |
| `learning` | `portable-learning` | بررسی مرز مسئولیت با `ai-learning` |
| `llm-runtime` | `portable-llm-runtime` | بررسی provider abstraction و lifecycle مدل |
| `platform-adapters` | `portable-platform-adapters` | تثبیت قرارداد adapterها و جلوگیری از وابستگی معکوس |
| `programming` | `portable-programming-assistance` | بررسی ابزارها، sandbox و coupling با Host |
| `quality` | `portable-answer-quality-primitives` | PR #913: CLI مستقل و HTTP contracts پیاده‌سازی شده؛ تست CI و Windows validation در انتظار؛ `standalone=false` حفظ شود |
| `research` | `portable-research` | بررسی API، telemetry و اتصال ابزارها |
| `sandbox` | `portable-sandbox-runner` | بررسی isolation، permissions و اجرای مستقل |
| `self-improvement` | `portable-self-improvement-ledger` | بررسی ledger persistence و مالکیت داده |
| `storage` | `portable-storage-primitives` | بررسی backend ports، migrations و مالکیت persistence |
| `task-runtime` | `portable-task-runtime-contracts` | بررسی lifecycle، scheduling و قراردادهای task |

## برگه پیگیری مستقل هر ماژول

برای هر ماژول یک نسخه از این بخش تکمیل شود:

### نام ماژول: `TBD`

- مسئول/مالک:
- وضعیت: `NOT_STARTED` / `IN_PROGRESS` / `BLOCKED` / `DONE`
- branch و آخرین commit:
- وابستگی‌های مستقیم:
- وابستگی‌های اختیاری:
- ماژول‌ها/Host ports موردنیاز:
- مشکلات معماری و فنی:
- PRها یا commitهای مرتبط:

**معیارهای پذیرش**
- [ ] manifest و بسته‌بندی
- [ ] dependencies و extras
- [ ] نصب clean environment
- [ ] import خارج از مخزن
- [ ] entry point / smoke test
- [ ] تست‌های مستقل و نتیجه بدون خطای غیرموجه
- [ ] ports/contracts و نبود Host coupling
- [ ] نبود cycle و dependency غیرمجاز
- [ ] data/config ownership
- [ ] Windows validation در صورت پشتیبانی
- [ ] مستندات تکمیل‌شده
- [ ] مقدار `standalone` با شواهد به‌روزرسانی شده

- شواهد/لینک CI:
- موارد انجام‌شده:
- موارد باقی‌مانده:
- گام بعدی:
- تاریخ تأیید استقلال:

## ترتیب اجرای پیشنهادی

این ترتیب اولیه است و پس از استخراج dependency graph واقعی باید بازبینی شود:

1. پایه‌ها: `storage`، `task-runtime`، `platform-adapters`
2. runtime و زیرساخت: `llm-runtime`، `sandbox`، `cloud-resources`، `cloud-quota`
3. قابلیت‌های دامنه: `knowledge`، `learning`، `ai-learning`، `chat`، `programming`، `research`، `quality`، `experience`
4. orchestration و بهبود: `autonomous-engineering`، `self-improvement`

## دروازه نهایی تفکیک

- [ ] معیارهای اجباری تمام ۱۷ ماژول پاس شده‌اند.
- [ ] هیچ import cycle یا dependency غیرمجاز باقی نمانده است.
- [ ] نصب و تست مستقل تمام ماژول‌ها در محیط تمیز موفق است.
- [ ] smoke/contract testها موفق هستند.
- [ ] تست یکپارچه کل پروژه موفق است.
- [ ] مستندات و migration log کامل‌اند.
- [ ] CI شاخه integration سبز است.
- [ ] diff نهایی نسبت به `main` بازبینی شده است.
- [ ] تأیید نهایی پیش از merge به `main` ثبت شده است.


## پیگیری جاری — Quality (فقط همین ماژول)

- [x] تعریف قراردادهای HTTP نسخه‌دار برای answer، audit اختیاری و model inventory
- [x] افزودن CLI مستقل و console entry point
- [x] افزودن تست مرز import و تست قراردادهای HTTP
- [x] تقویت تست نصب ایزوله و بررسی نبود import از `app`
- [x] ثبت مستند تکمیل و migration log
- [ ] موفقیت تست مستقل Quality روی HEAD نهایی PR #913
- [ ] موفقیت کامل تست‌های مرتبط و بازبینی هشدارها
- [ ] Windows clean install و بررسی package-data
- [ ] تعیین تکلیف runner قدیمی `scripts/run_answer_quality_eval.py` که هنوز Host/Chat/Ollama را import می‌کند
- [ ] فقط پس از بستن موارد بالا، تغییر `standalone=false` به `true`

تا زمان تکمیل این موارد، هیچ ماژول دیگری شروع نمی‌شود.

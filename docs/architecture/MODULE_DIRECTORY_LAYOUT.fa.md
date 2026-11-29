# استاندارد ساختار پوشه‌ای ماژول‌ها

## هدف

هر قابلیت مستقل باید مالک پوشه، کد، رابط کاربری، دارایی‌ها، آزمون‌ها، مستندات و ابزارهای خودش باشد. قرار دادن همه فایل‌ها در یک پوشهٔ مشترک ممنوع است. پوشه‌های مشترک فقط برای زیرساخت واقعاً مشترک مجازند و نباید محل نگهداری فایل‌های اختصاصی ماژول‌ها شوند.

## ساختار مقصد

```text
Personal-AI-assistant/
├── app/
│   ├── core/                         # هسته و قراردادهای مشترک
│   ├── modules/
│   │   ├── engineering/
│   │   │   ├── api/
│   │   │   ├── domain/
│   │   │   ├── services/
│   │   │   ├── adapters/
│   │   │   ├── runtime/
│   │   │   └── assets/
│   │   │       ├── css/
│   │   │       ├── js/
│   │   │       ├── html/
│   │   │       └── images/
│   │   ├── learning/
│   │   │   ├── api/
│   │   │   ├── domain/
│   │   │   ├── services/
│   │   │   ├── adapters/
│   │   │   └── assets/{css,js,html,images}/
│   │   ├── ai_learning/
│   │   │   ├── api/
│   │   │   ├── domain/
│   │   │   ├── services/
│   │   │   ├── adapters/
│   │   │   └── assets/{css,js,html,images}/
│   │   ├── chat/
│   │   ├── research/
│   │   ├── programming/
│   │   ├── sandbox/
│   │   ├── experience/
│   │   ├── knowledge/
│   │   ├── factual_verification/
│   │   ├── cloud_resources/
│   │   ├── self_improvement/
│   │   ├── storage/
│   │   ├── task_management/
│   │   └── system/
│   └── main.py                       # فقط Composition Root و ثبت Routerها
├── tests/
│   ├── modules/
│   │   ├── engineering/
│   │   ├── learning/
│   │   ├── ai_learning/
│   │   └── <module-name>/
│   ├── integration/
│   └── shared/
├── scripts/
│   ├── modules/
│   │   ├── engineering/
│   │   ├── learning/
│   │   └── <module-name>/
│   └── shared/
├── docs/
│   ├── modules/
│   │   ├── engineering/
│   │   ├── learning/
│   │   └── <module-name>/
│   └── architecture/
├── .github/
│   └── workflows/                    # فایل‌های workflow در ریشهٔ این پوشه می‌مانند
└── tests/ و app/ فاقد فایل‌های اختصاصی ماژول‌های دیگر خواهند بود.
```

نمونهٔ دارایی رابط کاربری یک ماژول:

```text
app/modules/engineering/assets/
├── css/
│   └── engineering.css
├── js/
│   ├── engineering.js
│   ├── engineering-controls.js
│   ├── engineering-status.js
│   └── engineering-progress.js
├── html/
│   └── index.html
└── images/
```

## مالکیت پوشه‌ها

| ماژول | خانوادهٔ فایل‌های فعلی |
|---|---|
| engineering | `autonomous_engineering*`، اسکریپت‌های `autonomous_engineering*`، Broker/Runner مهندسی، UI مهندسی، تست‌های `test_autonomous_engineering*` و مستندات عامل مهندسی |
| ai_learning | کل بستهٔ موجود `app/ai_learning/`، افزونهٔ مرورگر و تست‌های `test_ai_learning*` |
| learning | `learning*`، `curricula*`، `spaced_repetition.py`، گردش‌کارهای دوره و تست‌های متناظر |
| knowledge | `knowledge_base*`، `knowledge_lifecycle*`، `learning_knowledge_graph*` و مستندات دانش |
| factual_verification | `factual_*`، `claim_review.py` و تست‌های ارزیابی/راستی‌آزمایی |
| chat | `chat_*` و تست‌های تاریخچه، بازخورد و پژوهش در گفتگو |
| research | `research_*`، رابط پژوهش و تست‌های آن |
| programming | `programming_*` و تست‌های برنامه‌نویسی |
| sandbox | `sandbox*`، Docker runner و تست‌های Sandbox |
| experience | `experience*` و تست‌های حافظهٔ تجربه |
| cloud_resources | `cloud_resource*`، `cloud_provider_adapters.py` و تست‌های منابع ابری |
| self_improvement | `self_improvement*` و تست‌های بهبود کنترل‌شده |
| storage | `db*`، `schema_*`، `storage_*`، پشتیبان‌گیری و تست‌های ذخیره‌سازی |
| task_management | `task_*` و `backup_scheduler.py` در صورت مالکیت صف/زمان‌بندی |
| system | `config.py`، `hardware.py`، `ollama*`، `pinned_http.py` و راه‌انداز/Composition Root |

این جدول نقشهٔ اولیهٔ مالکیت است؛ فایل‌های مشترک بر اساس وابستگی و مسئولیت واقعی تعیین تکلیف می‌شوند، نه صرفاً بر اساس نام فایل.

## قواعد معماری

1. هر ماژول یک Python package مستقل با `__init__.py` و مرز API مشخص خواهد داشت.
2. `main.py` فقط Composition Root است؛ منطق کسب‌وکار، سرویس و پیاده‌سازی ماژول‌ها در آن قرار نمی‌گیرد.
3. هر ماژول دارایی‌های خودش را زیر `assets/css`، `assets/js`، `assets/html` و `assets/images` نگه می‌دارد.
4. تست واحد کنار مالکیت همان ماژول در `tests/modules/<module>/` قرار می‌گیرد؛ تست بین‌ماژولی فقط در `tests/integration/` است.
5. اسکریپت‌های عملیاتی و ابزارهای توسعه در `scripts/modules/<module>/` قرار می‌گیرند. ابزارهای واقعاً عمومی در `scripts/shared/` می‌مانند.
6. مستندات قابلیت در `docs/modules/<module>/` و مستندات معماری کلان در `docs/architecture/` نگهداری می‌شوند.
7. هیچ ماژولی نباید فایل‌های داخلی ماژول دیگر را import کند؛ ارتباط فقط از طریق API/contract عمومی و تزریق وابستگی مجاز است.
8. فایل‌های سازگاری موقت فقط در دورهٔ انتقال مجازند و باید مالک، دلیل و تاریخ حذف داشته باشند.
9. فایل‌های workflow در `.github/workflows/` می‌مانند، چون GitHub Actions آن مسیر را به‌عنوان محل کشف workflow می‌شناسد؛ نام‌گذاری آن‌ها باید مالکیت ماژول را مشخص کند.
10. فایل‌های پیکربندی ریشه مانند `pyproject.toml`، `.env.example`، bootstrap و README در ریشه می‌مانند، چون قراردادهای سراسری پروژه‌اند.

## ترتیب انتقال

1. تهیهٔ manifest دقیق تمام فایل‌ها و استخراج import graph، مسیرهای استاتیک، entrypointها و ارجاعات workflow.
2. تثبیت مرزهای ماژول و مالکیت فایل‌های مشترک؛ جلوگیری از انتقال مبتنی بر حدس نام فایل.
3. انتقال یک ماژول در هر تغییر مستقل، همراه با اصلاح importها، package discovery، asset paths، test paths و اسکریپت‌ها.
4. اجرای تست واحد همان ماژول و سپس تست‌های integration، import-cycle و browser UI.
5. حذف shimها و مسیرهای قدیمی فقط پس از اثبات نبود ارجاع.
6. تکرار تا رسیدن به ساختار هدف؛ در پایان اجرای کامل CI و ثبت درخت نهایی.

## وضعیت

این سند قرارداد ساختار مقصد است، نه ادعای انتقال فایل‌ها. انتقال فایل‌ها باید در PRهای مرحله‌ای و همراه با تست انجام شود تا هیچ import، route، asset URL، workflow یا دستور توسعه شکسته نشود.

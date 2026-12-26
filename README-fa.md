# پروژهٔ ادغامی: فرابین + دستیار پشتیبانی FleetVision

**یک پروژهٔ جنگو، یک دیتابیس، یک runserver.**
دستیار پشتیبانی هوشمند (چت‌بات سایت) و پنل تیکتینگ فرابین حالا داخل **همان پروژه** و روی **همان دیتابیس** اجرا می‌شوند — دیگر خبری از HTTP بین‌سرویسی، توکن مشترک، retry شبکه و همگام‌سازی نیست؛ ایجنت مستقیم با ORM تیکت را در پنل ثبت می‌کند و از تیکت‌های حل‌شده مستقیم یاد می‌گیرد.

---

## معماری

```
┌────────────────────── یک پروژهٔ Django (فرابین) ──────────────────────┐
│                                                                       │
│  سایت FleetVision                                                     │
│   └─ widget.js  →  iframe  →  /chat/  ──►  apps/agent                 │
│                                            (FSM گفتگو، RAG/FAQ، LLM)  │
│                                                 │  مستقیم ORM          │
│                                            apps/tickets               │
│                                            (تیکت، پیام، تاریخچه)       │
│                                                 │                      │
│  تیم پشتیبانی  →  /dashboard/  (فقط کارکنان)  ◄──┘                     │
│  تایید یادگیری  →  /admin/  (FAQهای learned)                           │
└───────────────────────────────────────────────────────────────────────┘
```

| اپ | نقش |
|---|---|
| `apps.agent` | دستیار پشتیبانی FleetVision: فلوهای گفتگو (faq/bug/custom/call)، RAG، LLM، ثبت تیکت |
| `apps.tickets` | پنل تیکت فرابین: مدل تیکت/پیام/تاریخچه |
| `apps.accounts` | کاربران و نقش‌ها (مشتری/کارشناس/سرپرست/کارمند) |
| `apps.dashboard` | داشبورد کارکنان برای پاسخ به تیکت‌ها |
| `apps.ai_agent` | API قدیمی (`/api/agent/`) — در حالت ادغامی **استفاده نمی‌شود**؛ فقط اگر `AGENT_API_TOKEN` در `.env` تنظیم شود پاسخ می‌دهد (پیش‌فرض: خاموش) |
| `apps.notifications` | اپ اعلان‌ها (فعلاً خالی) |

### اتصال در نسخهٔ ادغامی (مهم‌ترین تغییر نسبت به نسخهٔ دومعوله)

| قبلاً (دو پروژه) | حالا (یک پروژه) |
|---|---|
| `TICKET_API_URL` + `TICKET_API_TOKEN` در `.env` ایجنت | حذف شد — لازم نیست |
| `AGENT_API_TOKEN` در `.env` فرابین | حذف شد از مسیر اصلی (فقط برای API قدیمی اختیاری است) |
| ارسال تیکت با `httpx` + هدر `Idempotency-Key` + retry | تراکنش مستقیم `push_ticket()` در `apps/agent/integration.py` |
| `pull_tickets` با `GET /api/agent/tickets/` | کوئری مستقیم ORM در همان فایل |
| دو دیتابیس جدا | یک دیتابیس (SQLite پیش‌فرض / PostgreSQL اختیاری) |

---

## راه‌اندازی سریع (Windows CMD)

```bat
:: 1) ورود به پوشه و ساخت محیط مجازی
cd farabin-agent
py -m venv venv
venv\Scripts\activate

:: 2) نصب وابستگی‌ها
pip install -r requirements.txt

:: 3) ساخت جداول + دانش + FAQهای اولیه
py manage.py migrate
py manage.py ingest_docs
py manage.py seed_faqs

:: 4) ساخت ادمین برای پنل
py manage.py createsuperuser

:: 5) اجرا
py manage.py runserver
```

بعد از اجرا:

- **چت‌بات:** `http://127.0.0.1:8000/chat/` (یا `/`)
- **پنل کارکنان:** `http://127.0.0.1:8000/dashboard/`
- **ادمین (تایید یادگیری و مدیریت):** `http://127.0.0.1:8000/admin/`

## فعال‌سازی دیپ‌سیک

در `.env` این بلوک را از کامنت دربیاورید و کلید را بگذارید، و خط `LLM_PROVIDER=mock` را کامنت کنید:

```
LLM_PROVIDER=openai_compat
LLM_BASE_URL=https://api.deepseek.com/v1
LLM_API_KEY=sk-...
LLM_MODEL=deepseek-chat
LLM_MAX_TOKENS=8192
LLM_TIMEOUT=90
LLM_RETRIES=2
```

نکته‌ها:

- `LLM_EXTRA_BODY` را کامنت نگه دارید (مخصوص GLM/Z.ai است).
- اگر کلید خالی باشد یا `LLM_PROVIDER=mock` باشد، ایجنت در **حالت آزمایشی Mock** کار می‌کند (بدون هیچ سرویس خارجی) — برای تست فلوها عالی است.
- سقف خروجی `deepseek-chat` حداکثر 8192 توکن است؛ پاسخ‌های ناقص به‌طور خودکار ادامه پیدا می‌کنند (ادامه‌دهی روی `finish_reason=length`).

## گذاشتن ویجت روی سایت FleetVision

یک خط قبل از `</body>` در سایت اصلی:

```html
<script src="http://127.0.0.1:8000/static/agent/widget.js" data-url="http://127.0.0.1:8000/chat/" defer></script>
```

در پروداکشن آدرس‌ها را دامنهٔ اصلی بگذارید. تنظیمات اختیاری: `data-position="left"`، `data-title="پشتیبانی آنلاین"`.

## حلقهٔ یادگیری (هر روز یا هر هفته)

1. کارشناس در `/dashboard/` به تیکت‌ها پاسخ می‌دهد و وضعیت را «پاسخ داده شده» می‌گذارد.
2. شما اجرا می‌کنید: `py manage.py pull_tickets`
3. FAQهای جدید با `active=False` ساخته می‌شوند؛ در `/admin/` تاییدشان کنید (تیک `active`).
4. از دفعهٔ بعد ایجنت با همان پاسخِ کارشناس جواب می‌دهد و می‌پرسد «حل شد یا ادامه؟»

`py manage.py pull_tickets --since 2026-12-01 --limit 100` فقط تیکت‌های جدیدتر از آن تاریخ.

## دستورات مدیریتی

| دستور | کار |
|---|---|
| `py manage.py ingest_docs` | ورود مستندات `knowledge/` به RAG |
| `py manage.py seed_faqs` | FAQهای اولیه |
| `py manage.py pull_tickets` | یادگیری از تیکت‌های حل‌شدهٔ پنل |
| `py manage.py sync_tickets` | ثبت مجدد تیکت‌های ناقص (در حالت ادغامی به‌ندرت لازم می‌شود) |
| `py manage.py simulate --scenario faq|bug|custom|call|regression` | تست بدون مرورگر |
| `py manage.py export_qa` | خروجی CSV پرسش‌وپاسخ‌ها |

## دیتابیس

پیش‌فرض **SQLite** است (`db.sqlite3` کنار `manage.py`) — برای شروع هیچ چیز دیگری لازم نیست. برای پروداکشن در `.env` بلوک PostgreSQL را فعال کنید؛ هیچ تغییر کدی لازم نیست.

## پروداکشن (خلاصه)

```bat
set DJANGO_SETTINGS_MODULE=config.settings.production
py manage.py migrate
py manage.py collectstatic
```

در `config/settings/production.py` تنظیمات امن (SSL، کوکی امن و…) از قبل هست؛ `APP_ALLOWED_HOSTS` و `APP_SECRET_KEY` را در `.env` واقعی بدهید.


"""
API داخلی چت‌بات هوشمند FleetVision ↔ سامانه فرابین.

دو اندپوینت با احراز هویت توکن (هدر X-Agent-Token):
- POST /api/agent/tickets/   → ساخت تیکت از سمت چت‌بات سایت
    * مشتری به‌صورت خودکار از روی شماره تلفن ساخته/پیدا می‌شود
    * دسته‌بندی ثابت «چت‌بات»
    * ترنسکریپت گفتگو به‌عنوان «یادداشت داخلی» ثبت می‌شود
    * با هدر Idempotency-Key تکرارِ یک تیکت در retryها جلوگیری می‌شود
- GET  /api/agent/tickets/   → تیکت‌های پاسخ‌داده/بسته‌شده برای یادگیری ایجنت
    * خروجی شامل سوال مشتری و آخرین پاسخ کارشناس (بدون یادداشت‌های داخلی)

این API فقط برای ارتباط سرور-به-سرور است؛ هیچ استفاده‌ای از نشست/کوکی نمی‌کند.
"""

import json
import re
import uuid

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from apps.accounts.models import User
from apps.tickets.models import (
    Ticket,
    TicketCategory,
    TicketMessage,
    TicketStatusHistory,
)

CHATBOT_CATEGORY_NAME = "چت‌بات"
CHATBOT_CATEGORY_SLUG = "chatbot"

IDEMPOTENCY_TTL = 60 * 60 * 24  # ۲۴ ساعت

VALID_PRIORITIES = {v for v, _ in Ticket.Priority.choices}


# ==================================================
# توکن
# ==================================================

def _token_ok(request):
    expected = getattr(settings, "AGENT_API_TOKEN", "")
    if not expected:
        # توکن تنظیم نشده → API خاموش (پیش‌فرض امن)
        return False
    provided = request.headers.get("X-Agent-Token", "")
    return bool(provided) and provided == expected


def _denied():
    return JsonResponse(
        {"ok": False, "error": "توکن API نامعتبر است یا API فعال نشده است."},
        status=401,
    )


def _read_json(request):
    try:
        data = json.loads(request.body.decode("utf-8") or "{}")
        if not isinstance(data, dict):
            raise ValueError
        return data
    except (ValueError, UnicodeDecodeError):
        return None


# ==================================================
# ابزارهای کمکی
# ==================================================

_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _normalize_phone(raw):
    if not raw:
        return ""
    phone = str(raw).translate(_DIGIT_MAP)
    phone = re.sub(r"[^\d+]", "", phone)
    phone = phone.lstrip("+").replace("+", "")
    return phone


def _clean(value, max_len=4000):
    return str(value or "").strip()[:max_len]


def _get_or_create_chatbot_category():
    category, _ = TicketCategory.objects.get_or_create(
        slug=CHATBOT_CATEGORY_SLUG,
        defaults={
            "name": CHATBOT_CATEGORY_NAME,
            "description": "تیکت‌های ثبت‌شده توسط چت‌بات هوشمند در وب‌سایت",
        },
    )
    return category


def _get_or_create_customer(phone, name):
    """مشتری خودکار: بر اساس شماره تلفن؛ اگر نبود، کاربر جدید چت‌باتی."""
    phone = _normalize_phone(phone)

    if phone:
        existing = User.objects.filter(phone=phone).first()
        if existing:
            return existing, False

    username = phone or f"chat-{uuid.uuid4().hex[:10]}"

    # اگر username تصادفی تصادم کرد دوباره بساز (عملاً رخ نمی‌دهد)
    while User.objects.filter(username=username).exists():
        username = f"chat-{uuid.uuid4().hex[:10]}"

    user = User(
        username=username,
        phone=phone or None,
        first_name=_clean(name, 100),
        role=User.Role.CUSTOMER,
    )
    user.set_unusable_password()  # کاربر چت‌باتی لاگین ندارد
    user.save()
    return user, True


def _contact_block(contact_name, contact_company, contact_phone):
    parts = []
    if contact_name:
        parts.append(f"نام: {contact_name}")
    if contact_company:
        parts.append(f"شرکت: {contact_company}")
    if contact_phone:
        parts.append(f"تلفن: {contact_phone}")
    return " | ".join(parts)


# ==================================================
# اندپوینت‌ها
# ==================================================

@csrf_exempt
@require_http_methods(["GET"])
def ping(request):
    return JsonResponse({"ok": True, "service": "farabin-agent-api", "time": timezone.now().isoformat()})


@csrf_exempt
def tickets_entry(request):
    """نقطهٔ ورود واحد: POST = ثبت تیکت از چت‌بات، GET = تیکت‌های حل‌شده برای یادگیری."""
    if request.method == "POST":
        return create_ticket(request)
    if request.method == "GET":
        return resolved_tickets(request)
    return JsonResponse({"ok": False, "error": "متد مجاز نیست."}, status=405)


@csrf_exempt
@require_http_methods(["POST"])
def create_ticket(request):
    if not _token_ok(request):
        return _denied()

    data = _read_json(request)
    if data is None:
        return JsonResponse({"ok": False, "error": "بدنهٔ درخواست JSON معتبر نیست."}, status=400)

    subject = _clean(data.get("subject"), 255)
    description = _clean(data.get("description"))
    if not subject and description:
        subject = description[:80]
    if not subject or not description:
        return JsonResponse(
            {"ok": False, "error": "فیلدهای subject و description الزامی هستند."},
            status=400,
        )

    priority = _clean(data.get("priority"), 20) or Ticket.Priority.MEDIUM
    if priority not in VALID_PRIORITIES:
        priority = Ticket.Priority.MEDIUM

    contact_name = _clean(data.get("contact_name"), 100)
    contact_company = _clean(data.get("contact_company"), 150)
    contact_phone = _normalize_phone(data.get("contact_phone"))
    transcript = _clean(data.get("transcript"), 20000)

    # جلوگیری از تکرار در صورت retry (کلید یکتا از سمت ایجنت)
    idem_key = _clean(request.headers.get("Idempotency-Key"), 100)
    if idem_key:
        cached = cache.get(f"agentapi:idem:{idem_key}")
        if cached:
            return JsonResponse({"ok": True, "duplicate": True, **cached}, status=200)

    try:
        with transaction.atomic():
            category = _get_or_create_chatbot_category()
            customer, created_user = _get_or_create_customer(contact_phone, contact_name)

            ticket = Ticket.objects.create(
                subject=subject,
                description=description,
                category=category,
                customer=customer,
                priority=priority,
            )

            TicketStatusHistory.objects.create(
                ticket=ticket,
                previous_status=None,
                new_status=ticket.status,
                changed_by=None,
                note="ایجاد تیکت توسط چت‌بات هوشمند وب‌سایت",
            )

            # پیام عمومی: شرح مشکل + مشخصات تماس
            public_body = description
            block = _contact_block(contact_name, contact_company, contact_phone)
            if block:
                public_body += f"\n\n— مشخصات تماس: {block}"
            TicketMessage.objects.create(
                ticket=ticket,
                sender=customer,
                body=public_body,
            )

            # ترنسکریپت کامل مکالمه چت‌بات → یادداشت داخلی (فقط تیم پشتیبانی می‌بیند)
            if transcript:
                TicketMessage.objects.create(
                    ticket=ticket,
                    sender=customer,
                    body="ترنسکریپت گفتگوی چت‌بات:\n\n" + transcript,
                    is_internal=True,
                )

            payload = {
                "ticket_number": ticket.ticket_number,
                "ticket_id": str(ticket.id),
                "customer_created": created_user,
                "customer_username": customer.username,
            }

    except Exception as exc:  # خطای دیتابیس/اعتبارسنجی مدل
        return JsonResponse({"ok": False, "error": f"خطا در ثبت تیکت: {exc}"}, status=500)

    if idem_key:
        cache.set(f"agentapi:idem:{idem_key}", payload, IDEMPOTENCY_TTL)

    return JsonResponse({"ok": True, "duplicate": False, **payload}, status=201)


@csrf_exempt
@require_http_methods(["GET"])
def resolved_tickets(request):
    """تیکت‌های حل‌شده برای یادگیری ایجنت (فقط پیام‌های عمومی)."""
    if not _token_ok(request):
        return _denied()

    try:
        limit = min(int(request.GET.get("limit", "50")), 200)
    except ValueError:
        limit = 50

    since = request.GET.get("since", "").strip()

    qs = Ticket.objects.filter(
        status__in=[Ticket.Status.ANSWERED, Ticket.Status.CLOSED]
    ).select_related("customer", "category").order_by("-updated_at")

    if since:
        try:
            since_dt = timezone.datetime.fromisoformat(since)
            if timezone.is_naive(since_dt):
                since_dt = timezone.make_aware(since_dt)
            qs = qs.filter(updated_at__gte=since_dt)
        except ValueError:
            pass

    items = []
    for ticket in qs[:limit]:
        staff_roles = (User.Role.AGENT, User.Role.SUPERVISOR)
        msgs = [
            {
                "role": "staff" if (
                    m.sender.role in staff_roles or m.sender.is_staff
                ) else "customer",
                "body": m.body,
                "created_at": m.created_at.isoformat(),
            }
            for m in ticket.messages.filter(is_internal=False).order_by("created_at")
        ]
        staff_answer = ""
        for m in reversed(msgs):
            if m["role"] == "staff":
                staff_answer = m["body"]
                break

        items.append({
            "ticket_number": ticket.ticket_number,
            "subject": ticket.subject,
            "description": ticket.description,
            "status": ticket.status,
            "priority": ticket.priority,
            "category": ticket.category.name,
            "created_at": ticket.created_at.isoformat(),
            "updated_at": ticket.updated_at.isoformat(),
            "messages": msgs,
            "staff_answer": staff_answer,
        })

    now_iso = timezone.now().isoformat()
    return JsonResponse({"ok": True, "count": len(items), "since": since or None, "now": now_iso, "tickets": items})

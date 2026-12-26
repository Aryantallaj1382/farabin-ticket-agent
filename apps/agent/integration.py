"""اتصال مستقیم ایجنت به اپ تیکت فرابین — نسخهٔ «پروژهٔ ادغامی».

ایجنت و پنل فرابین حالا یک پروژهٔ جنگو با یک دیتابیس هستند؛ پس برخلاف نسخهٔ
قبلی، دیگر HTTP و توکن (TICKET_API_URL / TICKET_API_TOKEN) در کار نیست:

- push_ticket(ticket, transcript) → مستقیم با ORM در apps.tickets رکورد می‌سازد
- pull_resolved(since, limit)     → مستقیم تیکت‌های حل‌شده را برای یادگیری می‌خواند

امضای توابع عیناً مثل ticket_sync.py قبلی است تا service.py و دستورات مدیریتی
بدون تغییر منطقی کار کنند. توابع در خطا Exception می‌دهند؛ service.py خودش
catch می‌کند تا گفتگوی کاربر هرگز به‌خاطر خطای ثبت تیکت نشکند.
"""
import re
import uuid
from datetime import datetime

from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.tickets.models import (
    Ticket as PanelTicket,
    TicketCategory,
    TicketMessage,
    TicketStatusHistory,
)

CHATBOT_CATEGORY_NAME = "چت‌بات"
CHATBOT_CATEGORY_SLUG = "chatbot"

_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

_PRIORITY_MAP = {
    "low": PanelTicket.Priority.LOW,
    "normal": PanelTicket.Priority.MEDIUM,
    "high": PanelTicket.Priority.URGENT,
}


def enabled() -> bool:
    """در حالت ادغامی همیشه فعال است (شرط: حضور اپ تیکت فرابین)."""
    from django.apps import apps as django_apps

    return django_apps.is_installed("apps.tickets")


# ==================================================
# ابزارهای کمکی
# ==================================================

def _bug_description(ticket) -> str:
    """شرح تیکت باگ در ایجنت JSON است؛ برای پنل پشتیبانی خوانا می‌کنیم."""
    import json as _json

    labels = {
        "module": "ماژول",
        "behavior": "رفتار غیرعادی",
        "details": "جزئیات و مراحل",
        "followup": "توضیح تکمیلی کاربر",
        "verdict_answer": "نتیجهٔ عیب‌یابی اولیهٔ ایجنت",
    }
    try:
        d = _json.loads(ticket.description)
    except (ValueError, TypeError):
        return ticket.description
    if not isinstance(d, dict):
        return ticket.description
    lines = [f"{labels[k]}: {v}" for k, v in d.items() if k in labels and v]
    return "\n".join(lines) if lines else ticket.description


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
# ثبت تیکت در پنل فرابین
# ==================================================

def push_ticket(ticket, transcript: str = "") -> dict:
    """ساخت تیکت در فرابین. خروجی: {ticket_number, ticket_id} یا Exception."""
    description = (
        _bug_description(ticket) if ticket.category == "bug" else ticket.description
    )
    with transaction.atomic():
        category = _get_or_create_chatbot_category()
        customer, _created = _get_or_create_customer(ticket.phone, ticket.customer_name)

        panel = PanelTicket.objects.create(
            subject=_clean(ticket.title, 255),
            description=description or _clean(ticket.title, 255),
            category=category,
            customer=customer,
            priority=_PRIORITY_MAP.get(ticket.priority, PanelTicket.Priority.MEDIUM),
        )

        TicketStatusHistory.objects.create(
            ticket=panel,
            previous_status=None,
            new_status=panel.status,
            changed_by=None,
            note="ایجاد تیکت توسط چت‌بات هوشمند وب‌سایت",
        )

        # پیام عمومی: شرح مشکل + مشخصات تماس
        public_body = panel.description
        block = _contact_block(ticket.customer_name, ticket.company, ticket.phone)
        if block:
            public_body += f"\n\n— مشخصات تماس: {block}"
        TicketMessage.objects.create(ticket=panel, sender=customer, body=public_body)

        # ترنسکریپت کامل مکالمه → یادداشت داخلی (فقط تیم پشتیبانی می‌بیند)
        if transcript:
            TicketMessage.objects.create(
                ticket=panel,
                sender=customer,
                body="ترنسکریپت گفتگوی چت‌بات:\n\n" + _clean(transcript, 20000),
                is_internal=True,
            )

    return {"ticket_number": panel.ticket_number, "ticket_id": str(panel.id)}


# ==================================================
# یادگیری: تیکت‌های حل‌شدهٔ فرابین
# ==================================================

def pull_resolved(since: str = "", limit: int = 50) -> list:
    """تیکت‌های «پاسخ‌داده» یا «بسته‌شده» با آخرین پاسخ کارشناس (بدون یادداشت داخلی).

    شکل خروجی عیناً همان پاسخ GET /api/agent/tickets/ قبلی است تا
    دستور pull_tickets بدون تغییر کار کند.
    """
    qs = PanelTicket.objects.filter(
        status__in=[PanelTicket.Status.ANSWERED, PanelTicket.Status.CLOSED]
    ).select_related("customer", "category").order_by("-updated_at")

    since = (since or "").strip()
    if since:
        dt = None
        try:
            dt = datetime.fromisoformat(since)
        except ValueError:
            try:
                dt = datetime.strptime(since, "%Y-%m-%d")
            except ValueError:
                dt = None
        if dt is not None:
            if timezone.is_naive(dt):
                dt = timezone.make_aware(dt)
            qs = qs.filter(updated_at__gte=dt)

    staff_roles = (User.Role.AGENT, User.Role.SUPERVISOR)
    items = []
    for ticket in qs[: max(1, min(int(limit), 200))]:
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
    return items

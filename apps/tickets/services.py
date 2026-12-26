from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import (
    Ticket,
    TicketMessage,
    TicketStatusHistory,
)

from apps.accounts.models import User


# ==================================================
# CREATE TICKET
# ==================================================

@transaction.atomic
def create_ticket(
    created_by,
    subject,
    category=None,
    priority=Ticket.Priority.MEDIUM,
    first_message=None,
    description=None,
    project=None,
):
    """
    ایجاد تیکت جدید توسط مشتری
    """

    # بررسی موضوع
    if not subject or not subject.strip():
        raise ValidationError("موضوع تیکت الزامی است.")

    # بررسی نقش کاربر
    if created_by.role != User.Role.CUSTOMER:
        raise PermissionDenied(
            "فقط مشتری می‌تواند تیکت ایجاد کند."
        )

    # بررسی دسته‌بندی
    if not category:
        raise ValidationError(
            "انتخاب دسته‌بندی تیکت الزامی است."
        )

    # بررسی اولویت
    if priority not in Ticket.Priority.values:
        raise ValidationError(
            "اولویت انتخاب‌شده معتبر نیست."
        )

    # توضیحات اولیه
    ticket_description = description or first_message

    if not ticket_description or not ticket_description.strip():
        raise ValidationError(
            "توضیحات اولیه تیکت الزامی است."
        )

    ticket_description = ticket_description.strip()

    # ایجاد تیکت
    ticket = Ticket.objects.create(
        customer=created_by,
        subject=subject.strip(),
        description=ticket_description,
        category=category,
        project=project,
        priority=priority,
    )

    # ثبت تاریخچه ایجاد تیکت
    TicketStatusHistory.objects.create(
        ticket=ticket,
        previous_status=None,
        new_status=ticket.status,
        changed_by=created_by,
        note="ایجاد تیکت",
    )

    # ثبت پیام اولیه
    TicketMessage.objects.create(
        ticket=ticket,
        sender=created_by,
        body=(
            first_message.strip()
            if first_message and first_message.strip()
            else ticket_description
        ),
        is_internal=False,
    )

    return ticket


# ==================================================
# ADD TICKET MESSAGE
# ==================================================

@transaction.atomic
def add_ticket_message(
    ticket,
    sender,
    body,
    is_internal=False,
):
    """
    ارسال پیام در تیکت
    """

    # بررسی متن پیام
    if not body or not body.strip():
        raise ValidationError(
            "متن پیام نمی‌تواند خالی باشد."
        )

    # بررسی دسترسی یادداشت داخلی
    if is_internal and sender.role not in (
        User.Role.AGENT,
        User.Role.SUPERVISOR,
    ) and not sender.is_staff:
        raise PermissionDenied(
            "شما اجازه ارسال یادداشت داخلی ندارید."
        )

    # بررسی دسترسی مشتری
    if sender.role == User.Role.CUSTOMER:

        if ticket.customer_id != sender.id:
            raise PermissionDenied(
                "شما به این تیکت دسترسی ندارید."
            )

        if ticket.status == Ticket.Status.CLOSED:
            raise ValidationError(
                "این تیکت بسته شده است."
            )

    # ایجاد پیام
    message = TicketMessage.objects.create(
        ticket=ticket,
        sender=sender,
        body=body.strip(),
        is_internal=is_internal,
    )

    return message


# ==================================================
# CHANGE TICKET STATUS
# ==================================================

@transaction.atomic
def change_ticket_status(
    ticket,
    new_status,
    changed_by,
    note="",
):
    """
    تغییر وضعیت تیکت همراه با ثبت تاریخچه
    """

    # بررسی اعتبار وضعیت
    if new_status not in Ticket.Status.values:
        raise ValidationError(
            "وضعیت انتخاب‌شده معتبر نیست."
        )

    # جلوگیری از ثبت تغییر تکراری
    if ticket.status == new_status:
        return ticket

    previous_status = ticket.status

    ticket.status = new_status

    # مدیریت تاریخ بسته شدن تیکت
    if new_status == Ticket.Status.CLOSED:
        ticket.closed_at = timezone.now()
    else:
        ticket.closed_at = None

    ticket.save(
        update_fields=[
            "status",
            "closed_at",
            "updated_at",
        ]
    )

    # ثبت تاریخچه تغییر وضعیت
    TicketStatusHistory.objects.create(
        ticket=ticket,
        previous_status=previous_status,
        new_status=new_status,
        changed_by=changed_by,
        note=note,
    )

    return ticket


# ==================================================
# ASSIGN TICKET
# ==================================================

@transaction.atomic
def assign_ticket(ticket, agent):
    """
    اختصاص تیکت به کارشناس پشتیبانی
    """

    if (
        agent.role != User.Role.AGENT
        or not agent.is_active
    ):
        raise ValidationError(
            "کارشناس انتخاب‌شده معتبر نیست."
        )

    ticket.assigned_to = agent

    ticket.save(
        update_fields=[
            "assigned_to",
            "updated_at",
        ]
    )

    return ticket

import uuid

from django.db import models
from django.conf import settings


# ==================================================
# TICKET CATEGORY
# ==================================================

class TicketCategory(models.Model):

    objects = None
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    name = models.CharField(
        max_length=150,
        verbose_name="نام دسته‌بندی"
    )

    slug = models.SlugField(
        max_length=180,
        unique=True,
        verbose_name="شناسه"
    )

    description = models.TextField(
        blank=True,
        null=True,
        verbose_name="توضیحات"
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="فعال"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    class Meta:
        verbose_name = "دسته‌بندی تیکت"
        verbose_name_plural = "دسته‌بندی تیکت‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name


# ==================================================
# PROJECT
# ==================================================

class Project(models.Model):

    objects = None
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )

    name = models.CharField(
        max_length=150,
        verbose_name="نام پروژه"
    )



    slug = models.SlugField(
        max_length=180,
        unique=True,
        verbose_name="شناسه پروژه"
    )

    description = models.TextField(
        blank=True,
        null=True,
        verbose_name="توضیحات"
    )
    website = models.URLField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name="آدرس سایت"
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="فعال"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ایجاد"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    class Meta:
        verbose_name = "پروژه"
        verbose_name_plural = "پروژه‌ها"
        ordering = ["name"]

    def __str__(self):
        return self.name

# ==================================================
# TICKET
# ==================================================

class Ticket(models.Model):

    class Status(models.TextChoices):
        OPEN = "open", "باز"
        IN_PROGRESS = "in_progress", "در حال بررسی"
        WAITING = "waiting", "منتظر پاسخ مشتری"
        ANSWERED = "answered", "پاسخ داده شده"
        CLOSED = "closed", "بسته شده"

    class Priority(models.TextChoices):
        LOW = "low", "کم"
        MEDIUM = "medium", "متوسط"
        HIGH = "high", "زیاد"
        URGENT = "urgent", "فوری"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False
    )
    ticket_number = models.CharField(
        max_length=30,
        unique=True,
        blank=True,
        verbose_name="شماره تیکت"
    )

    subject = models.CharField(
        max_length=255,
        verbose_name="موضوع"
    )

    description = models.TextField(
        verbose_name="توضیحات اولیه"
    )

    category = models.ForeignKey(
        TicketCategory,
        on_delete=models.PROTECT,
        related_name="tickets",
        verbose_name="دسته‌بندی"
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.PROTECT,
        related_name="tickets",
        null=True,
        blank=True,
        verbose_name="پروژه"
    )

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="customer_tickets",
        verbose_name="مشتری"
    )

    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tickets",
        verbose_name="کارشناس مسئول"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
        verbose_name="وضعیت"
    )

    priority = models.CharField(
        max_length=20,
        choices=Priority.choices,
        default=Priority.MEDIUM,
        verbose_name="اولویت"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ثبت"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    closed_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="تاریخ بسته شدن"
    )

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            from django.utils import timezone

            date = timezone.localdate().strftime("%Y%m%d")
            self.ticket_number = f"TKT-{date}-{uuid.uuid4().hex[:8].upper()}"

        super().save(*args, **kwargs)

    class Meta:
        verbose_name = "تیکت"
        verbose_name_plural = "تیکت‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.ticket_number} - {self.subject}"

# ==================================================
# TICKET MESSAGE
# ==================================================

class TicketMessage(models.Model):

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="messages",
        verbose_name="تیکت"
    )

    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="ticket_messages",
        verbose_name="فرستنده"
    )

    body = models.TextField(
        verbose_name="متن پیام"
    )

    is_internal = models.BooleanField(
        default=False,
        verbose_name="یادداشت داخلی"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ارسال"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین ویرایش"
    )

    class Meta:
        verbose_name = "پیام تیکت"
        verbose_name_plural = "پیام‌های تیکت"
        ordering = ["created_at"]

        indexes = [
            models.Index(
                fields=["ticket", "created_at"]
            )
        ]

    def __str__(self):
        return f"Message #{self.pk}"


# ==================================================
# TICKET ATTACHMENT
# ==================================================

class TicketAttachment(models.Model):

    message = models.ForeignKey(
        TicketMessage,
        on_delete=models.CASCADE,
        related_name="attachments",
        verbose_name="پیام"
    )

    file = models.FileField(
        upload_to="tickets/attachments/%Y/%m/",
        verbose_name="فایل"
    )

    original_name = models.CharField(
        max_length=255,
        blank=True,
        verbose_name="نام اصلی فایل"
    )

    uploaded_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ بارگذاری"
    )

    class Meta:
        verbose_name = "پیوست تیکت"
        verbose_name_plural = "پیوست‌های تیکت"

    def __str__(self):
        return self.original_name or str(self.file.name)


# ==================================================
# TICKET STATUS HISTORY
# ==================================================

class TicketStatusHistory(models.Model):

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="status_history",
        verbose_name="تیکت"
    )

    previous_status = models.CharField(
        max_length=30,
        choices=Ticket.Status.choices,
        null=True,
        blank=True,
        verbose_name="وضعیت قبلی"
    )

    new_status = models.CharField(
        max_length=30,
        choices=Ticket.Status.choices,
        verbose_name="وضعیت جدید"
    )

    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="ticket_status_changes",
        verbose_name="تغییردهنده"
    )

    note = models.TextField(
        blank=True,
        verbose_name="توضیحات"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ تغییر"
    )

    class Meta:
        verbose_name = "تاریخچه وضعیت"
        verbose_name_plural = "تاریخچه وضعیت‌ها"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.ticket_id}: {self.new_status}"
# ==================================================
# TICKET REFERRAL
# ==================================================

class TicketReferral(models.Model):

    ticket = models.ForeignKey(
        Ticket,
        on_delete=models.CASCADE,
        related_name="referrals",
        verbose_name="تیکت"
    )

    referred_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_ticket_referrals",
        verbose_name="ارجاع به کارمند"
    )

    referred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_ticket_referrals",
        verbose_name="ارجاع‌دهنده"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ارجاع"
    )

    class Meta:
        verbose_name = "ارجاع تیکت"
        verbose_name_plural = "ارجاعات تیکت"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["ticket", "referred_to"],
                name="unique_ticket_referral"
            )
        ]

    def __str__(self):
        return f"{self.ticket.ticket_number} → {self.referred_to}"
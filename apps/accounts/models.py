from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    class Role(models.TextChoices):
        CUSTOMER = "customer", "مشتری"
        AGENT = "agent", "کارشناس پشتیبانی"
        SUPERVISOR = "supervisor", "سرپرست پشتیبانی"
        EMPLOYEE = "employee", "کارمند شرکت"

    phone = models.CharField(
        max_length=20,
        unique=True,
        null=True,
        blank=True,
        verbose_name="شماره موبایل"
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.CUSTOMER,
        verbose_name="نقش کاربر"
    )

    avatar = models.ImageField(
        upload_to="users/avatars/",
        null=True,
        blank=True,
        verbose_name="تصویر پروفایل"
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="تاریخ ثبت‌نام"
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین بروزرسانی"
    )

    groups = models.ManyToManyField(
        "auth.Group",
        related_name="farabin_users",
        blank=True,
        verbose_name="گروه‌ها"
    )

    user_permissions = models.ManyToManyField(
        "auth.Permission",
        related_name="farabin_users",
        blank=True,
        verbose_name="دسترسی‌ها"
    )

    class Meta:
        db_table = "users"
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"
        ordering = ["-date_joined"]

    def __str__(self):
        return f"{self.get_full_name() or self.username}"
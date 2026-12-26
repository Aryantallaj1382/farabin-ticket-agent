
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):

    # ==================================================
    # LIST DISPLAY
    # ==================================================

    list_display = (
        "id",
        "username",
        "first_name",
        "last_name",
        "email",
        "phone",
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
        "date_joined",
    )

    list_display_links = (
        "id",
        "username",
    )

    # ==================================================
    # FILTERS
    # ==================================================

    list_filter = (
        "role",
        "is_active",
        "is_staff",
        "is_superuser",
        "is_superuser",
        "date_joined",
        "last_login",
    )

    # ==================================================
    # SEARCH
    # ==================================================

    search_fields = (
        "username",
        "first_name",
        "last_name",
        "email",
        "phone",
    )

    ordering = ("-date_joined",)

    list_per_page = 25

    # ==================================================
    # EDIT USER
    # ==================================================

    fieldsets = (
        ("اطلاعات ورود", {
            "fields": (
                "username",
                "password",
            )
        }),

        ("اطلاعات شخصی", {
            "fields": (
                "first_name",
                "last_name",
                "email",
                "phone",
                "avatar",
            )
        }),

        ("سطح دسترسی", {
            "fields": (
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            )
        }),

        ("اطلاعات زمانی", {
            "fields": (
                "last_login",
                "date_joined",
                "created_at",
                "updated_at",
            )
        }),
    )

    # ==================================================
    # ADD USER
    # ==================================================

    add_fieldsets = (
        ("اطلاعات ورود", {
            "classes": ("wide",),
            "fields": (
                "username",
                "password1",
                "password2",
            ),
        }),

        ("اطلاعات شخصی", {
            "classes": ("wide",),
            "fields": (
                "first_name",
                "last_name",
                "email",
                "phone",
                "avatar",
            ),
        }),

        ("سطح دسترسی", {
            "classes": ("wide",),
            "fields": (
                "role",
                "is_active",
                "is_staff",
                "is_superuser",
                "groups",
                "user_permissions",
            ),
        }),
    )

    # ==================================================
    # READ ONLY
    # ==================================================

    readonly_fields = (
        "last_login",
        "date_joined",
        "created_at",
        "updated_at",
    )

    # ==================================================
    # FIELD LABELS
    # ==================================================

    def get_fieldsets(self, request, obj=None):
        return super().get_fieldsets(request, obj)

    def get_queryset(self, request):
        return super().get_queryset(request).order_by("-date_joined")

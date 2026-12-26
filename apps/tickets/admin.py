
from django.contrib import admin

from .models import (
    Project,
    TicketCategory,
    Ticket,
    TicketMessage,
    TicketAttachment,
    TicketStatusHistory,
    TicketReferral,
)


# ==================================================
# PROJECT ADMIN
# ==================================================

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "slug",
        "is_active",
        "created_at",
        "updated_at",
    )

    list_display_links = ("name",)

    list_filter = (
        "is_active",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "name",
        "slug",
        "description",
    )

    ordering = ("-created_at",)

    list_editable = ("is_active",)

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        ("اطلاعات پروژه", {
            "fields": (
                "id",
                "name",
                "slug",
                "description",
                "is_active",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


# ==================================================
# TICKET CATEGORY ADMIN
# ==================================================

@admin.register(TicketCategory)
class TicketCategoryAdmin(admin.ModelAdmin):

    list_display = (
        "name",
        "slug",
        "is_active",
        "created_at",
        "updated_at",
    )

    list_display_links = ("name",)

    list_filter = (
        "is_active",
        "created_at",
    )

    search_fields = (
        "name",
        "slug",
        "description",
    )

    ordering = ("-created_at",)

    list_editable = ("is_active",)

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )

    fieldsets = (
        ("اطلاعات دسته‌بندی", {
            "fields": (
                "id",
                "name",
                "slug",
                "description",
                "is_active",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


# ==================================================
# TICKET MESSAGE INLINE
# ==================================================

class TicketMessageInline(admin.TabularInline):

    model = TicketMessage
    extra = 0

    fields = (
        "sender",
        "body",
        "is_internal",
        "created_at",
    )

    readonly_fields = (
        "sender",
        "body",
        "is_internal",
        "created_at",
    )

    show_change_link = True


# ==================================================
# TICKET ADMIN
# ==================================================

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):

    list_display = (
        "ticket_number",
        "subject",
        "customer",
        "project",
        "category",
        "assigned_to",
        "status",
        "priority",
        "created_at",
        "updated_at",
    )

    list_display_links = (
        "ticket_number",
        "subject",
    )

    list_filter = (
        "status",
        "priority",
        "project",
        "category",
        "created_at",
        "updated_at",
    )

    search_fields = (
        "ticket_number",
        "subject",
        "description",
        "customer__username",
        "customer__phone",
        "assigned_to__username",
        "project__name",
        "category__name",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "ticket_number",
        "created_at",
        "updated_at",
        "closed_at",
    )

    autocomplete_fields = (
        "customer",
        "assigned_to",
        "category",
        "project",
    )

    fieldsets = (
        ("اطلاعات اصلی تیکت", {
            "fields": (
                "id",
                "ticket_number",
                "subject",
                "description",
            )
        }),
        ("ارتباطات", {
            "fields": (
                "customer",
                "project",
                "category",
                "assigned_to",
            )
        }),
        ("وضعیت و اولویت", {
            "fields": (
                "status",
                "priority",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "created_at",
                "updated_at",
                "closed_at",
            )
        }),
    )

    inlines = [TicketMessageInline]


# ==================================================
# TICKET MESSAGE ADMIN
# ==================================================

@admin.register(TicketMessage)
class TicketMessageAdmin(admin.ModelAdmin):

    list_display = (
        "ticket",
        "sender",
        "is_internal",
        "created_at",
        "updated_at",
    )

    list_display_links = ("ticket",)

    list_filter = (
        "is_internal",
        "created_at",
    )

    search_fields = (
        "ticket__ticket_number",
        "ticket__subject",
        "sender__username",
        "sender__phone",
        "body",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "created_at",
        "updated_at",
    )

    autocomplete_fields = (
        "ticket",
        "sender",
    )

    fieldsets = (
        ("اطلاعات پیام", {
            "fields": (
                "id",
                "ticket",
                "sender",
                "body",
                "is_internal",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "created_at",
                "updated_at",
            )
        }),
    )


# ==================================================
# TICKET ATTACHMENT ADMIN
# ==================================================

@admin.register(TicketAttachment)
class TicketAttachmentAdmin(admin.ModelAdmin):

    list_display = (
        "message",
        "original_name",
        "uploaded_at",
    )

    list_display_links = ("original_name",)

    list_filter = (
        "uploaded_at",
    )

    search_fields = (
        "original_name",
        "message__body",
        "message__ticket__ticket_number",
    )

    ordering = ("-uploaded_at",)

    readonly_fields = (
        "id",
        "uploaded_at",
    )

    autocomplete_fields = (
        "message",
    )

    fieldsets = (
        ("اطلاعات فایل", {
            "fields": (
                "id",
                "message",
                "file",
                "original_name",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "uploaded_at",
            )
        }),
    )


# ==================================================
# TICKET STATUS HISTORY ADMIN
# ==================================================

@admin.register(TicketStatusHistory)
class TicketStatusHistoryAdmin(admin.ModelAdmin):

    list_display = (
        "ticket",
        "previous_status",
        "new_status",
        "changed_by",
        "created_at",
    )

    list_display_links = ("ticket",)

    list_filter = (
        "previous_status",
        "new_status",
        "created_at",
    )

    search_fields = (
        "ticket__ticket_number",
        "ticket__subject",
        "changed_by__username",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "ticket",
        "previous_status",
        "new_status",
        "changed_by",
        "created_at",
    )

    fieldsets = (
        ("اطلاعات تغییر وضعیت", {
            "fields": (
                "id",
                "ticket",
                "previous_status",
                "new_status",
                "changed_by",
            )
        }),
        ("اطلاعات زمانی", {
            "fields": (
                "created_at",
            )
        }),
    )


# ==================================================
# TICKET REFERRAL ADMIN
# ==================================================

@admin.register(TicketReferral)
class TicketReferralAdmin(admin.ModelAdmin):

    list_display = (
        "ticket",
        "referred_to",
        "referred_by",
        "created_at",
    )

    list_display_links = ("ticket",)

    list_filter = (
        "created_at",
    )

    search_fields = (
        "ticket__ticket_number",
        "ticket__subject",
        "referred_to__username",
        "referred_by__username",
    )

    ordering = ("-created_at",)

    readonly_fields = (
        "id",
        "created_at",
    )

    autocomplete_fields = (
        "ticket",
        "referred_to",
        "referred_by",
    )

from django.contrib import admin

from .models import Conversation, FAQ, KnowledgeChunk, KnowledgeDoc, Message, QALog, Ticket, UnansweredQuestion

# site_header/site_title در config/urls.py (پنل مدیریت فرابین) تنظیم می‌شود


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("code", "category", "title", "customer_name", "phone", "status", "priority", "created_at")
    list_filter = ("category", "status", "priority")
    search_fields = ("title", "customer_name", "company", "phone", "description")
    readonly_fields = ("created_at",)


@admin.register(FAQ)
class FAQAdmin(admin.ModelAdmin):
    list_display = ("question", "source", "active", "created_at")
    search_fields = ("question", "answer")


@admin.register(UnansweredQuestion)
class UnansweredAdmin(admin.ModelAdmin):
    list_display = ("question", "resolved", "created_at")
    list_filter = ("resolved",)


@admin.register(QALog)
class QALogAdmin(admin.ModelAdmin):
    list_display = ("question", "created_at")


@admin.register(Conversation)
class ConversationAdmin(admin.ModelAdmin):
    list_display = ("id", "session_key", "flow", "step", "updated_at")


admin.site.register(Message)
admin.site.register(KnowledgeDoc)
admin.site.register(KnowledgeChunk)

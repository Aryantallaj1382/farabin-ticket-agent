from django.apps import AppConfig


class AgentConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.agent"
    label = "agent"  # حفظ لیبل قدیمی → جداول و مهاجرت‌ها بدون تغییر می‌مانند
    verbose_name = "دستیار پشتیبانی FleetVision"


from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static


admin.site.site_header = "پنل مدیریت فرابین"
admin.site.site_title = "Farabin Admin"
admin.site.index_title = "مدیریت سامانه پشتیبانی"

urlpatterns = [
    path("admin/", admin.site.urls),
    # API قدیمی چت‌بات (اختیاری — در حالت ادغامی استفاده نمی‌شود؛ فقط اگر
    # AGENT_API_TOKEN در .env تنظیم شود پاسخ می‌دهد)
    path("api/agent/", include("apps.ai_agent.urls")),
    # دستیار پشتیبانی FleetVision (ادغام‌شده): صفحه چت، ویجت و API گفتگو
    #   /            صفحه چت (همان محتوای iframe ویجت)
    #   /chat/       آدرس iframe ویجت
    #   /api/chat/   POST پیام کاربر
    #   /api/reset/  POST شروع گفتگوی جدید
    path("", include("apps.agent.urls")),
    path("tickets/", include("apps.tickets.urls")),

    path("dashboard/", include("apps.dashboard.urls")),
    # پورتال مشتری موقتاً غیرفعال است: ویوهای اپ tickets با مدل فعلی هماهنگ نیستند
    # (فیلدهای created_by/public_id در مدل وجود ندارد) و ثبت تیکت مشتری از مسیر
    # چت‌بات انجام می‌شود. پس از رفع هماهنگی، خط زیر دوباره فعال شود:
    # path("tickets/", include("apps.tickets.urls")),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )

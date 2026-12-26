from django.urls import path

from . import views

urlpatterns = [
    path("", views.chat_page, name="chat_page"),
    path("chat/", views.chat_page, name="chat_page_alias"),  # آدرس iframe ویجت
    path("api/chat/", views.api_chat, name="api_chat"),
    path("api/reset/", views.api_reset, name="api_reset"),
]

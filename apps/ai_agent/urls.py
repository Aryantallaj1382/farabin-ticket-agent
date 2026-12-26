from django.urls import path

from . import api

app_name = "ai_agent"

urlpatterns = [
    path("ping/", api.ping, name="ping"),
    path("tickets/", api.tickets_entry, name="tickets"),
]

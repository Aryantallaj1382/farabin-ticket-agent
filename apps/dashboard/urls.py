from django.urls import path
from . import views

app_name = "dashboard"

urlpatterns = [
    path("", views.dashboard, name="index"),

    path("tickets/", views.ticket_list, name="tickets"),
    path("tickets/<uuid:pk>/", views.ticket_detail, name="ticket_detail"),

    path(
        "referred-tickets/",
        views.referred_tickets,
        name="referred_tickets"
    ),
]
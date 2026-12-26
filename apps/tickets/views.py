
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied

from .models import Ticket
from .forms import TicketCreateForm, TicketMessageForm
from .services import create_ticket, add_ticket_message


@login_required
def ticket_list(request):
    tickets = Ticket.objects.filter(
        customer=request.user
    ).select_related(
        "category",
        "assigned_to"
    )

    return render(request, "tickets/ticket_list.html", {
        "tickets": tickets,
    })


@login_required
def ticket_create(request):
    if request.user.role != "customer":
        raise PermissionDenied

    if request.method == "POST":
        form = TicketCreateForm(request.POST)

        if form.is_valid():
            ticket = create_ticket(
                created_by=request.user,
                subject=form.cleaned_data["subject"],
                category=form.cleaned_data["category"],
                priority=form.cleaned_data["priority"],
                first_message=form.cleaned_data["first_message"],
            )

            return redirect(
                "tickets:ticket_detail",
                public_id=ticket.public_id
            )
    else:
        form = TicketCreateForm()

    return render(request, "tickets/ticket_create.html", {
        "form": form,
    })


@login_required
def ticket_detail(request, public_id):
    ticket = get_object_or_404(
        Ticket.objects.select_related(
            "customer",
            "assigned_to",
            "category"
        ).prefetch_related("messages__sender"),
        public_id=public_id,
    )

    is_staff_user = (
        request.user.role in ("agent", "supervisor")
        or request.user.is_staff
    )

    if ticket.customer_id != request.user.id and not is_staff_user:
        raise PermissionDenied

    messages = ticket.messages.all()

    if not is_staff_user:
        messages = messages.filter(is_internal=False)

    if request.method == "POST":
        form = TicketMessageForm(request.POST)

        if form.is_valid():
            add_ticket_message(
                ticket=ticket,
                sender=request.user,
                body=form.cleaned_data["body"],
            )

            return redirect(
                "tickets:ticket_detail",
                public_id=ticket.public_id
            )
    else:
        form = TicketMessageForm()

    return render(request, "tickets/ticket_detail.html", {
        "ticket": ticket,
        "messages": messages,
        "form": form,
    })

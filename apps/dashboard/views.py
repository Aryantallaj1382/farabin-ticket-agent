
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from apps.tickets.models import TicketReferral
from django.shortcuts import render
from apps.tickets.models import (
    Ticket,
    TicketMessage,
    TicketAttachment,
    TicketStatusHistory,
    TicketReferral,
)
from apps.tickets.models import Project
from apps.tickets.models import (
    Ticket,
    TicketMessage,
    TicketAttachment,
    TicketStatusHistory,
    TicketReferral,
    TicketCategory,
)
from apps.tickets.models import (
    Ticket,
    TicketCategory,
    Project,
)
from apps.tickets.models import Ticket


User = get_user_model()


@staff_member_required(login_url="/admin/login/")
def dashboard(request):

    tickets = Ticket.objects.all()
    projects = Project.objects.filter(
        is_active=True
    ).order_by("name")
    context = {
        "projects": projects,
        "total_tickets": tickets.count(),

        "open_tickets": tickets.filter(
            status=Ticket.Status.OPEN
        ).count(),

        "in_progress_tickets": tickets.filter(
            status=Ticket.Status.IN_PROGRESS
        ).count(),

        "waiting_tickets": tickets.filter(
            status=Ticket.Status.WAITING
        ).count(),

        "closed_tickets": tickets.filter(
            status=Ticket.Status.CLOSED
        ).count(),

        "total_customers": User.objects.filter(
            role=User.Role.CUSTOMER
        ).count(),

        "total_agents": User.objects.filter(
            role=User.Role.AGENT
        ).count(),

        "recent_tickets": tickets.select_related(
            "customer",
            "assigned_to",
            "category"
        ).order_by("-created_at")[:10],
    }

    return render(request, "dashboard/index.html", context)
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import render

from apps.tickets.models import Ticket



@staff_member_required(login_url="/admin/login/")
def ticket_list(request):

    tickets = Ticket.objects.select_related(
        "customer",
        "assigned_to",
        "category",
    ).all()

    # جستجو
    search = request.GET.get("search", "").strip()

    if search:
        tickets = tickets.filter(
            Q(ticket_number__icontains=search) |
            Q(subject__icontains=search) |
            Q(customer__username__icontains=search) |
            Q(customer__phone__icontains=search)
        )

    # فیلتر وضعیت
    status = request.GET.get("status", "")

    if status:
        tickets = tickets.filter(status=status)

    # فیلتر اولویت
    priority = request.GET.get("priority", "")

    if priority:
        tickets = tickets.filter(priority=priority)

    # فیلتر دسته‌بندی
    category = request.GET.get("category", "")

    if category:
        tickets = tickets.filter(category_id=category)

    # فیلتر پروژه
    project = request.GET.get("project", "")

    if project:
        tickets = tickets.filter(project_id=project)
    # مرتب‌سازی
    tickets = tickets.order_by("-created_at")

    # صفحه‌بندی
    paginator = Paginator(tickets, 15)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        "selected_project": project,
        "project_choices": Project.objects.filter(
            is_active=True
        ).order_by("name"),
        "page_obj": page_obj,
        "tickets": page_obj.object_list,
        "search": search,
        "selected_status": status,
        "selected_priority": priority,
        "selected_category": category,
        "status_choices": Ticket.Status.choices,
        "priority_choices": Ticket.Priority.choices,
        "category_choices": TicketCategory.objects.filter(
            is_active=True
        ).order_by("name"),
        "total_tickets": paginator.count,
    }

    return render(request, "dashboard/tickets/list.html", context)



from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.tickets.models import (
    Ticket,
    TicketMessage,
    TicketAttachment,
    TicketStatusHistory,
)


@staff_member_required(login_url="/admin/login/")
def ticket_detail(request, pk):

    ticket = get_object_or_404(
        Ticket.objects.select_related(
            "customer",
            "assigned_to",
            "category",
        ),
        pk=pk,
    )
    employees = User.objects.filter(
        role=User.Role.EMPLOYEE,
        is_active=True
    ).order_by("first_name", "last_name")

    if request.method == "POST":

        action = request.POST.get("action")
        if action == "refer_ticket":

            if request.user.role not in [
                User.Role.AGENT,
                User.Role.SUPERVISOR,
            ]:
                messages.error(request, "شما اجازه ارجاع تیکت را ندارید.")
                return redirect("dashboard:ticket_detail", pk=ticket.pk)

            employee_ids = request.POST.getlist("employees")

            selected_employees = User.objects.filter(
                id__in=employee_ids,
                role=User.Role.EMPLOYEE,
                is_active=True
            )

            if not selected_employees.exists():
                messages.error(request, "حداقل یک کارمند را انتخاب کنید.")
                return redirect("dashboard:ticket_detail", pk=ticket.pk)

            with transaction.atomic():
                for employee in selected_employees:
                    TicketReferral.objects.get_or_create(
                        ticket=ticket,
                        referred_to=employee,
                        defaults={
                            "referred_by": request.user
                        }
                    )

            messages.success(request, "تیکت با موفقیت ارجاع داده شد.")
            return redirect("dashboard:ticket_detail", pk=ticket.pk)
        # ارسال پیام
        if action == "send_message":

            body = request.POST.get("body", "").strip()
            is_internal = request.POST.get("is_internal") == "on"
            uploaded_files = request.FILES.getlist("attachments")

            if not body and not uploaded_files:
                messages.error(request, "متن پیام یا فایل پیوست الزامی است.")
                return redirect("dashboard:ticket_detail", pk=ticket.pk)

            with transaction.atomic():

                message = TicketMessage.objects.create(
                    ticket=ticket,
                    sender=request.user,
                    body=body,
                    is_internal=is_internal,
                )

                for uploaded_file in uploaded_files:
                    TicketAttachment.objects.create(
                        message=message,
                        file=uploaded_file,
                        original_name=uploaded_file.name,
                    )

            messages.success(request, "پیام با موفقیت ارسال شد.")

            return redirect("dashboard:ticket_detail", pk=ticket.pk)

        # تغییر وضعیت
        elif action == "change_status":

            new_status = request.POST.get("status")
            note = request.POST.get("note", "").strip()

            valid_statuses = dict(Ticket.Status.choices)

            if new_status not in valid_statuses:
                messages.error(request, "وضعیت انتخاب‌شده معتبر نیست.")
                return redirect("dashboard:ticket_detail", pk=ticket.pk)

            if new_status == ticket.status:
                messages.info(request, "وضعیت تیکت تغییری نکرد.")
                return redirect("dashboard:ticket_detail", pk=ticket.pk)

            previous_status = ticket.status

            with transaction.atomic():

                TicketStatusHistory.objects.create(
                    ticket=ticket,
                    previous_status=previous_status,
                    new_status=new_status,
                    changed_by=request.user,
                    note=note,
                )

                ticket.status = new_status

                if new_status == Ticket.Status.CLOSED:
                    ticket.closed_at = timezone.now()
                else:
                    ticket.closed_at = None

                ticket.save(update_fields=[
                    "status",
                    "closed_at",
                    "updated_at",
                ])

            messages.success(request, "وضعیت تیکت با موفقیت تغییر کرد.")

            return redirect("dashboard:ticket_detail", pk=ticket.pk)

    # دریافت پیام‌ها و فایل‌های پیوست
    ticket_messages = ticket.messages.select_related(
        "sender"
    ).prefetch_related(
        "attachments"
    ).order_by("created_at")

    status_history = ticket.status_history.select_related(
        "changed_by"
    ).order_by("-created_at")

    context = {
        "employees": employees,
        "referrals": ticket.referrals.select_related(
            "referred_to",
            "referred_by"
        ).all(),
        "ticket": ticket,
        "ticket_messages": ticket_messages,
        "status_history": status_history,
        "status_choices": Ticket.Status.choices,
    }

    return render(
        request,
        "dashboard/tickets/detail.html",
        context,
    )

@login_required(login_url="/admin/login/")
def referred_tickets(request):

    if request.user.role != User.Role.EMPLOYEE:
        messages.error(request, "شما اجازه دسترسی به این صفحه را ندارید.")
        return redirect("dashboard:index")

    referrals = TicketReferral.objects.filter(
        referred_to=request.user
    ).select_related(
        "ticket",
        "ticket__customer",
        "ticket__category",
        "ticket__assigned_to",
    )

    tickets = Ticket.objects.filter(
        referrals__in=referrals
    ).distinct().order_by("-created_at")

    paginator = Paginator(tickets, 15)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "tickets": page_obj.object_list,
        "total_tickets": paginator.count,
    }

    return render(
        request,
        "dashboard/tickets/referred_list.html",
        context
    )
"""ارسال مجدد تیکت‌های هنوز‌نرفته به فرابین (pending/failed).

مثال:
    python manage.py sync_tickets            # همهٔ تیکت‌های ناقص
    python manage.py sync_tickets --limit 20
"""
from django.core.management.base import BaseCommand

from apps.agent.models import Ticket
from apps.agent.integration import enabled, push_ticket


class Command(BaseCommand):
    help = "همگام‌سازی تیکت‌های لوکال ایجنت با پنل فرابین"

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        if not enabled():
            self.stdout.write(self.style.WARNING(
                "اپ تیکت فرابین در INSTALLED_APPS فعال نیست — همگام‌سازی غیرفعال است."
            ))
            return

        qs = Ticket.objects.filter(
            sync_status__in=["pending", "failed"]
        ).order_by("-id")[: options["limit"]]

        ok = fail = 0
        for ticket in qs:
            transcript = ""
            if ticket.conversation:
                transcript = "\n".join(
                    f"{'کاربر' if m.role == 'user' else 'دستیار'}: {m.content}"
                    for m in ticket.conversation.messages.all()
                )
            try:
                res = push_ticket(ticket, transcript=transcript)
                ticket.remote_ticket_number = res.get("ticket_number", "")
                ticket.sync_status = "synced"
                ticket.save(update_fields=["remote_ticket_number", "sync_status"])
                ok += 1
                self.stdout.write(self.style.SUCCESS(
                    f"{ticket.code} → {ticket.remote_ticket_number or 'OK'}"
                ))
            except Exception as exc:
                ticket.sync_status = "failed"
                ticket.save(update_fields=["sync_status"])
                fail += 1
                self.stdout.write(self.style.ERROR(f"{ticket.code} → {exc}"))

        self.stdout.write(self.style.SUCCESS(f"ارسال‌شده: {ok} — ناموفق: {fail}"))

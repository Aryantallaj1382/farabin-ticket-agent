"""یادگیری ایجنت از تیکت‌های حل‌شدهٔ فرابین.

هر تیکت «پاسخ‌داده» یا «بسته‌شده» که کارشناس به آن پیام داده، به‌صورت یک
FAQ غیرفعال (active=False) در ایجنت ذخیره می‌شود. بعد از تایید شما در
/admin (تیک‌زدن فیلد active)، ایجنت از دفعهٔ بعد با همان پاسخ جواب می‌دهد.

مثال:
    python manage.py pull_tickets
    python manage.py pull_tickets --since 2026-12-01 --limit 100
"""
from django.core.management.base import BaseCommand

from apps.agent.models import FAQ
from apps.agent.integration import enabled, pull_resolved


class Command(BaseCommand):
    help = "دریافت تیکت‌های حل‌شدهٔ فرابین و ساخت FAQ غیرفعال برای تایید ادمین"

    def add_arguments(self, parser):
        parser.add_argument("--since", default="", help="YYYY-MM-DD یا ISO datetime")
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        if not enabled():
            self.stdout.write(self.style.WARNING(
                "اپ تیکت فرابین در INSTALLED_APPS فعال نیست — یادگیری غیرفعال است."
            ))
            return

        try:
            tickets = pull_resolved(since=options["since"].strip(), limit=options["limit"])
        except Exception as exc:
            self.stdout.write(self.style.ERROR(f"دریافت از فرابین ناموفق: {exc}"))
            return

        import re as _re

        created = updated = skipped = 0
        for t in tickets:
            subject = (t.get("subject") or "").strip()
            # موضوع تیکت‌های باگ ایجنت «باگ در «ماژول»: شرح» است؛ برای سوال FAQ
            # فقط بخش شرح را نگه می‌داریم (سوال‌گونه‌تر و قابل‌جست‌وجوتر)
            m = _re.match(r"^باگ در «[^»]+»:\s*(.+)$", subject)
            if m:
                subject = m.group(1).strip()
            answer = (t.get("staff_answer") or "").strip()
            if not subject or not answer:
                skipped += 1
                continue

            question = subject[:300]
            # تطابق با FAQهای یادگرفتهٔ قبلی حتی اگر پیشوند موضوع تیکت تغییر کرده باشد
            existing = (
                FAQ.objects.filter(source="learned", question__icontains=subject[:100]).first()
                if len(subject) >= 20
                else None
            )
            if existing is not None:
                faq, is_new = existing, False
            else:
                faq, is_new = FAQ.objects.get_or_create(
                    question=question,
                    defaults={
                        "answer": answer,
                        "source": "learned",
                        "active": False,  # تا تایید ادمین در /admin غیرفعال می‌ماند
                    },
                )
            if is_new:
                created += 1
            elif not faq.active and faq.answer.strip() != answer:
                # پاسخ کارشناس ممکن است بهتر شده باشد — به‌روزرسانی پیشنهاد
                faq.answer = answer
                faq.save(update_fields=["answer"])
                updated += 1
            else:
                skipped += 1

        self.stdout.write(self.style.SUCCESS(
            f"دریافت: {len(tickets)} تیکت حل‌شده — FAQ جدید: {created} — به‌روزرسانی: {updated} — رد‌شده: {skipped}"
        ))
        self.stdout.write(self.style.WARNING(
            "FAQهای جدید «غیرفعال» هستند؛ در /admin تایید کنید (فیلد active) تا ایجنت از آن‌ها جواب بدهد."
        ))

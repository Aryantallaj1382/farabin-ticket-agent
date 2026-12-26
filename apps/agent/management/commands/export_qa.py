"""خروجی اکسل/CSV از لاگ پرسش‌وپاسخ‌ها و سوالات بی‌پاسخ (حلقه یادگیری).
اجرا: python manage.py export_qa  →  فایل‌های CSV در پوشه جاری (سازگار با Excel فارسی)
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand

from apps.agent.models import QALog, UnansweredQuestion


class Command(BaseCommand):
    help = "خروجی CSV از QALog و UnansweredQuestion"

    def handle(self, *args, **options):
        qa_path = Path("qa_export.csv")
        with qa_path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["زمان", "سوال", "پاسخ"])
            for row in QALog.objects.all():
                w.writerow([row.created_at.strftime("%Y-%m-%d %H:%M"), row.question, row.answer])
        self.stdout.write(self.style.SUCCESS(f"{qa_path} ← {QALog.objects.count()} ردیف"))

        un_path = Path("unanswered_export.csv")
        with un_path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["زمان", "سوال بی‌پاسخ", "پاسخ داده شده توسط تیم؟"])
            for row in UnansweredQuestion.objects.all():
                w.writerow([row.created_at.strftime("%Y-%m-%d %H:%M"), row.question, "بله" if row.resolved else "خیر"])
        self.stdout.write(self.style.SUCCESS(f"{un_path} ← {UnansweredQuestion.objects.count()} ردیف"))

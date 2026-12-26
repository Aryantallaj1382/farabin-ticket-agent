from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("agent", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="ticket",
            name="sync_status",
            field=models.CharField(
                choices=[
                    ("disabled", "غیرفعال"),
                    ("pending", "در انتظار ارسال"),
                    ("synced", "ارسال‌شده به فرابین"),
                    ("failed", "خطا در ارسال"),
                ],
                default="pending",
                max_length=12,
            ),
        ),
        migrations.AddField(
            model_name="ticket",
            name="remote_ticket_number",
            field=models.CharField(blank=True, max_length=40, verbose_name="شماره تیکت فرابین"),
        ),
    ]

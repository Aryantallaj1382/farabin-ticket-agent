"""تست ایجنت از خط فرمان بدون مرورگر.
دو حالت:
  python manage.py simulate                          → گفتگوی تعاملی
  python manage.py simulate --scenario custom|faq|bug|call  → سناریوی خودکار
"""
from django.core.management.base import BaseCommand

from apps.agent.service import AgentService

SCENARIOS = {
    "custom": [
        "سلام، می‌خوایم یک ماژول پرداخت آنلاین برای تمدید لایسنس به سیستم اضافه بشه",
        "علی رضایی",
        "شرکت پارس‌نوین",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "کافی است",
        "بله ثبت کن",
    ],
    "faq": [
        "چه ردیاب‌هایی رو پشتیبانی می‌کنید؟",
        "قیمت لایسنس چقدره؟",
        "تیکت",
        "علی رضایی",
        "شرکت پارس‌نوین",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "برای خرید لایسنس به مشاوره قیمت و پیش‌فاکتور نیاز داریم",
    ],
    "bug": [
        "نقشه رهگیری لود نمی‌شه و صفحه سفید می‌شه",
        "ماژول نقشه و رهگیری زنده",
        "بعد از باز کردن صفحه نقشه، کاشی‌ها لود نمی‌شن؛ متن خطا: Failed to load tiles",
        "رضا محمدی",
        "معدن هشت‌بهشت",
        "۰۹۱۲۱۲۳۴۵۶۷",
    ],
    "call": [
        "می‌خوام با پشتیبانی صحبت کنم و شماره‌تون رو بگیرم",
        "دستگاه ردیاب دیگه دیتا نمی‌فرسته و روی نقشه آفلاینه",
        "تیکت",
        "علی رضایی",
        "پارس‌نوین",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "دستگاه چند روزه آفلاینه و هیچ داده‌ای به سرور نمی‌فرسته",
    ],
    # سناریوی رگرسیون — عین مکالمات واقعی کاربر که ایراد گرفته بود
    "regression": [
        "توضیح بده ببین اصلا این نرم افزار چیه و چیکارا میتونه بکنه و چه قابلیت و ویژگی هایی داره؟",
        "ممنونم",
        "چطور ژئوفنس تعریف کنم؟",
        "ممنونم",
        "گزارش سوخت ماشین‌ها رو می‌خوام ببینم",
        "ممنون از راهنماییتون",
    ],
}


class Command(BaseCommand):
    help = "تست ایجنت در ترمینال"

    def add_arguments(self, parser):
        parser.add_argument("--scenario", choices=list(SCENARIOS.keys()), default=None)
        parser.add_argument("--session", default=None)

    def _turn(self, svc, session, text):
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n🧑 کاربر: {text}"))
        res = svc.handle(session, text)
        self.stdout.write(f"🤖 ایجنت ({res['flow'] or 'عمومی'}):\n{res['reply']}")
        if res.get("ticket_code"):
            self.stdout.write(self.style.SUCCESS(f"   → تیکت ثبت شد: {res['ticket_code']}"))

    def handle(self, *args, **options):
        svc = AgentService()
        scenario = options["scenario"]
        session = options["session"] or f"cli-{scenario or 'interactive'}"

        if scenario:
            self.stdout.write(self.style.WARNING(f"=== سناریوی {scenario} ==="))
            for msg in SCENARIOS[scenario]:
                self._turn(svc, session, msg)
            return

        self.stdout.write(self.style.WARNING("گفتگوی تعاملی — برای خروج exit بنویسید."))
        while True:
            try:
                text = input("\n🧑 شما: ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not text or text.lower() == "exit":
                break
            self._turn(svc, session, text)

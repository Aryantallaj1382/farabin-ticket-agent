"""خط لوله ایجنت: دریافت → دسته‌بندی → مسیریابی به فلو → پاسخ → ذخیره.

فلوها به‌صورت ماشین‌حالت روی Conversation.step و Conversation.data پیاده شده‌اند:
- faq:    پاسخ از دانش (RAG/FAQ) → در نبود پاسخ: ارجاع (تیکت/شماره)
- bug:    عیب‌یابی گام‌به‌گام → تشخیص خطای کاربر یا باگ واقعی → تیکت فنی در صورت باگ
- custom: جمع‌آوری نام/شرکت/تلفن/شرح → ثبت تیکت توسعه
- call:   پرسش علت تماس → حل در چت یا (تیکت / شماره تماس)
"""
import json
import re

from django.conf import settings

from . import prompts
from .classifier import classify
from .guard import sanitize_output
from .llm import LLMError, get_provider
from .models import Conversation, FAQ, Message, QALog, Ticket, UnansweredQuestion
from .rag import build_full_context, search_faq, search_knowledge

MOCK_NOTE = "\n\n_(حالت آزمایشی Mock — برای پاسخ واقعی، LLM_PROVIDER را تنظیم کنید)_"

GREETING_RE = re.compile(
    r"^\s*(سلام|درود|hello|hi|هی|hey|وقت بخیر|صبح بخیر|عصر بخیر|شب بخیر|خسته نباشید)\b.*$",
    re.I,
)
GREETING_REPLY = (
    "سلام! من دستیار پشتیبانی FleetVision هستم. 🤖\n"
    "می‌توانم درباره ماژول‌ها و امکانات سامانه راهنمایی بدهم، مشکلات را عیب‌یابی کنم، "
    "درخواست توسعه‌تان را ثبت کنم یا شما را به کارشناس انسانی برسانم.\n"
    "بفرمایید چطور می‌توانم کمک کنم؟"
)
# تشکر/خداحافظی — «ممنونم/متشکرم» پسوند دارند و \b قبلی آن‌ها را از دست می‌داد
THANKS_RE = re.compile(
    r"^\s*(ممنون|متشکر|تشکر|سپاس|مرسی|دستت درد نکنه|دست شما درد نکنه|لطف کردی|خداحافظ|خدافظ|بدرود|بای|bye|thanks|thank you)",
    re.I,
)
# «ممنون می‌شم اگه راهنمایی کنید» تشکر نیست، درخواست است
NOT_REQUEST_RE = re.compile(
    r"میشم|می‌شم|می‌شوم|اگه|اگر|لطفا|می‌خوام|میخوام|بگید|بگو|کنید|کنی|سوال|مشکل|درخواست|ولی|اما|چطور|چیه|چیست",
    re.I,
)
THANKS_REPLY = "خواهش می‌کنم! هر وقت سوالی داشتید در خدمتم. 🙏"
CLARIFY_REPLY = "سوال شما را دقیق متوجه نشدم؛ می‌شود کمی بیشتر توضیح دهید؟"

ESCALATE_TEXT = (
    "در مستندات پاسخ دقیقی برای این مورد پیدا نکردم. 🤔\n"
    "می‌خواهید **تیکت** ثبت کنم تا کارشناسان بررسی کنند، یا **شماره تماس** پشتیبانی را به شما بدهم؟"
)

# ---- معرفی کلی نرم‌افزار (سوال «این نرم‌افزار چیه و چه قابلیت‌هایی داره؟») ----
ABOUT_SOFTWARE_RE = re.compile(r"نرم\s?افزار|نرمافزار|سامانه|سیستم|فلیت|فلت|fleet\s?vision|fleetvision", re.I)
ABOUT_INTENT_RE = re.compile(r"چیست|چیه|توضیح بده|معرفی|قابلیت|امکانات|ویژگی|چیکار می|چه کاری|کارهایی|کار می‌کنه|کار میکنه|چه کار می", re.I)
# اگر کاربر درباره یک ماژول/بخش مشخص می‌پرسد، سوال را پاسخ عمومی معرفی هِیج نکن
MODULE_HINT_RE = re.compile(
    r"ژئوفنس|محدوده|نقشه|گزارش|هشدار|ویدیو|دوربین|رانند|خودرو|تعمیر|cmms|سفر|رویداد|اعلان|فرمان|داشبورد|توقف|سوخت|سرعت|imei|ردیاب|دستگاه|امنیت|ظرفیت",
    re.I,
)
INTRO_ANSWER = (
    "**FleetVision** یک سامانه یکپارچه مدیریت ناوگان در مقیاس سازمانی است که برای پایش، کنترل و "
    "بهینه‌سازی ناوگان خودرویی — از صدها تا صدها هزار دستگاه — طراحی شده است. این نرم‌افزار داده‌های "
    "زنده ردیاب‌های GPS، دوربین‌های خودرو (MDVR) و سامانه‌های پایش راننده را در یک بستر واحد گرد هم "
    "می‌آورد و رابط کاربری آن کاملاً فارسی و راست‌به‌چپ با تقویم شمسی است.\n\n"
    "مهم‌ترین قابلیت‌ها و ویژگی‌ها:\n"
    "• رهگیری زنده خودروها روی نقشه با به‌روزرسانی لحظه‌ای\n"
    "• تشخیص خودکار سفر، توقف و کارکرد از روی جریان GPS\n"
    "• پایش تصویری زنده (ویدیو وال) و اتصال به دوربین‌های MDVR\n"
    "• پایش هوشمند راننده (DMS) و تشخیص چهره با هوش مصنوعی\n"
    "• موتور هشدار قانون‌محور با اعلان چندکاناله (درون‌برنامه، ایمیل، پیامک، پوش)\n"
    "• محدوده‌های جغرافیایی (ژئوفنس)، تحلیل مکانی و گزارش‌های عملکردی و ایمنی\n"
    "• مدیریت رانندگان و خودروها، تعمیر و نگهداری (CMMS)، مرکز فرمان و امنیت چندمستاجری\n\n"
    "درباره هر کدام از ماژول‌ها اگر بخواهید توضیح دقیق‌تر می‌دهم — فقط نامش را بنویسید. 😊"
)

# متن هر گام فلو — پاسخ به تشکر/احوال‌پرسی وسط کار بدون گم شدن فرم
STEP_PROMPTS = {
    ("call", "contact_name"): "لطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
    ("call", "contact_company"): "لطفاً **نام شرکت یا سازمان** خود را بنویسید (اجباری):",
    ("call", "contact_phone"): "لطفاً **شماره تماس** خود را بنویسید (مثلاً: ۰۹۱۲۱۲۳۴۵۶۷):",
    ("call", "contact_desc"): "لطفاً **توضیحات تیکت** را دقیق و کامل بنویسید (اجباری):",
    ("call", "reason"): "بفرمایید **موضوع تماس** چیست؟",
    ("custom", "name"): "لطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
    ("custom", "company"): "لطفاً **نام شرکت/سازمان** خود را بنویسید:",
    ("custom", "phone"): "لطفاً **شماره تماس** خود را بنویسید:",
    ("custom", "description"): "لطفاً شرح دقیق درخواست‌تان را بنویسید:",
    ("custom", "confirm"): "آیا اطلاعات را تایید می‌کنید؟ (بله / نه)",
    ("bug", "module"): "در **کدام ماژول یا صفحه** این مشکل رخ می‌دهد؟",
    ("bug", "contact_name"): "لطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
    ("bug", "contact_company"): "لطفاً **نام شرکت یا سازمان** خود را بنویسید (اجباری):",
    ("bug", "contact_phone"): "لطفاً **شماره تماس** خود را بنویسید (مثلاً: ۰۹۱۲۱۲۳۴۵۶۷):",
    ("bug", "details"): "دقیقاً چه اتفاقی می‌افتد؟ لطفاً توضیح دهید.",
    ("bug", "followup"): "لطفاً با جزئیات بیشتری توضیح دهید.",
}
# این گام‌ها «فرم» نیستند؛ تشکر یعنی پایان گفتگو → ریست
CHOICE_STEPS = ("", "escalate_choice", "choice", "pending", "faq_check")

PHONE_RE = re.compile(r"(?:\+98|0098|98|0)\s?9\s?\d{2}\s?\d{3}\s?\d{4}\b|\b09\d{9}\b|\b0\d{9,10}\b")
_DIGIT_MAP = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def _to_ascii_digits(text: str) -> str:
    """تبدیل ارقام فارسی/عربی به لاتین برای پردازش."""
    return text.translate(_DIGIT_MAP)
CONFIRM_RE = re.compile(r"(بله|آره|اره|ثبت|تایید|تأیید|همین|ادامه|yes)", re.I)
DENY_RE = re.compile(r"(نه|خیر|ویرایش|لغو|کنسل|no)", re.I)
DENY_IS_ENOUGH_RE = re.compile(r"^\s*(کافی است|کافیه|همین|نه)")

THRESHOLD_KB = 1.0  # آستانه امتیاز BM25 برای «پاسخ پیدا شد»


class AgentService:
    # ---------- نقطه ورود ----------
    def handle(self, session_key: str, text: str) -> dict:
        conv, _ = Conversation.objects.get_or_create(session_key=session_key)
        Message.objects.create(conversation=conv, role="user", content=text)

        try:
            out = self._route(conv, text.strip())
        except Exception as exc:  # خطای داخلی هرگز مکالمه را نمی‌شکند
            out = AgentReply(
                text="متاسفانه خطای داخلی پیش آمد؛ لطفاً دوباره تلاش کنید.",
                meta={"error": str(exc)},
            )

        out.text = sanitize_output(out.text)
        Message.objects.create(conversation=conv, role="assistant", content=out.text, meta=out.meta or {})
        return out.as_dict()

    def _route(self, conv: Conversation, text: str) -> "AgentReply":
        # تشکر/سلام کوتاه در هر وضعیت مکالمه هندل می‌شود (نه فقط خارج از فلو)
        small = self._smalltalk(conv, text)
        if small is not None:
            return small

        if conv.flow:  # ادامه یک فلو فعال
            handler = getattr(self, f"_flow_{conv.flow}")
            return handler(conv, text)

        # تاریخچه کوتاه گفتگو را به دسته‌بند بده تا «همون مورد قبلی» را هم بفهمد
        history = [
            (m.role, m.content[:300])
            for m in conv.messages.all().order_by("-id")[:6]
        ][::-1]
        result = classify(text, history)
        if result["confidence"] < 0.45:
            return AgentReply(CLARIFY_REPLY, flow="clarify", step="pending")

        flow_map = {"faq": "faq", "bug": "bug", "custom": "custom", "direct_call": "call"}
        conv.flow = flow_map[result["category"]]
        conv.step = ""
        conv.data = {}
        conv.save()
        return getattr(self, f"_flow_{conv.flow}")(conv, text)

    # ---------- تشکر/سلام در هر وضعیت ----------
    def _smalltalk(self, conv: Conversation, text: str):
        """خروجی: AgentReply اگر پیام صرفاً تشکر/سلام بود، وگرنه None."""
        t = text.strip()
        if len(t) <= 30 and THANKS_RE.match(t) and not NOT_REQUEST_RE.search(t):
            # در گام‌های انتخاب/انتظار، تشکر یعنی پایان → ریست؛ در وسط فرم → ادامه بده
            if conv.step in CHOICE_STEPS or conv.flow in ("", "faq", "clarify"):
                self._reset_flow(conv)
                return AgentReply(THANKS_REPLY)
            prompt = STEP_PROMPTS.get((conv.flow, conv.step))
            if prompt:
                return AgentReply(
                    "خواهش می‌کنم! 🙏 برای ادامه ثبت، " + prompt,
                    flow=conv.flow, step=conv.step,
                )
            self._reset_flow(conv)
            return AgentReply(THANKS_REPLY)
        if len(t) <= 30 and GREETING_RE.match(t):
            prompt = STEP_PROMPTS.get((conv.flow, conv.step))
            if prompt and conv.flow:
                return AgentReply("سلام! 🙂 " + prompt, flow=conv.flow, step=conv.step)
            return AgentReply(GREETING_REPLY)
        return None

    def _clarify_reply(self) -> str:
        """پیام شفاف‌سازی با مثال‌های واقعی و قابل‌پاسخ از خود FAQها.
        دیگر ایجنت مثالی پیشنهاد نمی‌دهد که خودش نتواند جوابش را بدهد.
        """
        try:
            faqs = list(FAQ.objects.filter(active=True).order_by("id"))
            how = [f.question for f in faqs if "چطور" in f.question]
            other = [f.question for f in faqs if "چطور" not in f.question]
            examples = (how[:1] + other[:1])[:2]
        except Exception:
            examples = []
        if examples:
            return (
                "سوال شما را دقیق متوجه نشدم؛ می‌شود کمی بیشتر توضیح دهید؟\n"
                "مثلاً: " + " یا ".join("«" + e + "»" for e in examples)
            )
        return CLARIFY_REPLY

    def _is_about(self, question: str) -> bool:
        """سوال «این نرم‌افزار چیه / چه قابلیت‌هایی داره؟» — معرفی کلی."""
        if not ABOUT_SOFTWARE_RE.search(question) or not ABOUT_INTENT_RE.search(question):
            return False
        return not MODULE_HINT_RE.search(question)

    # ---------- ابزار مشترک ----------
    def _search(self, query: str, k: int = 4):
        return search_knowledge(query, k)

    def _answer_faq(self, question: str):
        """خروجی: (پاسخ یا None، امتیاز، منابع).

        حالت LLM واقعی: کل مستندات + همه FAQها در پرامپت می‌رود (دسترسی کامل
        به داده‌ها) و مدل با تفکر پاسخ می‌دهد. اگر مدل در دسترس نبود
        (خطای شبکه/کلید/تایم‌اوت) → جواب استخراجی از BM25، نه خطا.
        """
        if self._is_about(question):
            return INTRO_ANSWER, 9.9, ["۱. معرفی کلی"]

        provider = get_provider()

        if provider.is_mock:
            # حالت تستی: اول FAQ منطبق، بعد جواب استخراجی BM25
            faq = search_faq(question)
            if faq:
                return faq.answer, 9.9, [f"FAQ: {faq.question[:50]}"]
            return self._extractive_answer(question)

        # ---- حالت LLM واقعی: دسترسی کامل ----
        # FAQ fast-path نداریم؛ همه FAQها داخل پرامپت هستند و خود مدل با
        # دیدن کل مستندات بهترین ترکیب را انتخاب می‌کند.
        docs, faqs = build_full_context()
        try:
            answer = provider.chat(
                prompts.FAQ_FULL_PROMPT.format(docs=docs, faqs=faqs, question=question),
                [("user", question)],
                temperature=0.2,
            )
        except LLMError as exc:
            # ضدباگ: قطعی مدل هرگز چت را نمی‌شکند — جواب آفلاین از مستندات
            answer, score, titles = self._extractive_answer(question, with_note=True)
            # NOTE: خروجی _extractive_answer: (answer, score, titles)
            meta_note = f"(خطای مدل: {exc})" if not answer else "(پاسخ آفلاین از مستندات — مدل موقتاً در دسترس نبود)"
            if not answer:
                answer = None
            return answer, score, titles + [meta_note]

        if "[NOT_FOUND]" in answer:
            return None, 0.0, []
        return answer, 9.9, ["مستندات کامل FleetVision"]

    def _extractive_answer(self, question: str, with_note: bool = False):
        """جواب استخراجی از BM25 — بدون LLM. خروجی: (answer|None, score, titles).

        ضدجواب‌نادرست: در کورپوس کوچک، یک واژهٔ عمومی مثل «سال» یا «سامانه»
        ممکن است فقط در یک قطعه باشد و BM25 امتیاز بالا بدهد. اگر فقط یک
        واژه از سوال مچ شده باشد و آن واژه در قطعه تکرار قوی نداشته باشد،
        پاسخ رد می‌شود تا مسیر شفاف‌سازی/تیکت فعال شود.
        """
        hits = self._search(question, 4)
        if not hits or hits[0][1] < THRESHOLD_KB:
            return None, 0.0, []
        top, score = hits[0]

        from .rag import tokenize

        doc_toks = tokenize(top.title or "") * 2 + tokenize(top.text)
        matched = {t for t in tokenize(question) if doc_toks.count(t) > 0}
        strong = {t for t in matched if doc_toks.count(t) >= 2}
        if len(matched) < 2 and not strong:
            return None, 0.0, []
        answer = f"بر اساس مستندات (بخش «{top.title}»):\n\n{top.text[:350]}…"
        if with_note:
            answer += MOCK_NOTE
        titles = list(dict.fromkeys(c.title for c, _ in hits[:3]))
        return answer, score, titles

    def _create_ticket(self, conv: Conversation, **kwargs) -> Ticket:
        ticket = Ticket.objects.create(conversation=conv, source="chat", **kwargs)
        self._push_to_farabin(ticket, conv)
        return ticket

    def _push_to_farabin(self, ticket: Ticket, conv: Conversation):
        """ثبت مستقیم تیکت در پنل فرابین (هم‌دیتابیسی — بدون API و توکن)."""
        from . import integration

        try:
            if not integration.enabled():
                ticket.sync_status = "disabled"
                ticket.save(update_fields=["sync_status"])
                return
            transcript = "\n".join(
                f"{'کاربر' if m.role == 'user' else 'دستیار'}: {m.content}"
                for m in conv.messages.all()
            )
            res = integration.push_ticket(ticket, transcript=transcript)
            ticket.remote_ticket_number = res.get("ticket_number", "")
            ticket.sync_status = "synced"
            ticket.save(update_fields=["remote_ticket_number", "sync_status"])
        except Exception:
            # هیچ‌گاه چت به‌خاطر خطای شبکه نمی‌شکند؛ تیکت لوکال مانده و
            # دستور sync_tickets بعداً آن را دوباره می‌فرستد
            ticket.sync_status = "failed"
            ticket.save(update_fields=["sync_status"])

    def _remote_line(self, ticket: Ticket) -> str:
        """خط شماره پیگیری فرابین در پیام پاسخ (اگر تیکت ارسال شده باشد)."""
        if getattr(ticket, "remote_ticket_number", ""):
            return f"\n🎫 کد پیگیری در پنل پشتیبانی: **{ticket.remote_ticket_number}**"
        return ""

    def _reset_flow(self, conv: Conversation):
        conv.flow = ""
        conv.step = ""
        conv.data = {}
        conv.save()

    # ---------- فلو FAQ ----------
    def _flow_faq(self, conv: Conversation, text: str) -> "AgentReply":
        if conv.step == "escalate_choice":
            return self._escalate_choice(conv, text)

        answer, score, titles = self._answer_faq(text)
        if answer is None:
            UnansweredQuestion.objects.create(question=text, conversation=conv)
            conv.step = "escalate_choice"
            conv.data = {"question": text}
            conv.save()
            return AgentReply(ESCALATE_TEXT, flow="faq", step="escalate_choice")

        QALog.objects.create(question=text, answer=answer, conversation=conv)
        self._reset_flow(conv)
        return AgentReply(answer, flow="faq", meta={"sources": titles, "score": round(score, 2)})

    def _escalate_choice(self, conv: Conversation, text: str) -> "AgentReply":
        t = text.lower()
        if "تیکت" in t or "ticket" in t:
            conv.flow = "call"
            conv.step = "contact_name"
            conv.data = {"intent": "ticket", "question": conv.data.get("question", "")}
            conv.save()
            return AgentReply(
                "بسیار خوب. برای ثبت تیکت ۴ اطلاعات کوتاه لازم دارم.\nلطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
                flow="call", step="contact_name",
            )
        if any(k in t for k in ("شماره", "تلفن", "تماس", "زنگ")):
            self._reset_flow(conv)
            return self._phone_reply()
        return AgentReply("لطفاً یکی را انتخاب کنید: **تیکت** یا **شماره تماس**؟", flow="faq", step="escalate_choice")

    def _phone_reply(self) -> "AgentReply":
        return AgentReply(
            f"☎️ شماره پشتیبانی: **{settings.SUPPORT_PHONE}**\n"
            f"🕐 ساعات پاسخگویی: {settings.SUPPORT_HOURS}",
            flow="call",
        )

    # ---------- فلو درخواست توسعه ----------
    def _flow_custom(self, conv: Conversation, text: str) -> "AgentReply":
        d = conv.data
        step = conv.step

        if step == "confirm":
            if CONFIRM_RE.search(text):
                ticket = self._create_ticket(
                    conv,
                    category="custom",
                    title=f"درخواست توسعه: {d.get('description', '')[:60]}",
                    customer_name=d.get("name", ""),
                    company=d.get("company", ""),
                    phone=d.get("phone", ""),
                    description=d.get("description", ""),
                    priority="normal",
                )
                self._reset_flow(conv)
                return AgentReply(
                    f"✅ تیکت توسعه با کد **{ticket.code}** ثبت شد.\n"
                    "کارشناسان ما بررسی می‌کنند و از طریق پنل تیکت با شما در تماس خواهند بود."
                    f"{self._remote_line(ticket)}",
                    ticket_id=ticket.id,
                )
            if DENY_RE.search(text):
                conv.step = "name"
                conv.save()
                return AgentReply("اشکالی ندارد، از اول: لطفاً **نام و نام خانوادگی** خود را بنویسید.", flow="custom", step="name")
            return AgentReply("لطفاً برای ثبت «بله» و برای ویرایش «نه» بنویسید.", flow="custom", step="confirm")

        if step == "phone":
            m = PHONE_RE.search(_to_ascii_digits(text))
            if not m:
                return AgentReply("شماره تماس معتبر نیست؛ مثلاً: ۰۹۱۲۱۲۳۴۵۶۷ — لطفاً دوباره بنویسید.", flow="custom", step="phone")
            d["phone"] = re.sub(r"\s", "", m.group(0))
            conv.step = "description"
            conv.save()
            return AgentReply(
                "آخرین مرحله: اگر می‌خواهید شرح دقیق‌تری از درخواست‌تان اضافه کنید، بنویسید؛ وگرنه بنویسید: **کافی است**.",
                flow="custom", step="description",
            )

        if step == "description":
            d["description"] = text if not DENY_IS_ENOUGH_RE.match(text) else d.get("request", text)
            conv.step = "confirm"
            conv.save()
            return AgentReply(
                "بسیار خوب، خلاصه ثبت:\n"
                f"👤 نام: {d.get('name')}\n"
                f"🏢 شرکت: {d.get('company')}\n"
                f"📞 تماس: {d.get('phone')}\n"
                f"📝 درخواست: {d.get('description')}\n\n"
                "تایید می‌کنید؟ (بله / نه)",
                flow="custom", step="confirm",
            )

        if step == "company":
            d["company"] = text
            conv.step = "phone"
            conv.save()
            return AgentReply("ممنون. لطفاً **شماره تماس** خود را بنویسید.", flow="custom", step="phone")

        if step == "name":
            d["name"] = text
            conv.step = "company"
            conv.save()
            return AgentReply("خوشحالم که به توسعه علاقه دارید! 🙂 لطفاً **نام شرکت/سازمان** خود را بنویسید.", flow="custom", step="company")

        # شروع فلو — پیام اول = شرح درخواست
        d["request"] = text
        conv.step = "name"
        conv.save()
        return AgentReply(
            "شرکت ما توسعه سفارشی FleetVision را انجام می‌دهد و می‌توانیم درخواست شما را ثبت کنیم. ✅\n"
            "لطفاً **نام و نام‌خانوادگی** خود را بنویسید.",
            flow="custom", step="name",
        )

    # ---------- فلو عیب‌یابی (باگ) ----------
    def _flow_bug(self, conv: Conversation, text: str) -> "AgentReply":
        d = conv.data
        step = conv.step

        if step == "faq_check":
            t = text.lower()
            if any(k in t for k in ("حل شد", "حل شد", "درست شد", "خوب شد", "مشکلی نیست")):
                self._reset_flow(conv)
                return AgentReply(
                    "خوشحالم که مشکل حل شد! 🎉 اگر چیز دیگری بود در خدمتم.",
                    flow="faq",
                )
            conv.step = "module"
            conv.save()
            return AgentReply(
                "باشه، عیب‌یابی دقیق را شروع می‌کنیم. 🧰\n"
                "در **کدام ماژول یا صفحه** این مشکل رخ می‌دهد؟ "
                "(مثلاً: نقشه و رهگیری، مرکز هشدارها، گزارش‌ها)",
                flow="bug", step="module",
            )

        if step == "module":
            d["module"] = text
            conv.step = "details"
            conv.save()
            return AgentReply(
                "دقیقاً چه اتفاقی می‌افتد؟ لطفاً **رفتار غیرعادی، مراحل کاری که انجام می‌دهید و متن خطا (اگر هست)** را توضیح دهید.",
                flow="bug", step="details",
            )

        if step == "contact_name":
            if len(text.strip()) < 2:
                return AgentReply("نام نمی‌تواند خالی باشد؛ لطفاً **نام و نام‌خانوادگی** را کامل بنویسید.", flow="bug", step="contact_name")
            d["name"] = text.strip()
            conv.step = "contact_company"
            conv.save()
            return AgentReply("ممنون! **نام شرکت یا سازمان** شما چیست؟ (اجباری — اگر ندارید بنویسید: ندارم)", flow="bug", step="contact_company")

        if step == "contact_company":
            if len(text.strip()) < 2:
                return AgentReply("نام شرکت اجباری است؛ اگر شرکت ندارید کافیست بنویسید: **ندارم**.", flow="bug", step="contact_company")
            d["company"] = text.strip()
            conv.step = "contact_phone"
            conv.save()
            return AgentReply("لطفاً **شماره تماس** خود را بنویسید (مثلاً: ۰۹۱۲۱۲۳۴۵۶۷):", flow="bug", step="contact_phone")

        if step == "contact_phone":
            m = PHONE_RE.search(_to_ascii_digits(text))
            if not m:
                return AgentReply("شماره تماس معتبر نیست؛ مثلاً: ۰۹۱۲۱۲۳۴۵۶۷ — لطفاً دوباره بنویسید.", flow="bug", step="contact_phone")
            d["phone"] = re.sub(r"\s", "", m.group(0))
            ticket = self._create_ticket(
                conv,
                category="bug",
                title=f"باگ در «{d.get('module', 'نامشخص')}»: {d.get('behavior', '')[:60]}",
                customer_name=d.get("name", ""),
                company=d.get("company", ""),
                phone=d.get("phone", ""),
                description=json.dumps(d, ensure_ascii=False),
                priority="high",
            )
            self._reset_flow(conv)
            return AgentReply(
                f"✅ تیکت فنی با کد **{ticket.code}** (اولویت: فوری) ثبت شد و تیم فنی بررسی می‌کند.\n\n"
                + d.get("verdict_answer", "") + self._remote_line(ticket),
                ticket_id=ticket.id,
            )

        if step in ("details", "followup"):
            key = "details" if step == "details" else "followup"
            d[key] = text
            if step == "details":
                # یک دور سوال شفاف‌سازی قبل از نتیجه‌گیری
                verdict = self._bug_verdict(conv)
                if verdict["type"] == "needs_info":
                    conv.step = "followup"
                    conv.save()
                    return AgentReply(verdict["answer"], flow="bug", step="followup")
                return self._bug_finish(conv, verdict)
            verdict = self._bug_verdict(conv, force=True)
            if verdict["type"] == "needs_info":
                # حداکثر ۲ دور سوال شفاف‌سازی — بعد از آن با اطلاعات فعلی نتیجه بگیر
                d["followup_count"] = d.get("followup_count", 0) + 1
                if d["followup_count"] >= 2:
                    verdict = {
                        "type": "real_bug",
                        "answer": "بر اساس اطلاعات فعلی، این موضوع نیاز به بررسی تیم فنی دارد.",
                    }
                else:
                    conv.step = "followup"
                    conv.save()
                    return AgentReply(verdict["answer"], flow="bug", step="followup")
            return self._bug_finish(conv, verdict)

        # شروع فلو: اول جواب آماده (FAQ تاییدشده/مستندات) را امتحان کن.
        # نکته: میان‌بر «معرفی نرم‌افزار» اینجا دور زده می‌شود — کاربر مشکل
        # دارد نه درخواست معرفی؛ پس مستقیم FAQ و جواب استخراجی چک می‌شود.
        faq = search_faq(text)
        if faq is not None:
            answer, titles = faq.answer, [f"FAQ: {faq.question[:50]}"]
        else:
            answer, score, titles = self._extractive_answer(text)
        if answer is not None:
            d["behavior"] = text
            conv.step = "faq_check"
            conv.save()
            return AgentReply(
                "این موضوع را شاید بتوانم همین‌جا حل کنم. 😊\n\n" + answer
                + "\n\nاگر مشکل حل شد بنویسید: **حل شد** — اگر هنوز باقی است بنویسید: **ادامه** تا عیب‌یابی گام‌به‌گام شروع شود.",
                flow="bug", step="faq_check", meta={"sources": titles},
            )

        d["behavior"] = text
        conv.step = "module"
        conv.save()
        return AgentReply(
            "برای عیب‌یابی چند سوال کوتاه دارم. 🧰\nدر **کدام ماژول یا صفحه** این مشکل رخ می‌دهد؟ "
            "(مثلاً: نقشه و رهگیری، مرکز هشدارها، گزارش‌ها)",
            flow="bug", step="module",
        )

    def _bug_verdict(self, conv: Conversation, force: bool = False) -> dict:
        d = conv.data
        info = json.dumps(d, ensure_ascii=False, indent=2)
        provider = get_provider()

        if provider.is_mock:
            return self._bug_verdict_heuristic(d)

        # ---- حالت LLM واقعی: کل مستندات + تحلیل با تفکر ----
        docs, _faqs = build_full_context()
        try:
            # نکته: .format با آکولادهای JSON داخل پرامپت تداخل دارد
            # (KeyError: '"type"') — پس با replace جای‌گذاری می‌کنیم.
            prompt = prompts.BUG_VERDICT_PROMPT.replace("{context}", docs).replace("{info}", info)
            raw = provider.chat(
                prompt,
                [("user", "نتیجه را فقط JSON بده.")],
                json_mode=True,
                temperature=0.1,
            )
        except LLMError:
            # ضدباگ: مدل در دسترس نبود → تشخیص محلی، بدون کرش
            verdict = self._bug_verdict_heuristic(d)
            if verdict["type"] == "user_error":
                verdict["answer"] += "\n\n(تشخیص محلی — مدل موقتاً در دسترس نبود)"
            return verdict

        try:
            m = re.search(r"\{.*\}", raw, re.S)
            data = json.loads(m.group(0))
            vtype = str(data.get("type", "")).strip()
            if vtype not in ("user_error", "real_bug", "needs_info"):
                vtype = "real_bug"
            answer = str(data.get("answer", "")).strip() or "نیاز به بررسی تیم فنی دارد."
            return {"type": vtype, "answer": answer}
        except Exception:
            return self._bug_verdict_heuristic(d)

    def _bug_verdict_heuristic(self, d: dict) -> dict:
        """تشخیص محلی باگ/خطای کاربر — برای mock و fallback قطعی مدل."""
        blob = (d.get("behavior", "") + " " + d.get("details", "")).lower()
        if any(k in blob for k in ("خطا", "error", "باز نمی", "لود نمی", "سفید", "کرش", "قطع", "آفلاین", "اوفلاین", "disconnect")):
            return {
                "type": "real_bug",
                "answer": "بررسی اولیه نشان می‌دهد این یک مشکل واقعی است و نیاز به بررسی تیم فنی دارد.",
            }
        return {
            "type": "user_error",
            "answer": (
                "بر اساس توضیحات، احتمالاً مشکل از تنظیمات یا اتصال است:\n"
                "۱) اتصال اینترنت سرور و دستگاه را بررسی کنید.\n"
                "۲) صفحه را با Ctrl+F5 رفرش کنید.\n"
                "۳) در ماژول «خودروها و ناوگان» وضعیت اتصال دستگاه (آنلاین/آفلاین) را چک کنید.\n"
                "اگر با این موارد حل نشد، به‌عنوان باگ ثبت می‌کنم." + MOCK_NOTE
            ),
        }

    def _bug_finish(self, conv: Conversation, verdict: dict) -> "AgentReply":
        d = conv.data
        if verdict["type"] == "real_bug":
            # تیکت فنی هم تیکت است — نام/شرکت/تلفن اجباری قبل از ثبت
            d["verdict_answer"] = verdict["answer"]
            conv.step = "contact_name"
            conv.save()
            return AgentReply(
                "🔍 تحلیل کامل شد — این یک **باگ واقعی** است، نه خطای استفاده.\n"
                "همین حالا برایتان **تیکت فنی فوری** ثبت می‌کنم.\n"
                "لطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
                flow="bug", step="contact_name",
            )
        self._reset_flow(conv)
        return AgentReply("✅ " + verdict["answer"], meta={"verdict": verdict["type"]})

    # ---------- فلو تماس با پشتیبانی ----------
    def _flow_call(self, conv: Conversation, text: str) -> "AgentReply":
        d = conv.data
        step = conv.step

        if step == "choice":
            t = text.lower()
            if "تیکت" in t or "ticket" in t:
                d["intent"] = "ticket"
                conv.step = "contact_name"
                conv.save()
                return AgentReply(
                    "برای ثبت تیکت ۴ اطلاعات کوتاه لازم دارم.\nلطفاً **نام و نام‌خانوادگی** خود را بنویسید:",
                    flow="call", step="contact_name",
                )
            if any(k in t for k in ("شماره", "تلفن", "تماس", "زنگ", "phone")):
                self._reset_flow(conv)
                return self._phone_reply()
            return AgentReply("کدام را ترجیح می‌دهید: **تیکت** ثبت شود یا **شماره تماس** بدهم؟", flow="call", step="choice")

        if step == "contact":  # سازگاری با گفتگوهای قدیمی
            conv.step = "contact_name"
            conv.save()
            step = "contact_name"

        if step == "contact_name":
            if len(text.strip()) < 2:
                return AgentReply("نام نمی‌تواند خالی باشد؛ لطفاً **نام و نام‌خانوادگی** را کامل بنویسید.", flow="call", step="contact_name")
            d["name"] = text.strip()
            conv.step = "contact_company"
            conv.save()
            return AgentReply("ممنون! **نام شرکت یا سازمان** شما چیست؟ (اجباری — اگر ندارید بنویسید: ندارم)", flow="call", step="contact_company")

        if step == "contact_company":
            if len(text.strip()) < 2:
                return AgentReply("نام شرکت اجباری است؛ اگر شرکت ندارید کافیست بنویسید: **ندارم**.", flow="call", step="contact_company")
            d["company"] = text.strip()
            conv.step = "contact_phone"
            conv.save()
            return AgentReply("لطفاً **شماره تماس** خود را بنویسید (مثلاً: ۰۹۱۲۱۲۳۴۵۶۷):", flow="call", step="contact_phone")

        if step == "contact_phone":
            m = PHONE_RE.search(_to_ascii_digits(text))
            if not m:
                return AgentReply("شماره تماس معتبر نیست؛ مثلاً: ۰۹۱۲۱۲۳۴۵۶۷ — لطفاً دوباره بنویسید.", flow="call", step="contact_phone")
            d["phone"] = re.sub(r"\s", "", m.group(0))
            conv.step = "contact_desc"
            conv.save()
            return AgentReply("آخرین مرحله: **توضیحات تیکت** — موضوع را دقیق و کامل بنویسید (اجباری):", flow="call", step="contact_desc")

        if step == "contact_desc":
            if len(text.strip()) < 5:
                return AgentReply("توضیحات اجباری است؛ لطفاً با جزئیات بیشتر بنویسید تا کارشناس کامل متوجه موضوع شود.", flow="call", step="contact_desc")
            d["desc"] = text.strip()
            question = d.get("reason") or d.get("question") or ""
            description = d["desc"]
            if question and question != d["desc"]:
                description += f"\n\nموضوع اولیه مطرح‌شده در چت: {question}"
            ticket = self._create_ticket(
                conv,
                category="human",
                title=f"ارجاع پشتیبانی انسانی: {d['desc'][:60]}",
                customer_name=d.get("name", ""),
                company=d.get("company", ""),
                phone=d.get("phone", ""),
                description=description,
                priority="normal",
            )
            self._reset_flow(conv)
            return AgentReply(
                f"✅ تیکت با کد **{ticket.code}** ثبت شد؛ کارشناس ما در اسرع وقت تماس می‌گیرد."
                f"{self._remote_line(ticket)}",
                ticket_id=ticket.id,
            )

        if step == "reason":
            d["reason"] = text
            answer, _score, titles = self._answer_faq(text)
            if answer is not None:
                conv.step = "choice"
                conv.save()
                return AgentReply(
                    "این موضوع را می‌توانم همین‌جا حل کنم! 😊\n\n" + answer
                    + "\n\nاگر همچنان کارشناس لازم داشتید، بگویید: **تیکت** یا **شماره**.",
                    meta={"sources": titles},
                )
            conv.step = "choice"
            conv.save()
            return AgentReply(
                "موضوع شما نیاز به بررسی کارشناس دارد. ترجیح می‌دهید **تیکت** ثبت کنم یا **شماره تماس** پشتیبانی را بدهم؟",
                flow="call", step="choice",
            )

        # شروع فلو — علت تماس را بپرس (خط قرمز: قبل از دادن شماره، علت!)
        conv.step = "reason"
        conv.save()
        return AgentReply(
            "قبل از هر چیز بفرمایید **موضوع تماس** چیست؟ شاید بتوانم همین‌جا و بدون انتظار، مشکل‌تان را حل کنم. 🙂",
            flow="call", step="reason",
        )


class AgentReply:
    def __init__(self, text: str, flow: str = "", step: str = "", ticket_id: int = None, meta: dict = None):
        self.text = text
        self.flow = flow
        self.step = step
        self.ticket_id = ticket_id
        self.meta = meta or {}

    def as_dict(self):
        ticket = Ticket.objects.get(id=self.ticket_id) if self.ticket_id else None
        return {
            "reply": self.text,
            "flow": self.flow,
            "step": self.step,
            "ticket_code": ticket.code if ticket else None,
            "meta": self.meta,
        }

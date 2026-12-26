from django.db import models


class Conversation(models.Model):
    """یک گفتگو؛ وضعیت ماشین‌حالت فلوها در step و data نگهداری می‌شود."""

    session_key = models.CharField(max_length=64, db_index=True)
    flow = models.CharField(max_length=20, blank=True)  # '', faq, bug, custom, call
    step = models.CharField(max_length=32, blank=True)
    data = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return f"#{self.id} session={self.session_key[:12]} flow={self.flow or '-'}"


class Message(models.Model):
    ROLES = (("user", "کاربر"), ("assistant", "دستیار"))

    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=ROLES)
    content = models.TextField()
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"


class Ticket(models.Model):
    """تیکت خروجی ایجنت — بعداً به پنل تیکتینگ خودتان متصل می‌شود."""

    CATEGORIES = (("custom", "درخواست توسعه/سفارشی"), ("bug", "باگ فنی"), ("human", "ارجاع به انسان"))
    STATUSES = (("new", "جدید"), ("in_progress", "در حال بررسی"), ("done", "انجام شد"), ("rejected", "رد شده"))
    PRIORITIES = (("low", "کم"), ("normal", "معمولی"), ("high", "فوری"))

    category = models.CharField(max_length=10, choices=CATEGORIES)
    title = models.CharField(max_length=200)
    customer_name = models.CharField(max_length=120, blank=True)
    company = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=STATUSES, default="new")
    priority = models.CharField(max_length=8, choices=PRIORITIES, default="normal")
    source = models.CharField(max_length=20, default="chat")
    conversation = models.ForeignKey(Conversation, null=True, blank=True, on_delete=models.SET_NULL, related_name="tickets")
    # --- همگام‌سازی با پنل تیکت فرابین ---
    SYNC_STATUSES = (
        ("disabled", "غیرفعال"),   # TICKET_API_TOKEN تنظیم نشده
        ("pending", "در انتظار ارسال"),
        ("synced", "ارسال‌شده به فرابین"),
        ("failed", "خطا در ارسال"),
    )
    sync_status = models.CharField(max_length=12, choices=SYNC_STATUSES, default="pending")
    remote_ticket_number = models.CharField(max_length=40, blank=True, verbose_name="شماره تیکت فرابین")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def code(self):
        return f"TK-{self.id:04d}"

    def __str__(self):
        return f"{self.code} [{self.category}] {self.title[:40]}"


class FAQ(models.Model):
    """پاسخ‌های آماده — از حلقه یادگیری (سوالات بی‌پاسخ) هم اینجا پر می‌شود."""

    question = models.CharField(max_length=300, unique=True)
    answer = models.TextField()
    source = models.CharField(max_length=20, default="manual")  # manual / learned
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.question[:60]


class UnansweredQuestion(models.Model):
    """سوالاتی که ایجنت نتوانست جواب دهد → ورودی حلقه یادگیری."""

    question = models.TextField()
    conversation = models.ForeignKey(Conversation, null=True, blank=True, on_delete=models.SET_NULL)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{'✔' if self.resolved else '✖'} {self.question[:50]}"


class QALog(models.Model):
    """لاگ همه پرسش‌وپاسخ‌ها برای خروجی اکسل/CSV."""

    question = models.TextField()
    answer = models.TextField()
    conversation = models.ForeignKey(Conversation, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Q: {self.question[:50]}"


class KnowledgeDoc(models.Model):
    title = models.CharField(max_length=200, unique=True)
    source_file = models.CharField(max_length=200, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title


class KnowledgeChunk(models.Model):
    doc = models.ForeignKey(KnowledgeDoc, on_delete=models.CASCADE, related_name="chunks")
    seq = models.PositiveIntegerField(default=0)
    title = models.CharField(max_length=200, blank=True)
    text = models.TextField()

    class Meta:
        ordering = ["doc_id", "seq"]

    def __str__(self):
        return f"{self.doc.title} / {self.title} [{self.seq}]"

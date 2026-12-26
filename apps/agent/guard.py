"""گارد خروجی — جلوگیری از افشای اطلاعات حساس در پاسخ ایجنت (خط قرمز پروژه)."""
import re

_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "کلید API"),
    (re.compile(r"eyJ[A-Za-z0-9._-]{20,}"), "توکن"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "کلید خصوصی"),
    (re.compile(r"(?i)\b(api[_-]?key|secret|token|password|passwd|pass)\b\s*[:=]\s*\S+"), "اطلاعات حساس"),
    (re.compile(r"(?i)(postgres|mysql|redis)://\S+"), "رشته اتصال"),
    (re.compile(r"/home/\S+|/var/\S+|/etc/\S+|C:\\\\Users\\\\\S+"), "مسیر سرور"),
    (re.compile(r"(?i)(class |def |import |from )\s+\w+\s*[:(]"), "کد"),
]

_REDACTED = "[حذف شد — اطلاعات حساس]"


def sanitize_output(text: str) -> str:
    for pattern, label in _PATTERNS:
        text = pattern.sub(_REDACTED, text)
    return text

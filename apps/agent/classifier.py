"""دسته‌بندی پیام کاربر به چهار دسته: faq / bug / custom / direct_call.
اولویت: LLM (اگر واقعی) → در غیر این صورت یا در خطا: کلمات کلیدی.
"""
import json
import re

from . import prompts
from .llm import get_provider

CATEGORIES = ("faq", "bug", "custom", "direct_call")

KEYWORDS = {
    "custom": [
        "توسعه", "سفارشی", "شخصی‌سازی", "شخصی سازی", "قابلیت جدید", "اضافه بشه",
        "اضافه کنید", "api اختصاصی", "ماژول جدید", "برنامه‌نویسی", "دریافت داده از",
        "یکپارچه‌سازی", "اتصال به سیستم", "می‌خوایم", "می‌خواهیم",
    ],
    "bug": [
        "خطا", "error", "باگ", "bug", "کار نمی", "مشکل", "خراب", "قطع می",
        "آفلاین", "اوفلاین", "باز نمی", "لود نمی", "نمایش نمی", "ذخیره نمی",
        "هنگ", "کرش", "disconnect", "پیام خطا", "سفید می", "کند شده",
        "وصل نمی", "وصل نمیشه", "اتصال نمی", "آپدیت نمی", "به‌روز نمی", "دیتا نمی",
        "داده نمی", "روشن نمی", "ریست نمی", "لرزش", "پرش", "قطع و وصل",
    ],
    "direct_call": [
        "تماس", "زنگ", "تلفن", "شماره پشتیبانی", "با پشتیبانی", "مشاوره",
        "کارشناس", "گفتگو با",
    ],
}


def _heuristic(text: str):
    t = text.lower()
    for cat in ("custom", "bug", "direct_call"):
        hits = sum(1 for k in KEYWORDS[cat] if k in t)
        if hits:
            return {"category": cat, "confidence": min(0.95, 0.7 + 0.1 * hits)}
    return {"category": "faq", "confidence": 0.6}


def classify(text: str, history=None):
    provider = get_provider()
    if provider.is_mock:
        return _heuristic(text)
    msgs = list(history or [])[-6:] + [("user", text)]
    try:
        raw = provider.chat(prompts.CLASSIFIER_PROMPT, msgs, json_mode=True)
        m = re.search(r"\{.*\}", raw, re.S)
        data = json.loads(m.group(0))
        cat = str(data.get("category", "")).strip()
        conf = float(data.get("confidence", 0.5))
        if cat in CATEGORIES and 0 <= conf <= 1:
            return {"category": cat, "confidence": conf}
    except Exception:
        pass
    return _heuristic(text)

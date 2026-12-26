"""بازیابی دانش (RAG) — فاز تست: BM25 سبک روی KnowledgeChunk ها.
بعداً برای بردار: جایگزینی search_knowledge با pgvector، بدون تغییر بقیه کد.

حالت LLM واقعی: build_full_context() کل مستندات + FAQها را یک‌جا می‌دهد
تا مدل به «تمام داده‌ها» دسترسی داشته باشد، نه فقط چند تکه برتر.
"""
import math
import re
import time

from .models import FAQ, KnowledgeChunk

_FULL_CACHE = {"text": "", "faqs": "", "ts": 0.0}
_FULL_TTL = 60  # ثانیه — تغییر دانش در admin تا یک دقیقه بعد اعمال می‌شود

_TOKEN_RE = re.compile(r"[\w\u200c]+")

STOPWORDS = {
    "و", "در", "به", "از", "که", "این", "آن", "با", "برای", "است", "هست",
    "می", "را", "رو", "هم", "تا", "بر", "اگر", "یا", "های", "یک", "شد",
    "شده", "کند", "کنید", "دارد", "بود", "شود", "باشد", "چیست", "چه",
    # واژه‌های پرتکرار که موضوع سوال نیستند
    "امروز", "دیروز", "کنم", "کنیم", "کنند", "بدید", "بده", "ببن", "ببین",
    "اصلا", "میشه", "می‌شه", "می‌کنم", "می‌کنید", "می‌کنند", "بگیرم",
    "می‌خوام", "می‌خواهم", "توی", "روی",
    # کلمات پرسشی و محاوره‌ای که نویز ایجاد می‌کردند
    "چیه", "چیکار", "چیکارا", "میتونه", "میتونم", "میتونی", "میتونید",
    "بکنه", "بکنم", "بکنید", "داره", "هستش", "چطور", "چگونه", "لطفا",
    "خیلی", "فقط", "یه", "خب", "خوبه", "اینو", "روش",
}

_SUFFIXES = ("هایی", "های", "ها", "ترین", "تری", "اتی")


def _stem(token: str) -> str:
    """ریشه‌یابی سبک فارسی: حذف پیشوند می‌ و پسوند جمع/عالی."""
    t = token
    if t.startswith("می‌"):
        t = t[2:]
    for suf in _SUFFIXES:
        if t.endswith(suf) and len(t) - len(suf) >= 3:
            t = t[: -len(suf)]
            break
    return t


def tokenize(text: str):
    """توکنیزه + تفکیک نیم‌فاصله + ریشه‌یابی سبک.

    نیم‌فاصله تفکیک می‌شود تا «گزارش‌ها» و «گزارش» و «گزارش‌های» همه به
    یک توکن برسند و جستجو با هر دو شکل نوشتاری (نیم‌فاصله/فاصله) کار کند.
    """
    out = []
    for tok in _TOKEN_RE.findall(text.lower()):
        parts = tok.split("\u200c")  # نیم‌فاصله
        for t in parts:
            if t in STOPWORDS or len(t) <= 1:
                continue
            out.append(_stem(t))
    return out


def _bm25_scores(query_tokens, docs_tokens):
    n = len(docs_tokens) or 1
    df = {}
    for toks in docs_tokens:
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    scores = []
    for toks in docs_tokens:
        tf = {}
        for t in toks:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        for qt in query_tokens:
            f = tf.get(qt, 0)
            if f:
                d = df.get(qt, 0)
                idf = math.log((n - d + 0.5) / (d + 0.5) + 1)
                s += idf * (f * 2.2) / (f + 1.2)
        scores.append(s)
    return scores


def build_full_context(force: bool = False):
    """تمام دانش محصول در یک متن: همه قطعات مستندات (به ترتیب) + همه FAQهای فعال.

    مستندات محصول فعلی حدود ۲۵ هزار کاراکتر است و بدون مشکل در پنجره
    کانتکست مدل‌های امروزی جا می‌شود؛ مدل حالا به همه‌چیز دسترسی دارد.
    خروجی: (docs_text, faqs_text)
    """
    now = time.time()
    if not force and _FULL_CACHE["ts"] and now - _FULL_CACHE["ts"] < _FULL_TTL:
        return _FULL_CACHE["text"], _FULL_CACHE["faqs"]

    parts = []
    for c in KnowledgeChunk.objects.select_related("doc").all():
        parts.append(f"### {c.title}\n{c.text}")
    docs = "\n\n".join(parts)

    faq_lines = ["پرسش‌های متداول ثبت‌شده (این‌ها را ترجیح بده):"]
    for f in FAQ.objects.filter(active=True).order_by("id"):
        faq_lines.append(f"س: {f.question}\nج: {f.answer}")
    faqs = "\n".join(faq_lines) if FAQ.objects.filter(active=True).exists() else ""

    _FULL_CACHE.update(text=docs, faqs=faqs, ts=now)
    return docs, faqs


def search_knowledge(query: str, k: int = 4):
    """خروجی: [(chunk, score)] مرتب‌شده نزولی، فقط اسکور مثبت.

    عنوان هر قطعه هم ایندکس می‌شود (با وزن بیشتر) — واژه‌های نادر مثل
    «ژئوفنس» اغلب فقط در عنوان‌اند و بدون این اصلاح هرگز پیدا نمی‌شدند.
    """
    chunks = list(KnowledgeChunk.objects.select_related("doc").all())
    if not chunks:
        return []
    q = tokenize(query)
    if not q:
        return []
    docs_tokens = []
    for c in chunks:
        title_toks = tokenize(c.title or "")
        docs_tokens.append(title_toks + title_toks + tokenize(c.text))
    scores = _bm25_scores(q, docs_tokens)
    ranked = sorted(zip(chunks, scores), key=lambda x: -x[1])[:k]
    return [(c, s) for c, s in ranked if s > 0]


def search_faq(query: str):
    """بهترین FAQ منطبق یا None.

    هم پرسش و هم پاسخ FAQ ایندکس می‌شود؛ در غیر این صورت FAQ فقط وقتی
    پیدا می‌شد که کاربر سوال را دقیقاً با همان کلمات کتابخانه بنویسد.
    """
    faqs = list(FAQ.objects.filter(active=True))
    if not faqs:
        return None
    q = tokenize(query)
    if not q:
        return None
    toks = [tokenize(f.question) + tokenize(f.answer) for f in faqs]
    scores = _bm25_scores(q, toks)
    scored = list(zip(faqs, scores, toks))
    best, score, best_toks = max(scored, key=lambda x: x[1])
    # مطابقت حداقل دو واژه معنادار لازم است تا یک کلمه عمومی (مثل «چقدر»)
    # FAQ اشتباهی را فعال نکند
    overlap = len(set(q) & set(best_toks))
    if score < 2.5 or overlap < 2:
        return None
    return best

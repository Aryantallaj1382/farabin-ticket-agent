"""ورود اسناد دانش (پوشه knowledge/) به دیتابیس برای RAG.
اجرا: python manage.py ingest_docs
"""
import re
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.agent.models import KnowledgeChunk, KnowledgeDoc

SECTION_RE = re.compile(r"\n(?=#{1,3} )")


def chunk_text(text: str, size: int = 800, overlap: int = 120):
    paras = [p.strip() for p in text.split("\n\n") if p.strip()]
    out, buf = [], ""
    for p in paras:
        if len(buf) + len(p) + 2 <= size:
            buf = (buf + "\n\n" + p).strip()
            continue
        if buf:
            out.append(buf)
        if len(p) <= size:
            buf = p
        else:
            for i in range(0, len(p), size - overlap):
                out.append(p[i : i + size])
            buf = ""
    if buf:
        out.append(buf)
    return out


class Command(BaseCommand):
    help = "ورود اسناد پوشه knowledge/ به دیتابیس (RAG)"

    def handle(self, *args, **options):
        kb_dir = Path(settings.BASE_DIR) / "knowledge"
        files = sorted(kb_dir.glob("*.md")) + sorted(kb_dir.glob("*.txt"))
        if not files:
            self.stdout.write(self.style.WARNING(f"فایلی در {kb_dir} پیدا نشد"))
            return

        total_chunks = 0
        for f in files:
            text = f.read_text(encoding="utf-8").strip()
            doc, created = KnowledgeDoc.objects.update_or_create(
                title=f.stem, defaults={"source_file": f.name, "active": True}
            )
            doc.chunks.all().delete()

            sections = [s.strip() for s in SECTION_RE.split("\n" + text) if s.strip()]
            seq = 0
            for section in sections:
                lines = section.split("\n", 1)
                title = lines[0].lstrip("# ").strip()[:200] if lines[0].startswith("#") else doc.title
                body = lines[1] if (len(lines) > 1 and lines[0].startswith("#")) else section
                for chunk in chunk_text(body):
                    KnowledgeChunk.objects.create(doc=doc, seq=seq, title=title, text=chunk)
                    seq += 1
            total_chunks += seq
            self.stdout.write(self.style.SUCCESS(f"{'جدید' if created else 'به‌روزرسانی'}: {f.name} → {seq} قطعه"))

        self.stdout.write(self.style.SUCCESS(f"مجموع: {total_chunks} قطعه دانش آماده است"))

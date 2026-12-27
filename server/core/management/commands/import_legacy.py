"""Snapshot the old SQLite file in memory. Never run the legacy Django models."""
from contextlib import closing
from datetime import UTC
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
import re
import sqlite3
from urllib.parse import unquote, urlsplit

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand, CommandError
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils.dateparse import parse_datetime
from django.utils.text import slugify
from PIL import Image

from core.models import AnimeEntry, Attachment, ContentItem, SiteSettings, Visibility


class LegacyText(HTMLParser):
    """Keep paragraphs, headings, lists, original comments and local illustration slots."""

    def __init__(self):
        super().__init__()
        self.lines = []
        self.images = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "iframe"):
            self.skip += 1
        if self.skip:
            return
        if tag in ("br", "p", "div", "li", "h1", "h2", "h3"):
            self.lines.append("\n\n" if tag == "p" else "\n")
        if tag == "img":
            parts = urlsplit(dict(attrs).get("src") or "")
            if not parts.netloc and not parts.scheme and parts.path.startswith("/media/"):
                self.images.append(unquote(parts.path[7:]))
                self.lines.append(f"\n\n[[image:{len(self.images)}]]\n\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "iframe"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, data):
        if not self.skip:
            self.lines.append(data.replace("\r", "").replace("\n", " "))

    def text(self):
        return re.sub(r"\n{3,}", "\n\n", "\n".join(x.strip() for x in "".join(self.lines).splitlines())).strip()


def parse_time(value):
    dt = parse_datetime(str(value))
    if not dt:
        raise CommandError("旧时间戳无法解析")
    # Django USE_TZ writes UTC-naive strings into SQLite.
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def safe_media(root, path):
    if not path:
        return ""
    file = (root / path).resolve()
    if not file.is_relative_to(root) or not file.is_file():
        raise CommandError("旧媒体缺失或超出媒体目录，请检查本地备份")
    with Image.open(file) as im:
        ext = {"JPEG":"jpg", "PNG":"png", "WEBP":"webp", "GIF":"gif"}.get(im.format)
        im.verify()
    if not ext:
        raise CommandError("旧媒体格式暂不支持")
    data = file.read_bytes()
    name = f"legacy/{sha256(data).hexdigest()}.{ext}"
    if default_storage.exists(name):
        return name
    return default_storage.save(name, ContentFile(data))


def schedule(text):
    section = ""
    for line in text.splitlines():
        line = line.strip()
        if line.rstrip("：:") in {"新作", "续作", "原创"}:
            section = line.rstrip("：:")
        elif section and line and not line.startswith("[[image:"):
            title, _, review = line.partition("（")
            yield section, title.strip(), review.rstrip("）")


class Command(BaseCommand):
    help = "从旧站内存快照导入文章、手记和 2026 年 7 月追番计划。重复执行保留本站修改。"

    def add_arguments(self, parser):
        parser.add_argument("--source",default=str(settings.BASE_DIR.parent.parent / "db.sqlite3"))
        parser.add_argument("--dry-run",action="store_true",help="仅检查源记录数量，不写数据库及媒体")

    def handle(self, *args, **options):
        source = Path(options["source"]).resolve()
        if not source.is_file():
            raise CommandError("未找到旧数据库")
        legacy_media = (source.parent / "media").resolve()
        with closing(sqlite3.connect(":memory:")) as snap:
            with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)) as src:
                src.execute("PRAGMA query_only=ON")
                src.backup(snap)
            snap.row_factory = sqlite3.Row
            if snap.execute("pragma quick_check").fetchone()[0] != "ok" or snap.execute("pragma foreign_key_check").fetchone():
                raise CommandError("源库完整性检查失败")
            blogs = snap.execute("""SELECT b.*,c.name category FROM resume_blogpost b
                LEFT JOIN resume_blogcategory c ON b.category_id=c.id ORDER BY b.id""").fetchall()
            diaries = snap.execute("SELECT * FROM resume_exhibitiondiary ORDER BY id").fetchall()
        if options["dry_run"]:
            self.stdout.write(f"博客 {len(blogs)}，手记 {len(diaries)}，源文件只读，无写入。")
            return
        self.import_snapshot(blogs, diaries, legacy_media)

    @transaction.atomic
    def import_snapshot(self, blogs, diaries, media):
        SiteSettings.objects.get_or_create(pk=1)
        articles = anime = 0
        for row in blogs:
            uid = row["id"]
            when = parse_time(row["created_at"])
            html = LegacyText()
            html.feed(row["content"] or "")
            html.close()
            body = html.text()
            planned = row["title"].replace(" ", "") == "2026年7月追番表"
            # Old demo posts and other unreviewed material stay unpublished by default.
            public = planned and bool(row["is_published"])
            slug = slugify(row["slug"] or "")[:145] or f"blog-{uid}"
            post, new = ContentItem.objects.get_or_create(
                legacy_app="resume.BlogPost", legacy_pk=uid,
                defaults={
                    "title":row["title"],"slug":slug,"kind":"blog","category":row["category"] or "",
                    "tags":(row["tags"] or "")[:320],"body":body,
                    "summary":(row["excerpt"] or ("这一季准备追的续作、新作和原创动画。" if planned else ""))[:1000],
                    "visibility":Visibility.PUBLIC if public else Visibility.DRAFT,
                    "publish_at":when if public else None,"created_at":when,
                })
            if new:
                post.cover = safe_media(media,row["cover_image"])
                post.save(update_fields=["cover"])
                for i,path in enumerate(html.images,1):
                    Attachment.objects.create(item=post,label=f"正文插图 {i}",file=safe_media(media,path),inline=True)
                articles += 1
            if planned:
                for section,title,review in schedule(body):
                    key = f"resume.BlogPost:{uid}:" + sha256(title.encode()).hexdigest()[:32]
                    entry, made = AnimeEntry.objects.get_or_create(legacy_key=key, defaults={
                        "title":title, "season":"2026-07","section":section,
                        "review":review,"status":"planned","is_public":public,
                    })
                    anime += int(made)
        for row in diaries:
            obj, new = ContentItem.objects.get_or_create(
                legacy_app="resume.ExhibitionDiary", legacy_pk=row["id"],
                defaults={
                    "title":row["title"] or f"旧手记 {row['id']}", "slug":f"journal-{row['id']}",
                    "kind":"journal","visibility":"draft", "created_at":parse_time(row["created_at"]),
                    "is_featured":bool(row["is_featured"]),
                })
            if new:
                obj.cover = safe_media(media,row["image"])
                obj.save(update_fields=["cover"])
                articles += 1
        self.stdout.write(self.style.SUCCESS(f"新增内容 {articles}，追番计划 {anime}。已有记录保留原值。"))

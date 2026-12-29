"""Tests for the offline QQ backup and export parser."""
from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

try:
    from .parse_qq_chat import (
        Message,
        extract_qq_backup,
        iter_text_messages,
        parse_export,
        qq_backup_report,
        safe_member_name,
        summarize,
    )
except ImportError:  # unittest discover imports files under scripts as top-level modules.
    from parse_qq_chat import (
        Message,
        extract_qq_backup,
        iter_text_messages,
        parse_export,
        qq_backup_report,
        safe_member_name,
        summarize,
    )


class QQParserTests(TestCase):
    def test_backup_report_recognizes_qq_private_database_header(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.bak"
            with ZipFile(source, "w") as archive:
                archive.writestr("db/a", b"SQLite header 3\0private")
                archive.writestr("files/0/image", b"encrypted")
            report = qq_backup_report(source)
            self.assertEqual(report["zip_entries"], 2)
            self.assertEqual(report["message_status"], "unsupported_qq_private_format")
            self.assertEqual(report["databases"][0]["format"], "qq-private-sqlite-like")
            self.assertEqual(len(report["attachments"]), 1)

    def test_backup_extraction_rejects_traversal_and_preserves_source(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.bak"
            with ZipFile(source, "w") as archive:
                archive.writestr("../outside", b"bad")
            with self.assertRaises(ValueError):
                extract_qq_backup(source, Path(folder) / "out")
            self.assertTrue(source.is_file())

    def test_text_export_parses_multiline_messages_and_redacts_pii(self):
        lines = [
            "[2026-12-25 20:13] 小明：电话 13800138000，QQ 123456789",
            "下一行内容",
            "2026-12-25 20:14 小红：看看 https://example.com/a",
        ]
        messages = list(iter_text_messages(lines))
        self.assertEqual(messages[0].sender, "小明")
        self.assertIn("<phone>", messages[0].text)
        self.assertIn("<qq>", messages[0].text)
        self.assertIn("下一行内容", messages[0].text)
        self.assertEqual(messages[1].sender, "小红")
        self.assertIn("<url>", messages[1].text)

    def test_json_export_and_anonymized_summary(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.json"
            source.write_text(json.dumps({"messages": [
                {"sender": "甲", "content": "hello", "time": "2026-12-25 10:00"},
                {"sender": "乙", "content": "hi", "time": "2026-12-26 10:00"},
                {"sender": "甲", "content": "again", "time": "2026-12-26 11:00"},
            ]}, ensure_ascii=False), encoding="utf-8")
            messages, summary = parse_export(source, anonymize=True)
            self.assertEqual([item.sender for item in messages], ["群友01", "群友02", "群友01"])
            self.assertEqual(summary["messages"], 3)
            self.assertEqual(summary["participants"], 2)
            self.assertEqual(summary["participant_stats"][0]["messages"], 2)

    def test_json_summary_without_timestamps_is_still_usable(self):
        messages, summary = summarize([Message("甲", "内容")])
        self.assertEqual(summary["participants"], 1)
        self.assertIsNone(summary["first_seen"])
        self.assertEqual(messages[0].sender, "甲")

    def test_jsonl_export_parses_one_record_per_line(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.jsonl"
            source.write_text(
                '{"sender":"甲","message":"第一条"}\n{"sender":"乙","message":"第二条"}\n',
                encoding="utf-8",
            )
            messages, summary = parse_export(source)
            self.assertEqual([item.sender for item in messages], ["甲", "乙"])
            self.assertEqual(summary["messages"], 2)

    def test_qq_exporter_csv_is_supported(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.csv"
            source.write_text(
                "时间,发送方,发送者,内容\n2026-12-25 10:00,成员,甲,第一条\n",
                encoding="utf-8-sig",
            )
            messages, summary = parse_export(source)
            self.assertEqual(messages[0].sender, "甲")
            self.assertEqual(messages[0].timestamp, "2026-12-25 10:00:00")
            self.assertEqual(summary["messages"], 1)

    def test_qq_exporter_html_retains_nickname_and_filters_placeholder_cards(self):
        with TemporaryDirectory() as folder:
            source = Path(folder) / "chat.html"
            source.write_text(
                """<!doctype html><html><body>
                <div class='m'><div class='av'>成</div><div class='body'><div class='nm'>成员</div><div class='bub'>[语音]</div><time>1970-01-01 08:00:00</time></div></div>
                <div class='m'><div class='av'>悠</div><div class='body'><div class='nm'>悠远的苍穹</div><div class='bub'>这算啥</div><time>2026-12-25 20:13:00</time></div></div>
                </body></html>""",
                encoding="utf-8",
            )
            messages, summary = parse_export(source)
            self.assertEqual(len(messages), 1)
            self.assertEqual(messages[0].sender, "悠远的苍穹")
            self.assertEqual(messages[0].text, "这算啥")
            self.assertEqual(summary["participants"], 1)

    def test_safe_member_name_rejects_absolute_and_backslash_paths(self):
        for value in ("../x", "/x", "C:/x", "a\\b"):
            with self.assertRaises(ValueError):
                safe_member_name(value)

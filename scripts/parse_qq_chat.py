"""Safely inspect QQ backups and parse exported chat text for local use.

QQ's ``.bak`` backup is a ZIP container, but its databases use QQ's private
encrypted format.  This tool deliberately does not bypass that format.  It
reports the container, optionally extracts it into a new directory, and parses
the TXT/HTML/JSON export produced after restoring the backup in QQ.

Examples::

    python scripts/parse_qq_chat.py "chat.bak" --output-dir .local/qq-report
    python scripts/parse_qq_chat.py "chat.bak" --output-dir .local/qq-raw --extract-bak
    python scripts/parse_qq_chat.py "chat.txt" --output-dir .local/qq-import
    python scripts/parse_qq_chat.py "chat.html" --output-dir .local/qq-import --anonymize

The tool is offline.  It never uploads a file or calls an external service.
By default, phone numbers, QQ numbers and URLs are redacted in parsed text.
Use ``--keep-sensitive`` only for a local, disposable working copy.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import shutil
import zipfile
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path, PurePosixPath
from typing import Any, ClassVar

QQ_DB_HEADER = b"SQLite header 3\0"
MESSAGE_EXTENSIONS = {".txt", ".html", ".htm", ".json", ".jsonl", ".ndjson", ".csv"}
TIMESTAMP = r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}(?:[ T]\d{1,2}:\d{2}(?::\d{2})?)?"
TIMESTAMP_RE = re.compile(rf"^{TIMESTAMP}$")
BRACKET_RE = re.compile(
    rf"^\s*\[(?P<timestamp>{TIMESTAMP})\]\s*(?P<sender>[^:：\[\]]{{1,100}}?)\s*[:：]\s*(?P<text>.*)\s*$"
)
INLINE_RE = re.compile(
    rf"^\s*(?P<timestamp>{TIMESTAMP})\s+(?P<sender>[^:：\[\]]{{1,100}}?)\s*[:：]\s*(?P<text>.*)\s*$"
)
SENDER_TIME_RE = re.compile(
    rf"^\s*(?P<sender>[^:：\[\]]{{1,100}}?)\s+(?P<timestamp>{TIMESTAMP})\s*$"
)
TIME_ONLY_RE = re.compile(rf"^\s*(?P<timestamp>{TIMESTAMP})\s*$")
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
QQ_RE = re.compile(r"(?<!\d)\d{6,12}(?!\d)")
URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>]+")
SEPARATOR_RE = re.compile(r"^\s*(?:[-_=]{3,}|消息记录|聊天记录|以下为消息)\s*$")


@dataclass(frozen=True)
class Message:
    sender: str
    text: str
    timestamp: str | None = None
    source_line: int | None = None


class TextCollector(HTMLParser):
    """Turn an HTML export into readable lines without third-party packages."""

    BLOCK_TAGS: ClassVar[set[str]] = {"br", "p", "div", "li", "tr", "h1", "h2", "h3", "section"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self.current: list[str] = []

    def _flush(self) -> None:
        line = "".join(self.current).strip()
        if line:
            self.lines.append(line)
        self.current = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in self.BLOCK_TAGS:
            self._flush()

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in self.BLOCK_TAGS:
            self._flush()

    def handle_data(self, data: str) -> None:
        self.current.append(data)

    def close(self) -> None:
        super().close()
        self._flush()


class QQHTMLMessageParser(HTMLParser):
    """Parse the message cards emitted by qq-chat-exporter.

    The exporter renders one ``div.m`` card per message.  The sender, body and
    timestamp live in separate nested elements, so flattening the whole page
    into lines loses their relationship and can turn the nickname into part of
    the message body.  This small parser keeps the card boundaries without
    requiring BeautifulSoup or another runtime dependency.
    """

    def __init__(self, redact: bool = True) -> None:
        super().__init__(convert_charrefs=True)
        self.redact = redact
        self.messages: list[Message] = []
        self.current: dict[str, str] | None = None
        self.message_depth: int | None = None
        self.field: str | None = None
        self.field_depth: int | None = None
        self.line_number = 0
        self.stack: list[str] = []

    @staticmethod
    def _classes(attrs: list[tuple[str, str | None]]) -> set[str]:
        values = dict(attrs).get("class") or ""
        return set(values.split())

    def _finish_message(self) -> None:
        if not self.current:
            return
        sender = clean_text(self.current["sender"], self.redact)
        text = clean_text(self.current["text"], self.redact)
        timestamp = normalize_timestamp(self.current["timestamp"])
        if sender and text:
            self.messages.append(Message(sender, text, timestamp, self.line_number))
        self.current = None
        self.message_depth = None
        self.field = None
        self.field_depth = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.line_number += 1
        self.stack.append(tag.lower())
        classes = self._classes(attrs)
        if tag.lower() == "div" and "m" in classes:
            # A malformed export should not make one broken card swallow the
            # rest of the file.
            self._finish_message()
            self.current = {"sender": "", "text": "", "timestamp": ""}
            self.message_depth = len(self.stack)
            return
        if self.current is None:
            return
        if tag.lower() == "div" and "nm" in classes:
            self.field = "sender"
            self.field_depth = len(self.stack)
        elif tag.lower() == "div" and "bub" in classes:
            self.field = "text"
            self.field_depth = len(self.stack)
        elif tag.lower() == "time":
            self.field = "timestamp"
            self.field_depth = len(self.stack)

    def handle_endtag(self, tag: str) -> None:
        lowered = tag.lower()
        if self.current is not None and self.field_depth == len(self.stack):
            self.field = None
            self.field_depth = None
        if self.current is not None and self.message_depth == len(self.stack) and lowered == "div":
            self._finish_message()
        if self.stack:
            self.stack.pop()

    def handle_data(self, data: str) -> None:
        if self.current is not None and self.field is not None:
            self.current[self.field] += data

    def close(self) -> None:
        super().close()
        self._finish_message()


def parse_qq_html(source: Path, redact: bool = True) -> list[Message]:
    """Parse qq-chat-exporter HTML while retaining actual sender names."""
    text, encoding = decode_text(source)
    parser = QQHTMLMessageParser(redact=redact)
    parser.feed(text)
    parser.close()
    if not parser.messages:
        raise ValueError(f"no qq-chat-exporter message cards recognized in HTML export ({encoding})")
    return [
        message
        for message in parser.messages
        if message.sender not in {"成员", ""}
        and not (message.timestamp or "").startswith("1970-")
    ]


def safe_member_name(name: str) -> PurePosixPath:
    """Reject absolute paths, traversal and Windows path tricks in ZIPs."""
    path = PurePosixPath(name)
    if (
        not name
        or "\\" in name
        or path.is_absolute()
        or ".." in path.parts
        or str(path) != name
        or (len(name) >= 2 and name[1] == ":")
    ):
        raise ValueError(f"unsafe ZIP member path: {name!r}")
    return path


def format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{size} B"


def qq_backup_report(source: Path, verify_zip: bool = False) -> dict[str, Any]:
    """Inspect a QQ ``.bak`` without extracting or modifying the source."""
    if not zipfile.is_zipfile(source):
        raise ValueError("the input is not a ZIP-based QQ .bak file")
    with zipfile.ZipFile(source) as archive:
        infos = archive.infolist()
        members = [safe_member_name(info.filename) for info in infos]
        bad_member = archive.testzip() if verify_zip else None
        databases: list[dict[str, Any]] = []
        attachments: list[dict[str, Any]] = []
        other: list[dict[str, Any]] = []
        for info, member in zip(infos, members):
            row = {"path": member.as_posix(), "bytes": info.file_size, "compressed_bytes": info.compress_size}
            if member.parts and member.parts[0].lower() == "db":
                with archive.open(info) as stream:
                    header = stream.read(len(QQ_DB_HEADER))
                databases.append({**row, "format": "qq-private-sqlite-like" if header == QQ_DB_HEADER else "unknown"})
            elif member.parts and member.parts[0].lower() == "files":
                attachments.append(row)
            else:
                other.append(row)
        return {
            "kind": "qq_backup",
            "source_name": source.name,
            "source_bytes": source.stat().st_size,
            "source_size": format_bytes(source.stat().st_size),
            "zip_entries": len(infos),
            "zip_verified": verify_zip,
            "bad_member": bad_member,
            "databases": databases,
            "attachments": attachments,
            "other_entries": other,
            "direct_messages": 0,
            "message_status": "unsupported_qq_private_format",
            "message_status_detail": (
                "QQ 的 db 条目使用 SQLite header 3 和专用加密格式，不能由此工具直接解密。"
                "请在 QQ 中恢复后导出 TXT、HTML 或 JSON，再使用本工具解析。"
            ),
        }


def extract_qq_backup(source: Path, destination: Path) -> dict[str, Any]:
    """Extract a backup into a new directory after validating every member path."""
    if destination.exists():
        raise FileExistsError(f"output already exists: {destination}")
    destination.mkdir(parents=True, mode=0o700)
    try:
        with zipfile.ZipFile(source) as archive:
            infos = archive.infolist()
            paths = [safe_member_name(info.filename) for info in infos]
            if len(paths) != len(set(paths)):
                raise ValueError("ZIP contains duplicate member paths")
            total = 0
            for info, member in zip(infos, paths):
                target = (destination / Path(*member.parts)).resolve()
                if not target.is_relative_to(destination.resolve()):
                    raise ValueError(f"unsafe extraction target: {member}")
                if info.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source_stream, target.open("xb") as target_stream:
                    shutil.copyfileobj(source_stream, target_stream, length=1024 * 1024)
                total += info.file_size
        return {"destination": str(destination), "entries": len(infos), "bytes": total, "size": format_bytes(total)}
    except Exception:
        shutil.rmtree(destination, ignore_errors=True)
        raise


def decode_text(source: Path) -> tuple[str, str]:
    raw = source.read_bytes()
    candidates: list[tuple[float, str, str]] = []
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ("utf-16", "utf-8-sig", "gb18030")
    elif raw.startswith(b"\xef\xbb\xbf"):
        encodings = ("utf-8-sig", "utf-16", "gb18030")
    else:
        encodings = ("utf-8-sig", "gb18030", "utf-16")
    for encoding in encodings:
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        replacement = text.count("�") / max(1, len(text))
        controls = sum(1 for char in text if ord(char) < 9 or 14 <= ord(char) < 32)
        nulls = text.count("\x00") / max(1, len(text))
        chinese = sum("\u4e00" <= char <= "\u9fff" for char in text)
        printable = sum(char.isprintable() or char in "\r\n\t" for char in text) / max(1, len(text))
        score = printable * 10 + chinese * 0.0001 - replacement * 100 - (controls / max(1, len(text))) * 20 - nulls * 100
        candidates.append((score, encoding, text))
    if not candidates:
        return raw.decode("utf-8", errors="replace"), "utf-8-replace"
    _, encoding, text = max(candidates, key=lambda item: item[0])
    return text, encoding


def clean_text(value: str, redact: bool) -> str:
    value = re.sub(r"\s+", " ", value).strip()
    if not redact:
        return value
    value = PHONE_RE.sub("<phone>", value)
    value = QQ_RE.sub("<qq>", value)
    return URL_RE.sub("<url>", value)


def plausible_sender(value: str) -> bool:
    value = value.strip()
    return bool(value and len(value) <= 100 and not SEPARATOR_RE.match(value) and "\n" not in value)


def iter_text_messages(lines: Iterable[str], redact: bool = True) -> Iterator[Message]:
    """Parse common QQ copy/export layouts while retaining unrecognized lines."""
    current: Message | None = None
    pending_timestamp: str | None = None
    pending_sender: str | None = None

    def flush() -> Message | None:
        nonlocal current
        if current is None:
            return None
        result = Message(current.sender, clean_text(current.text, redact), current.timestamp, current.source_line)
        current = None
        return result if result.text else None

    for number, raw_line in enumerate(lines, 1):
        line = raw_line.strip()
        if not line:
            continue
        if SEPARATOR_RE.match(line):
            result = flush()
            if result:
                yield result
            pending_timestamp = pending_sender = None
            continue
        match = BRACKET_RE.match(line) or INLINE_RE.match(line)
        if match:
            result = flush()
            if result:
                yield result
            pending_timestamp = pending_sender = None
            current = Message(match.group("sender").strip(), match.group("text"), match.group("timestamp"), number)
            continue
        match = SENDER_TIME_RE.match(line)
        if match:
            result = flush()
            if result:
                yield result
            pending_sender = match.group("sender").strip()
            pending_timestamp = match.group("timestamp")
            continue
        match = TIME_ONLY_RE.match(line)
        if match:
            result = flush()
            if result:
                yield result
            pending_timestamp = match.group("timestamp")
            pending_sender = None
            continue
        if pending_timestamp and pending_sender is None and plausible_sender(line):
            pending_sender = line
            continue
        if pending_timestamp and pending_sender:
            current = Message(pending_sender, line, pending_timestamp, number)
            pending_timestamp = pending_sender = None
            continue
        if current is not None:
            current = Message(current.sender, f"{current.text}\n{line}", current.timestamp, current.source_line)
            continue

    result = flush()
    if result:
        yield result


def html_lines(text: str) -> list[str]:
    parser = TextCollector()
    parser.feed(text)
    parser.close()
    return parser.lines


SENDER_KEYS = ("sender", "nickname", "nick", "name", "author", "from", "user")
TEXT_KEYS = ("text", "content", "message", "body", "msg")
TIME_KEYS = ("timestamp", "time", "date", "datetime", "created_at", "sent_at")


def find_value(record: dict[str, Any], keys: tuple[str, ...]) -> Any:
    lowered = {str(key).lower(): value for key, value in record.items()}
    for key in keys:
        if key in lowered and lowered[key] not in (None, ""):
            return lowered[key]
    return None


def json_records(value: Any) -> Iterator[dict[str, Any]]:
    if isinstance(value, list):
        for item in value:
            yield from json_records(item)
    elif isinstance(value, dict):
        sender = find_value(value, SENDER_KEYS)
        text = find_value(value, TEXT_KEYS)
        if sender is not None and text is not None and not isinstance(text, (dict, list)):
            yield {"sender": str(sender), "text": str(text), "timestamp": find_value(value, TIME_KEYS)}
        else:
            for child in value.values():
                yield from json_records(child)


def parse_json(source: Path, redact: bool) -> list[Message]:
    text, _ = decode_text(source)
    value = json.loads(text)
    messages = []
    for index, record in enumerate(json_records(value), 1):
        timestamp = str(record["timestamp"]) if record.get("timestamp") is not None else None
        messages.append(Message(record["sender"].strip(), clean_text(record["text"], redact), timestamp, index))
    return [message for message in messages if message.sender and message.text]


def parse_jsonl(source: Path, redact: bool) -> list[Message]:
    text, _ = decode_text(source)
    messages: list[Message] = []
    for index, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        value = json.loads(line)
        records = list(json_records(value))
        for record in records:
            timestamp = str(record["timestamp"]) if record.get("timestamp") is not None else None
            messages.append(Message(record["sender"].strip(), clean_text(record["text"], redact), timestamp, index))
    return [message for message in messages if message.sender and message.text]


def parse_csv(source: Path, redact: bool) -> list[Message]:
    text, _ = decode_text(source)
    reader = csv.DictReader(io.StringIO(text))
    messages: list[Message] = []
    for index, row in enumerate(reader, 2):
        sender = row.get("发送者") or row.get("sender") or row.get("昵称") or row.get("name") or row.get("发送方")
        content = row.get("内容") or row.get("content") or row.get("消息") or row.get("text")
        timestamp = row.get("时间") or row.get("timestamp") or row.get("time")
        if sender and content:
            messages.append(Message(sender.strip(), clean_text(content, redact), timestamp, index))
    return [message for message in messages if message.sender and message.text]


def normalize_timestamp(value: str | None) -> str | None:
    if not value:
        return None
    candidate = value.strip().replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            return datetime.strptime(candidate, fmt).isoformat(sep=" ")
        except ValueError:
            continue
    return candidate


def summarize(messages: list[Message], anonymize: bool = False) -> tuple[list[Message], dict[str, Any]]:
    counts = Counter(message.sender for message in messages)
    names = {name: f"群友{index:02d}" for index, (name, _) in enumerate(counts.most_common(), 1)} if anonymize else {}
    normalized = [
        Message(names.get(message.sender, message.sender), message.text, normalize_timestamp(message.timestamp), message.source_line)
        for message in messages
    ]
    by_sender: dict[str, dict[str, Any]] = {}
    for message in normalized:
        row = by_sender.setdefault(message.sender, {"messages": 0, "active_days": set(), "first_seen": None, "last_seen": None, "text_chars": 0})
        row["messages"] += 1
        row["text_chars"] += len(message.text)
        if message.timestamp:
            day = message.timestamp[:10]
            row["active_days"].add(day)
            row["first_seen"] = min(filter(None, [row["first_seen"], message.timestamp]), default=message.timestamp)
            row["last_seen"] = max(filter(None, [row["last_seen"], message.timestamp]), default=message.timestamp)
    participants = []
    for sender, row in sorted(by_sender.items(), key=lambda item: (-item[1]["messages"], item[0])):
        participants.append({"sender": sender, **row, "active_days": len(row["active_days"]), "representative_score": round(row["messages"] * 0.7 + len(row["active_days"]) * 0.3, 2)})
    summary = {
        "messages": len(normalized),
        "participants": len(participants),
        "first_seen": min((message.timestamp for message in normalized if message.timestamp), default=None),
        "last_seen": max((message.timestamp for message in normalized if message.timestamp), default=None),
        "redacted": True,
        "anonymized": anonymize,
        "participant_stats": participants,
    }
    return normalized, summary


def parse_export(source: Path, redact: bool = True, anonymize: bool = False) -> tuple[list[Message], dict[str, Any]]:
    suffix = source.suffix.lower()
    if suffix == ".json":
        messages = parse_json(source, redact)
    elif suffix in {".jsonl", ".ndjson"}:
        messages = parse_jsonl(source, redact)
    elif suffix == ".csv":
        messages = parse_csv(source, redact)
    elif suffix in {".html", ".htm"}:
        # qq-chat-exporter emits semantic message cards.  Prefer that parser so
        # the actual nickname is retained.  Fall back to generic HTML text for
        # other exporters that do not use the same card structure.
        try:
            messages = parse_qq_html(source, redact)
        except ValueError:
            text, encoding = decode_text(source)
            messages = list(iter_text_messages(html_lines(text), redact))
            if not messages:
                raise ValueError(f"no message rows recognized in HTML export ({encoding})")
    else:
        text, encoding = decode_text(source)
        messages = list(iter_text_messages(text.splitlines(), redact))
        if not messages:
            raise ValueError(f"no message rows recognized in text export ({encoding})")
    normalized, summary = summarize(messages, anonymize)
    summary["source_name"] = source.name
    summary["source_format"] = suffix.lstrip(".") or "text"
    summary["redacted"] = redact
    return normalized, summary


def write_export_result(messages: list[Message], summary: dict[str, Any], output: Path) -> None:
    output.mkdir(parents=True, exist_ok=True)
    with (output / "messages.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for message in messages:
            stream.write(json.dumps(asdict(message), ensure_ascii=False) + "\n")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="QQ .bak or a TXT/HTML/JSON export")
    parser.add_argument("--output-dir", type=Path, required=True, help="new local output directory")
    parser.add_argument("--extract-bak", action="store_true", help="extract all .bak members, including encrypted databases and media")
    parser.add_argument("--verify-zip", action="store_true", help="read every ZIP member to verify its CRC")
    parser.add_argument("--anonymize", action="store_true", help="replace sender names with 群友01, 群友02, ...")
    parser.add_argument("--keep-sensitive", action="store_true", help="do not redact phone numbers, QQ numbers or URLs")
    args = parser.parse_args(argv)
    source = args.input.expanduser().resolve()
    if not source.is_file():
        parser.error(f"input does not exist: {source}")
    if args.output_dir.exists():
        parser.error(f"output already exists: {args.output_dir}")
    output = args.output_dir.expanduser().resolve()
    if source.suffix.lower() == ".bak":
        report = qq_backup_report(source, args.verify_zip)
        output.mkdir(parents=True, mode=0o700)
        (output / "backup-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if args.extract_bak:
            extracted = extract_qq_backup(source, output / "raw")
            report["extracted"] = extracted
            (output / "backup-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"kind": report["kind"], "entries": report["zip_entries"], "databases": len(report["databases"]), "attachments": len(report["attachments"]), "messages": 0, "report": str(output / "backup-report.json")}, ensure_ascii=False))
        return 0
    try:
        messages, summary = parse_export(source, redact=not args.keep_sensitive, anonymize=args.anonymize)
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as error:
        parser.error(str(error))
    write_export_result(messages, summary, output)
    print(json.dumps({"kind": "chat_export", "messages": len(messages), "participants": summary["participants"], "output": str(output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BrokenPipeError:
        raise SystemExit(0)

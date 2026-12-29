"""Build privacy-preserving profiles for the QQ partner-match mini-game.

Input is the local ``messages.jsonl`` produced by ``parse_qq_chat.py``.  The
output contains only pseudonyms, aggregate counts and coarse trait scores.  No
message text, QQ number or original nickname is written unless ``--keep-names``
is explicitly requested for a disposable local report.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any


TRAITS: dict[str, tuple[str, ...]] = {
    "game": ("游戏", "王者", "原神", "崩铁", "崩坏", "绝区零", "鸣潮", "英雄联盟", "lol", "无畏契约", "apex", "吃鸡", "暗区", "二游", "手游", "steam", "cf", "星铁"),
    "anime": ("番", "动漫", "动画", "漫画", "角色", "老婆", "老公", "猫娘", "米哈游", "爱莉", "可爱", "萌", "cos"),
    "tech": ("ai", "模型", "代码", "python", "github", "接口", "服务器", "网站", "前端", "后端", "脚本", "编程", "算法", "数据库"),
    "life": ("吃", "饭", "奶茶", "宿舍", "学校", "上课", "考试", "睡", "起床", "外卖", "兼职", "天气", "旅游", "成都", "医院"),
    "humor": ("哈哈", "笑死", "绷", "抽象", "逆天", "草", "寄", "蚌", "难绷", "典", "乐", "6", "？", "!", "！"),
}
TRAIT_LABELS = {
    "game": "游戏同频",
    "anime": "二次元雷达",
    "tech": "折腾能力",
    "life": "生活感",
    "humor": "接梗气氛",
}

MEDIA_MARKERS = ("[语音]", "[视频]", "[图片]", "[表情]", "[无文本内容]", "[消息类型")
MENTION_RE = re.compile(r"@[^\s，。！？,!?]{1,32}")


def load_messages(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            value = json.loads(line)
            sender = str(value.get("sender", "")).strip()
            text = str(value.get("text", "")).strip()
            timestamp = str(value.get("timestamp", "") or "")
            if sender and text and not timestamp.startswith("1970-"):
                rows.append({"sender": sender, "text": text, "timestamp": timestamp})
    return rows


def count_traits(texts: list[str]) -> dict[str, int]:
    """Count messages that show each broad topic.

    A message counts at most once per trait. This keeps long copy-pastes and a
    repeated word from overwhelming the profile, while retaining a simple and
    explainable signal for the game.
    """
    normalized = [text.lower() for text in texts]
    return {
        name: sum(any(keyword in text for keyword in keywords) for text in normalized)
        for name, keywords in TRAITS.items()
    }


def relative_scores(values: dict[str, float], low: int = 20, high: int = 80) -> dict[str, int]:
    """Map values to a stable, deliberately non-extreme score range.

    Scores are based on average ranks among the selected representatives. A
    flat column becomes 50 for everyone. Keeping a margin at both ends avoids
    presenting a noisy keyword count as an absolute personality judgment.
    """
    if not values:
        return {}
    ordered = sorted(values.items(), key=lambda item: (item[1], item[0]))
    ranks: dict[str, float] = {}
    cursor = 0
    while cursor < len(ordered):
        end = cursor + 1
        while end < len(ordered) and ordered[end][1] == ordered[cursor][1]:
            end += 1
        rank = (cursor + end - 1) / 2
        for key, _ in ordered[cursor:end]:
            ranks[key] = rank
        cursor = end
    if len(ordered) == 1:
        return {ordered[0][0]: 50}
    return {
        key: round(low + (high - low) * ranks[key] / (len(ordered) - 1))
        for key in values
    }


def make_profiles(
    messages: list[dict[str, Any]],
    limit: int = 12,
    keep_names: bool = False,
    public_names: bool = False,
    include_nicknames: list[str] | None = None,
    source_group: str = "沙雕网友游戏生活聊天群",
) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for message in messages:
        grouped[message["sender"]].append(message)

    ranked = sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0]))
    selected = ranked[: max(2, limit)]
    trait_counts = {
        sender: count_traits([row["text"] for row in rows])
        for sender, rows in selected
    }
    trait_scores = {
        name: relative_scores({sender: counts[name] / max(1, len(grouped[sender])) for sender, counts in trait_counts.items()})
        for name in TRAITS
    }
    metric_values: dict[str, dict[str, float]] = defaultdict(dict)
    for sender, rows in selected:
        texts = [row["text"] for row in rows]
        active_days = len({row["timestamp"][:10] for row in rows if row["timestamp"]})
        media = sum(any(marker in text for marker in MEDIA_MARKERS) for text in texts)
        mentions = sum(bool(MENTION_RE.search(text)) for text in texts)
        metric_values["talkative"][sender] = len(rows)
        metric_values["steady"][sender] = active_days
        metric_values["long_form"][sender] = sum(len(text) for text in texts) / max(1, len(texts))
        metric_values["media"][sender] = media / max(1, len(rows))
        metric_values["social"][sender] = mentions / max(1, len(rows))
    metric_scores = {
        name: relative_scores(values)
        for name, values in metric_values.items()
    }
    profiles: list[dict[str, Any]] = []
    for index, (sender, rows) in enumerate(selected, 1):
        active_days = len({row["timestamp"][:10] for row in rows if row["timestamp"]})
        traits = {name: trait_scores[name][sender] for name in TRAITS}
        traits.update({name: metric_scores[name][sender] for name in metric_scores})
        profiles.append({
            "id": f"qq-{index:02d}",
            "displayName": sender if (keep_names or public_names) else f"群友{index:02d}",
            "nickname": sender if (keep_names or public_names) else f"群友{index:02d}",
            "traits": traits,
            "tagline": "、".join(TRAIT_LABELS[key] for key in sorted((key for key in TRAITS if traits[key] >= 45), key=lambda key: -traits[key])[:3]) or "安静观察型",
        })

    # A group owner may ask to keep a known nickname that is absent from the
    # damaged export. Mark it as manual and use neutral scores instead of
    # inventing chat-derived statistics.
    selected_names = {profile["nickname"] for profile in profiles}
    for nickname in include_nicknames or []:
        nickname = nickname.strip()
        if not nickname or nickname in selected_names:
            continue
        if len(profiles) >= max(2, limit):
            profiles.pop()
        profiles.append({
            "id": f"manual-{len(profiles) + 1:02d}",
            "displayName": nickname if (keep_names or public_names) else f"群友{len(profiles) + 1:02d}",
            "nickname": nickname if (keep_names or public_names) else f"群友{len(profiles) + 1:02d}",
            "traits": {name: 50 for name in (*TRAITS, "talkative", "steady", "long_form", "media", "social")},
            "tagline": "站长自定义卡",
            "manual": True,
        })
        selected_names.add(nickname)

    return {
        "version": 1,
        "privacy": "names-visible" if public_names else ("names-kept-locally" if keep_names else "pseudonyms-only"),
        "sourceGroup": source_group,
        "sourceMessages": len(messages),
        "participantsIncluded": len(profiles),
        "profiles": profiles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("messages", type=Path, help="messages.jsonl from parse_qq_chat.py")
    parser.add_argument("--output", type=Path, required=True, help="JSON output path")
    parser.add_argument("--limit", type=int, default=12, help="number of representative profiles")
    parser.add_argument("--source-group", default="沙雕网友游戏生活聊天群", help="human-readable group scope stored as metadata")
    parser.add_argument("--keep-names", action="store_true", help="keep original nicknames in a local report")
    parser.add_argument("--public-names", action="store_true", help="explicitly include QQ nicknames for the group-facing game")
    parser.add_argument("--include-nickname", action="append", default=[], help="keep a manually named card even when it is absent from the export")
    args = parser.parse_args()
    messages = load_messages(args.messages)
    if not messages:
        parser.error("no usable messages found")
    result = make_profiles(messages, limit=args.limit, keep_names=args.keep_names, public_names=args.public_names, include_nicknames=args.include_nickname, source_group=args.source_group)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"messages": len(messages), "profiles": len(result["profiles"]), "output": str(args.output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

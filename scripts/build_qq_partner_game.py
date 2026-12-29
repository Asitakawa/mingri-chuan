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

STYLE_MARKERS: dict[str, tuple[str, ...]] = {
    "media_forward": ("[视频]", "[图片]", "[表情]", "[文件]", "[合并转发]", "推荐群聊", "频道", "链接", "磁链", "magnet"),
    "spicy_forward": ("瑟图", "色图", "涩图", "大雷", "鉴赏", "来点", "合集", "小视频", "福利图"),
    "meme_reply": ("哈哈", "笑死", "绷", "草", "乐死", "典", "6", "难绷", "？", "!", "！"),
    "chaos_absurd": ("抽象", "逆天", "离谱", "什么鬼", "诗人", "发癫", "破防", "蚌", "无敌了"),
    "game_ranked": ("游戏", "原神", "崩铁", "绝区零", "鸣潮", "王者", "英雄联盟", "lol", "无畏契约", "apex", "吃鸡", "二游", "手游", "深塔", "满星", "练度", "卡池", "抽卡"),
    "game_analysis": ("角色", "版本", "强度", "机制", "配队", "定位", "补强", "解包", "攻略", "练度", "满星"),
    "anime_lore": ("番", "动漫", "动画", "漫画", "老婆", "老公", "新番", "mygo", "爱莉", "芙宁娜", "角色", "cos"),
    "tech_tinker": ("代码", "python", "github", "服务器", "网站", "脚本", "算法", "数据库", "模型", "ai", "接口", "前端", "后端", "cloudflare", "翻墙", "解包"),
    "care_food": ("吃饭", "吃", "外卖", "拼好饭", "奶茶", "饭", "宿舍", "上课", "考试", "上班", "医院", "天气", "国补"),
    "health_sleep": ("睡", "起床", "困", "熬夜", "休息", "医院", "生病", "发烧", "打针"),
    "card_draw": ("牌", "冥神", "卡池", "抽卡", "大保底", "歪了"),
    "long_rant": (),
    "group_host": (),
    "lowkey": (),
    "life_routine": (),
    "roleplay": (),
    "military": ("坦克", "VT4", "BMP", "炮", "军械", "狙击", "装甲"),
    "fan_support": ("粉丝", "应援", "可爱", "康酱", "德莉莎"),
    "deadpan": (),
}

# These are deliberately written as group-facing game copy rather than generic
# personality claims. They are based on the visible message patterns in the
# selected export, and avoid copying any message text into the public JSON.
PROFILE_OVERRIDES: dict[str, dict[str, Any]] = {
    "悠远的苍穹": {
        "styles": ["media_forward", "group_host", "game_ranked", "anime_lore"],
        "tagline": "链接投喂派 · 点名接话不让群里断档",
        "callout": "他像群里的外接硬盘，看到新视频、新角色和新话题就顺手投喂，还会精准点名把你拉进讨论。",
    },
    "我只玩麻辣神游和二游之光": {
        "styles": ["media_forward", "game_ranked", "lowkey"],
        "tagline": "视频投喂派 · 观点很少，素材管够",
        "callout": "这张卡的存在感主要靠投喂：话不一定多，但群里总会突然多出一个视频或一个新素材。",
    },
    "芙芙的康康酱": {
        "styles": ["spicy_forward", "meme_reply", "group_host", "anime_lore"],
        "tagline": "康酱频道 · 接梗、投喂和擦边鉴赏一起上",
        "callout": "她不是普通的聊天搭子，更像一个会接梗的频道主：能把群友的怪话接住，也会把新图和新话题继续往群里推。",
    },
    "MVP?躺赢狗!": {
        "styles": ["game_analysis", "long_rant", "game_ranked", "meme_reply"],
        "tagline": "强度复盘派 · 输了先写一篇申诉书",
        "callout": "这位的恋爱模式像赛后复盘：先解释为什么不是自己菜，再把版本、角色和队友逐条分析给你听。",
    },
    "🦌": {
        "styles": ["group_host", "media_forward", "care_food", "meme_reply"],
        "tagline": "群内转场王 · 表情和链接都能接上",
        "callout": "他擅长把一个话题转成下一段群聊，表情、链接和一句接话都能让现场继续热闹。",
    },
    "22岁青涩小妈林子鹓🍥": {
        "styles": ["chaos_absurd", "long_rant", "roleplay", "health_sleep", "game_ranked"],
        "tagline": "极度抽象 · 小妈人设和长文整活不分昼夜",
        "callout": "这张卡的核心不是稳定，而是极度抽象：上一秒还在报作息，下一秒就能切进小妈人设、游戏梗和一整篇离谱长文。",
    },
    "真心": {
        "styles": ["tech_tinker", "anime_lore", "long_rant", "media_forward"],
        "tagline": "考据折腾派 · 看到设定就想拆开研究",
        "callout": "遇到角色、设定或新工具，他更像会把零件拆出来研究的同好，适合喜欢认真聊细节的人。",
    },
    "妹妹加我给你吃10元拼好饭": {
        "styles": ["spicy_forward", "media_forward", "care_food", "group_host"],
        "tagline": "拼好饭只是表面 · 职业是瑟图搬运",
        "callout": "名字负责管饭，聊天记录负责搬图：她的专长是把瑟图、频道和群友反应一起打包投喂。",
    },
    "凉梦": {
        "styles": ["game_analysis", "tech_tinker", "game_ranked", "group_host"],
        "tagline": "攻略推理派 · 先算机制，再决定抽不抽",
        "callout": "适合把游戏当问题来解的人：角色、版本和配队会被拿出来推理，最后才决定要不要下场。",
    },
    "两个吃闲饭的(206发出雾切，94发无瓦)自律ing": {
        "styles": ["care_food", "health_sleep", "lowkey", "life_routine"],
        "tagline": "饭点生活派 · 自律和吃饭都要打卡",
        "callout": "这张卡没有花活滤镜，关键词就是吃饭、作息和把日子过下去，像一个会提醒你别忘了生活的人。",
    },
    "本牌佬，只取冥神，不取对象": {
        "styles": ["card_draw", "deadpan", "group_host", "anime_lore"],
        "tagline": "冥神优先 · 恋爱题也要先看卡池",
        "callout": "他的感情观已经被卡牌游戏接管：可以聊对象，但只要卡池一开，冥神永远排在第一顺位。",
    },
    "亘古冥辉": {
        "styles": ["game_analysis", "tech_tinker", "anime_lore"],
        "tagline": "机制拆解派 · 把角色当系统研究",
        "callout": "比起起哄，他更愿意把角色、机制和版本拆开讲清楚，适合能接受长时间讨论的人。",
    },
    "神经VT4学妹不会遇到吞后效的BMP-2M学姐": {
        "styles": ["military", "game_ranked", "care_food", "chaos_absurd"],
        "tagline": "军械梗生活派 · 说着坦克也不忘吃饭",
        "callout": "这张卡的频道很明确：军械和游戏梗可以突然拐进生活话题，严肃名词和沙雕语气放在同一条消息里。",
    },
    "德莉莎世界第一可爱": {
        "styles": ["media_forward", "meme_reply", "fan_support"],
        "tagline": "表情包应援派 · 先发图，再决定说什么",
        "callout": "她的交流方式很像移动表情包仓库，图先到场，气氛先被抬起来，再慢慢接上群里的话。",
    },
    "风拂过": {
        "styles": ["lowkey", "game_ranked", "care_food"],
        "tagline": "低频上线型 · 出现时总能接住重点",
        "callout": "不是全天候刷屏的人，偶尔出现却能接上游戏和日常话题，适合喜欢留白感的人。",
    },
    "自律ing...": {
        "styles": ["spicy_forward", "long_rant", "meme_reply", "media_forward", "tech_tinker"],
        "tagline": "长文整活派 · 抽卡事故和瑟图鉴赏并存",
        "callout": "他能把抽卡翻车写成连续剧，也能突然进入瑟图鉴赏频道，属于话题跨度很大但辨识度很高的那种人。",
    },
    "康酱二号粉丝": {
        "styles": ["fan_support", "meme_reply", "spicy_forward", "anime_lore"],
        "tagline": "应援跟帖派 · 康酱宇宙的二号观众",
        "callout": "他的核心玩法是跟帖、应援和把群里已经很怪的梗再推高一点，适合喜欢热闹的人。",
    },
    "卧室里放片把自己关在门外cos无能的丈夫": {
        "styles": ["spicy_forward", "meme_reply", "media_forward", "care_food"],
        "tagline": "黄油梗现场派 · 看到怪东西就先接一手",
        "callout": "这张卡很少走正经路线，群里出现奇怪链接、黄油梗或离谱新闻时，他通常是第一批把现场接住的人。",
    },
    "向……？": {
        "styles": ["anime_lore", "game_ranked", "group_host", "card_draw"],
        "tagline": "角色咨询派 · 抽卡前先问清楚值不值",
        "callout": "他的聊天像角色问答窗口，抽卡规律、角色定位和版本变化会被反复确认，认准了就很专一。",
    },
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


def count_styles(texts: list[str]) -> dict[str, float]:
    """Extract normalized style signals without keeping message text."""
    lowered = [text.lower() for text in texts]
    size = max(1, len(texts))
    styles: dict[str, float] = {}
    for style, markers in STYLE_MARKERS.items():
        if style == "long_rant":
            styles[style] = sum(len(text) >= 120 for text in texts) / size
        elif style == "group_host":
            styles[style] = sum("@" in text or "回复消息" in text for text in texts) / size
        elif style == "lowkey":
            styles[style] = max(0.0, 1.0 - min(1.0, len(texts) / 9000))
        elif style == "life_routine":
            styles[style] = sum(any(token in text for token in ("睡", "吃", "上课", "上班", "医院")) for text in lowered) / size
        elif style == "roleplay":
            styles[style] = sum(any(token in text for token in ("小妈", "孩子", "母猪", "妈妈", "老公", "老婆")) for text in lowered) / size
        elif style == "deadpan":
            styles[style] = sum(text.strip() in {"6", "哦", "嗯", "行", "好", "不道", "？", "?"} for text in texts) / size
        else:
            styles[style] = sum(any(marker.lower() in text for marker in markers) for text in lowered) / size
    return styles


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
        override = PROFILE_OVERRIDES.get(sender, {})
        inferred_styles = sorted(
            (name for name, value in count_styles([row["text"] for row in rows]).items() if value >= 0.018),
            key=lambda name: -count_styles([row["text"] for row in rows])[name],
        )[:4]
        profiles.append({
            "id": f"qq-{index:02d}",
            "displayName": sender if (keep_names or public_names) else f"群友{index:02d}",
            "nickname": sender if (keep_names or public_names) else f"群友{index:02d}",
            "traits": traits,
            "styles": override.get("styles", inferred_styles or ["lowkey"]),
            "tagline": override.get("tagline") or "、".join(TRAIT_LABELS[key] for key in sorted((key for key in TRAITS if traits[key] >= 45), key=lambda key: -traits[key])[:3]) or "安静观察型",
            "callout": override.get("callout") or "这张卡的群聊风格比较均衡，适合在测试里慢慢碰到。",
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
            "styles": ["site_owner"],
            "tagline": "站长自定义卡 · 中性分数",
            "callout": "这张卡没有从群聊里补写人格，保留为站长自定义的中性选项。",
            "manual": True,
        })
        selected_names.add(nickname)

    return {
        "version": 2,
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

"""Tests for the anonymous QQ partner-game profile builder."""
from __future__ import annotations

import unittest

try:
    from .build_qq_partner_game import make_profiles, relative_scores
except ImportError:
    from build_qq_partner_game import make_profiles, relative_scores


class PartnerGameProfileTests(unittest.TestCase):
    def test_relative_scores_keep_a_margin_and_flat_values_are_neutral(self):
        self.assertEqual(relative_scores({"a": 1, "b": 1}), {"a": 50, "b": 50})
        scores = relative_scores({"a": 0, "b": 5, "c": 10})
        self.assertEqual(scores["a"], 20)
        self.assertEqual(scores["c"], 80)
        self.assertTrue(all(20 <= score <= 80 for score in scores.values()))

    def test_profiles_are_anonymous_and_topic_scores_are_not_binary(self):
        messages = [
            {"sender": "真实甲", "text": "游戏 Python", "timestamp": "2026-01-01 10:00"},
            {"sender": "真实甲", "text": "哈哈 游戏", "timestamp": "2026-01-02 10:00"},
            {"sender": "真实乙", "text": "番 动漫", "timestamp": "2026-01-01 10:00"},
            {"sender": "真实乙", "text": "番", "timestamp": "2026-01-03 10:00"},
            {"sender": "真实丙", "text": "吃饭", "timestamp": "2026-01-02 10:00"},
            {"sender": "真实丙", "text": "吃饭", "timestamp": "2026-01-03 10:00"},
        ]
        result = make_profiles(messages, limit=3)
        self.assertEqual(result["privacy"], "pseudonyms-only")
        self.assertEqual(result["sourceGroup"], "沙雕网友游戏生活聊天群")
        self.assertEqual([item["displayName"] for item in result["profiles"]], ["群友01", "群友02", "群友03"])
        self.assertTrue(all("真实" not in item["displayName"] for item in result["profiles"]))
        self.assertTrue(all(20 <= item["traits"]["game"] <= 80 for item in result["profiles"]))

    def test_keep_names_is_explicit_for_local_reports(self):
        result = make_profiles([
            {"sender": "本地昵称", "text": "游戏", "timestamp": "2026-01-01 10:00"},
            {"sender": "另一个人", "text": "番", "timestamp": "2026-01-01 10:00"},
        ], limit=2, keep_names=True)
        self.assertEqual(result["privacy"], "names-kept-locally")
        self.assertEqual({item["displayName"] for item in result["profiles"]}, {"本地昵称", "另一个人"})

    def test_public_names_are_explicit_and_include_qq_nickname(self):
        result = make_profiles([
            {"sender": "群内昵称", "text": "游戏", "timestamp": "2026-01-01 10:00"},
            {"sender": "另一位", "text": "番", "timestamp": "2026-01-01 10:00"},
        ], limit=2, public_names=True)
        self.assertEqual(result["privacy"], "names-visible")
        self.assertEqual(result["profiles"][0]["nickname"], result["profiles"][0]["displayName"])

    def test_manual_nickname_is_marked_without_inventing_statistics(self):
        result = make_profiles([
            {"sender": "导出成员", "text": "游戏", "timestamp": "2026-01-01 10:00"},
            {"sender": "另一位", "text": "番", "timestamp": "2026-01-01 10:00"},
        ], limit=2, public_names=True, include_nicknames=["赤石小王"])
        manual = next(item for item in result["profiles"] if item["nickname"] == "赤石小王")
        self.assertTrue(manual["manual"])
        self.assertTrue(all(value == 50 for value in manual["traits"].values()))

    def test_known_group_styles_get_specific_copy(self):
        result = make_profiles([
            {"sender": "22岁青涩小妈林子鹓🍥", "text": "抽象 小妈孩子", "timestamp": "2026-01-01 10:00"},
            {"sender": "妹妹加我给你吃10元拼好饭", "text": "拼好饭 瑟图", "timestamp": "2026-01-01 10:00"},
        ], limit=2, public_names=True)
        lin = next(item for item in result["profiles"] if "林子鹓" in item["nickname"])
        sister = next(item for item in result["profiles"] if "拼好饭" in item["nickname"])
        self.assertEqual(result["version"], 2)
        self.assertIn("极度抽象", lin["tagline"])
        self.assertIn("瑟图搬运", sister["tagline"])
        self.assertNotEqual(lin["callout"], sister["callout"])


if __name__ == "__main__":
    unittest.main()

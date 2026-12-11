"""消融脚本里两个"容易算错"的函数：按位置算 recall、跨主题均匀取样。

按位置算 recall 是这组消融的地基：一旦先 dedupe 再算，就等于偷偷把去重打开了，
raw 一档会跟 collapsed 一模一样，整个实验变成空转。这里把行为钉住。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.ablation import _mrr_pos, _recall_pos, pick  # noqa: E402


class TestRecallPos(unittest.TestCase):
    def test_duplicates_consume_slots(self):
        # 同一篇论文占 3 个位置，must 里的 p2 被挤到第 21 名外
        ids = ["p1", "p1", "p1"] + [f"x{i}" for i in range(17)] + ["p2"]
        self.assertEqual(_recall_pos(ids, ["p2"], 20), 0.0)
        self.assertEqual(_recall_pos(ids, ["p1"], 20), 1.0)

    def test_k_is_positional_not_distinct(self):
        ids = ["a", "a", "b"]
        # 去重后 b 在第 2 名，不去重是第 3 名 —— 只有按位置算才会体现这个差别
        self.assertEqual(_recall_pos(ids, ["b"], 2), 0.0)
        self.assertEqual(_recall_pos(ids, ["b"], 3), 1.0)

    def test_empty_must_is_zero(self):
        self.assertEqual(_recall_pos(["a"], [], 20), 0.0)


class TestMrrPos(unittest.TestCase):
    def test_duplicate_first_hit_wins(self):
        self.assertAlmostEqual(_mrr_pos(["x", "x", "must"], ["must"]), 1 / 3)

    def test_no_hit(self):
        self.assertEqual(_mrr_pos(["x"], ["must"]), 0.0)


class TestPick(unittest.TestCase):
    def test_spreads_across_topics(self):
        units = [({"topic_id": f"T{i:02d}"}, {"facet_id": f"T{i:02d}-F0"}) for i in range(20)]
        chosen = pick(units, 5)
        self.assertEqual(len(chosen), 5)
        # 均匀取样必须跨主题，不能连号
        self.assertEqual(len({t["topic_id"] for t, _ in chosen}), 5)

    def test_zero_or_oversize_returns_all(self):
        units = [({"topic_id": "T01"}, {"facet_id": "T01-F0"})] * 3
        self.assertEqual(len(pick(units, 0)), 3)
        self.assertEqual(len(pick(units, 99)), 3)


if __name__ == "__main__":
    unittest.main()
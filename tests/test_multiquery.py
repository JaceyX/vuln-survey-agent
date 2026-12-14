"""多查询融合的两个性质，都跟"融合为什么只拿到 17% 的上界收益"直接相关。

1. 两路完全相同时，融合结果不许变（否则等于偷偷加了扰动）。
2. 只在其中一路里排名靠前的论文，会被"两路都出现但都不靠前"的论文压下去——
   这就是 T08-F9 / T10-F0 / T10-F8 / T11-F6 / T19-F5 掉分的原因，
   也是"RRF 不会自动挑更好的那版措辞"的机制解释，钉成用例免得以后当成 bug 修掉。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from review_agent.retrieval import rrf  # noqa: E402


def order(lists):
    return [pid for pid, _ in sorted(rrf(lists).items(), key=lambda kv: -kv[1])]


class MultiQueryFusionTest(unittest.TestCase):
    def test_identical_lists_keep_order(self):
        a = ["p1", "p2", "p3", "p4"]
        self.assertEqual(order([a, list(a)]), a)

    def test_consensus_beats_single_path_high_rank(self):
        # p9 只在第二路排第 1；p5 在两路分别排第 3、第 4
        fused = order([["p1", "p2", "p3", "p4", "p5"], ["p9", "p6", "p7", "p5"]])
        self.assertLess(fused.index("p5"), fused.index("p9"))


if __name__ == "__main__":
    unittest.main()

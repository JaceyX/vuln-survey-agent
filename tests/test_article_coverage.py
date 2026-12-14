"""成品级指标：文章里覆盖了几成 must，以及它跟检索级召回必须能分开。

这两个数不该相等——中间隔着 reader 抽 claim、synthesizer 合并、writer 落笔三道。
早先只有 recall@k，报告里那个 0.591 其实只说明"检索到了"，不说明"写进去了"。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from review_agent import metrics  # noqa: E402


class MustCoverageTest(unittest.TestCase):
    def test_counts_papers_not_chunks(self):
        draft = "结论 A [arxiv:1#body#0] 结论 B [arxiv:1#body#3]"
        self.assertEqual(metrics.must_coverage(draft, ["arxiv:1"]), 1.0)

    def test_half_covered(self):
        draft = "结论 [arxiv:1#body#0]"
        self.assertEqual(metrics.must_coverage(draft, ["arxiv:1", "arxiv:2"]), 0.5)

    def test_no_citation_is_none_not_zero(self):
        # 没写引用不等于"一条都没覆盖"，跟 citation_stats 同一口径：宁可不报，也不报 0
        self.assertIsNone(metrics.must_coverage("没有引用的正文", ["arxiv:1"]))

    def test_empty_must_is_none(self):
        self.assertIsNone(metrics.must_coverage("正文 [arxiv:1#body#0]", []))

    def test_article_level_can_be_lower_than_retrieval(self):
        topic = {"topic_id": "T01", "must_cite": ["arxiv:1", "arxiv:2"]}
        retrieved = ["arxiv:1", "arxiv:2", "arxiv:3"]
        row = metrics.evaluate_topic(topic, retrieved, "只引了一篇 [arxiv:1#body#0]", set())
        self.assertEqual(row["recall@20"], 1.0)      # 检索全中
        self.assertEqual(row["must_coverage"], 0.5)  # 正文只写了一篇
        agg = metrics.aggregate([row])
        self.assertEqual(agg["must_coverage"], 0.5)


class UsageLedgerTest(unittest.TestCase):
    def test_ledger_accumulates_and_resets(self):
        from review_agent import llm

        llm.usage_reset()
        llm._record(100, 20)
        llm._record(50, 5)
        snap = llm.usage()
        self.assertEqual((snap["calls"], snap["prompt_tokens"], snap["completion_tokens"]), (2, 150, 25))
        self.assertEqual(snap["total_tokens"], 175)
        llm.usage_reset()
        self.assertEqual(llm.usage()["calls"], 0)


if __name__ == "__main__":
    unittest.main()

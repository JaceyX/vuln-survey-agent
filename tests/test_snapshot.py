"""快照复算的守卫：数字被手改过、去重漏了、must 悬空，都必须报出来。

最后一个用例直接拿仓库里那份真实快照跑一遍——它在 CI 里就是"0.591 可复算"的证明。
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.verify_snapshot import check  # noqa: E402

SNAPSHOT = ROOT / "data" / "outputs" / "snapshot_top20.json"


def make_snapshot(retrieved=("p1", "p2", "p3"), must=("p3",)):
    facet = {
        "topic_id": "T01",
        "facet_id": "T01-F0",
        "query": "demo query",
        "must_cite": list(must),
        "retrieved": list(retrieved),
    }
    from review_agent import metrics

    for k in (1, 5, 10, 20):
        facet[f"recall@{k}"] = metrics.recall_at_k(facet["retrieved"], facet["must_cite"], k)
    facet["mrr"] = metrics.mrr(facet["retrieved"], facet["must_cite"])
    papers = {pid: {"title": pid, "year": 2024} for pid in set(retrieved) | set(must)}
    return {
        "meta": {},
        "expect": {"facets": 1, "recall@10": 1.0, "recall@20": 1.0, "mrr": 0.3333},
        "facets": [facet],
        "papers": papers,
    }


class TestCheck(unittest.TestCase):
    def test_clean_snapshot_passes(self):
        problems, agg = check(make_snapshot())
        self.assertEqual(problems, [])
        self.assertEqual(agg["recall@20"], 1.0)
        self.assertEqual(agg["mrr"], 0.3333)

    def test_tampered_recall_caught(self):
        snap = make_snapshot(retrieved=("p1", "p2"), must=("p3",))
        snap["facets"][0]["recall@20"] = 1.0  # 名次里根本没有 p3
        problems, _ = check(snap)
        self.assertTrue(any("recall@20" in p for p in problems), problems)

    def test_duplicate_retrieval_caught(self):
        snap = make_snapshot(retrieved=("p1", "p1", "p3"))
        problems, _ = check(snap)
        self.assertTrue(any("重复" in p for p in problems), problems)

    def test_dangling_must_caught(self):
        snap = make_snapshot()
        snap["papers"].pop("p3")
        problems, _ = check(snap)
        self.assertTrue(any("不在 papers 里" in p for p in problems), problems)

    def test_expect_mismatch_caught(self):
        snap = make_snapshot()
        snap["expect"]["recall@20"] = 0.5
        problems, _ = check(snap)
        self.assertTrue(any("聚合 recall@20" in p for p in problems), problems)

    def test_empty_snapshot(self):
        problems, agg = check({"facets": [], "papers": {}, "expect": {}})
        self.assertEqual((problems, agg), ([], {}))

    def test_real_snapshot_is_consistent(self):
        if not SNAPSHOT.exists():
            self.skipTest("没有导出过快照")
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        problems, agg = check(snap)
        self.assertEqual(problems, [])
        self.assertEqual(agg["topics"], snap["expect"]["facets"])
        self.assertAlmostEqual(agg["recall@20"], snap["expect"]["recall@20"], places=6)


if __name__ == "__main__":
    unittest.main()

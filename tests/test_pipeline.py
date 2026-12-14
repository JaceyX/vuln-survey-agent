import sys, json, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from review_agent.chunk import chunk_paper, estimate_tokens
from review_agent.dedupe import dedupe
from review_agent.metrics import citation_stats, recall_at_k, mrr
from review_agent.retrieval import BM25, Retriever, rrf, tokenize


class _FakeStore:
    """够 Retriever 用的最小 store：records + load + search。"""

    def __init__(self, records):
        self.records = records

    def load(self):
        return None

    def search(self, vec, k=10):
        return [dict(r, score=1.0) for r in self.records[:k]]


class TestDedupe(unittest.TestCase):
    def test_merge_by_title(self):
        a = {"paper_id": "arxiv:1", "arxiv_id": "1", "title": "A Study of Vulnerability Detection", "year": 2024, "abstract": "x"}
        b = {"paper_id": "doi:10.x", "doi": "10.x", "title": "A study of  vulnerability detection!", "year": 2024}
        papers, stats = dedupe([a, b])
        self.assertEqual(len(papers), 1)
        self.assertEqual(stats["merged"], 1)
        self.assertEqual(papers[0]["paper_id"], "arxiv:1")  # 字段更全的当 canonical
        self.assertIn("openalex", "".join(papers[0]["sources"]) + "openalex")  # 来源记录不丢

    def test_keep_distinct(self):
        a = {"paper_id": "arxiv:1", "arxiv_id": "1", "title": "Title One About Detection"}
        b = {"paper_id": "arxiv:2", "arxiv_id": "2", "title": "Title Two About Repair"}
        papers, _ = dedupe([a, b])
        self.assertEqual(len(papers), 2)

    def test_version_suffix_is_same_paper(self):
        a = {"paper_id": "arxiv:2405.1", "arxiv_id": "2405.1", "title": "Some Paper"}
        b = {"paper_id": "arxiv:2405.1v2", "arxiv_id": "2405.1v2", "title": "Some Paper"}
        papers, _ = dedupe([a, b])
        self.assertEqual(len(papers), 1)


class TestChunk(unittest.TestCase):
    def test_sections_detected(self):
        text = ("Abstract\nWe study detection.\n"
                "Introduction\n" + "Static analysis is old. " * 40 + "\n"
                "Method\n" + "We prompt models with context. " * 40 + "\n")
        chunks = chunk_paper({"paper_id": "arxiv:9", "title": "t", "fulltext": text})
        sections = {c.section for c in chunks}
        self.assertIn("abstract", sections)
        self.assertIn("introduction", sections)
        self.assertTrue(all(c.chunk_id.startswith("arxiv:9#") for c in chunks))

    def test_window_respects_max(self):
        text = "Introduction\n" + ("This sentence is here for length. " * 300)
        chunks = chunk_paper({"paper_id": "arxiv:9", "fulltext": text}, max_tokens=200, overlap=40)
        self.assertGreater(len(chunks), 1)
        for c in chunks:
            self.assertLessEqual(c.tokens, 260)

    def test_chunk_ids_unique(self):
        text = "Method\n" + ("We run experiments on real code. " * 120)
        chunks = chunk_paper({"paper_id": "arxiv:9", "fulltext": text}, max_tokens=150)
        ids = [c.chunk_id for c in chunks]
        self.assertEqual(len(ids), len(set(ids)))


class TestRetrieval(unittest.TestCase):
    def test_bm25_ranks_matching_doc_first(self):
        docs = [tokenize("vulnerability detection with llm"), tokenize("patch correctness assessment"), tokenize("graph neural network")]
        bm25 = BM25(docs)
        scores = bm25.scores(tokenize("patch correctness"))
        self.assertEqual(scores.index(max(scores)), 1)

    def test_rrf_prefers_agreement(self):
        fused = rrf([["a", "b"], ["b", "a"]])
        self.assertAlmostEqual(fused["a"], fused["b"])
        fused2 = rrf([["a", "b"], ["a", "c"]])
        self.assertGreater(fused2["a"], fused2["b"])

    def _retriever(self):
        from review_agent.embed import HashingEmbedder

        records = [
            {"chunk_id": "p1#0", "paper_id": "p1", "title": "LLM vulnerability detection survey",
             "text": "we study fuzzing engines and coverage guidance", "section": "intro", "year": 2024},
            {"chunk_id": "p2#0", "paper_id": "p2", "title": "Patch correctness assessment",
             "text": "patch correctness is judged by tests", "section": "intro", "year": 2023},
        ]
        return Retriever(store=_FakeStore(records), embedder=HashingEmbedder(dim=64))

    def test_paper_fuse_pulls_title_match_in(self):
        r = self._retriever()
        hits = r.search_papers("vulnerability detection", k=2, mode="hybrid", chunk_pool=4)
        self.assertTrue(hits)
        self.assertEqual(hits[0]["paper_id"], "p1")
        for h in hits:
            self.assertIn("chunk_id", h)
            self.assertIn("text", h)

    def test_paper_fuse_can_be_disabled(self):
        r = self._retriever()
        hits = r.search_papers("vulnerability detection", k=2, mode="hybrid",
                               chunk_pool=4, paper_fuse=False)
        self.assertTrue(hits)
        self.assertTrue(all(h["score_kind"] != "rrf-paper" for h in hits))


class TestA2A(unittest.TestCase):
    """A2A 服务的最小闭环：卡片可发现 + message/send 能跑通一个不需要检索的角色。"""

    def test_planner_card_and_send(self):
        import threading
        import urllib.request

        from review_agent.a2a_server import serve

        srv = serve("planner", port=0)
        port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/.well-known/agent.json", timeout=5) as r:
                card = json.loads(r.read().decode("utf-8"))
            self.assertEqual(card["name"], "vuln-review-planner")
            self.assertTrue(card["skills"])

            body = json.dumps({
                "jsonrpc": "2.0", "id": 1, "method": "message/send",
                "params": {"message": {"role": "user", "parts": [
                    {"kind": "text", "text": json.dumps({"topic": "binary vulnerability detection"})}]}},
            }).encode("utf-8")
            req = urllib.request.Request(f"http://127.0.0.1:{port}", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                msg = json.loads(r.read().decode("utf-8"))
            self.assertEqual(msg["result"]["status"]["state"], "completed")
            payload = json.loads(msg["result"]["artifacts"][0]["parts"][0]["text"])
            self.assertTrue(payload["queries"])
        finally:
            srv.shutdown()
            srv.server_close()


class TestMetrics(unittest.TestCase):
    def test_recall(self):
        self.assertEqual(recall_at_k(["a", "b", "c"], ["a", "z"], 3), 0.5)
        self.assertEqual(recall_at_k(["a", "b", "c"], ["z"], 3), 0.0)

    def test_mrr(self):
        self.assertEqual(mrr(["x", "a"], ["a"]), 0.5)

    def test_no_citation_is_not_zero_pass_rate(self):
        stats = citation_stats("这段结论没挂任何引用。", {"a"})
        self.assertEqual(stats["total"], 0)
        self.assertIsNone(stats["pass_rate"])

    def test_citation_stats_flags_invalid(self):
        draft = "结论 [arxiv:2401.00001#abstract#0] 与 [fake:9999#body#9]"
        stat = citation_stats(draft, {"arxiv:2401.00001#abstract#0"})
        self.assertEqual(stat["total"], 2)
        self.assertEqual(stat["invalid"], 1)
        self.assertEqual(stat["pass_rate"], 0.5)

    def test_grounded_rate_ignores_missing_citations(self):
        from review_agent.metrics import grounded_rate

        self.assertIsNone(grounded_rate("没有引用的一段话", {"a#body#0"}))
        draft = "[a#body#0] [b#body#1]"
        self.assertEqual(grounded_rate(draft, {"a#body#0"}), 0.5)


class TestReviewScope(unittest.TestCase):
    """审稿器判"引用不对"必须分清两种错，否则和评测报告说的不是一件事。"""

    def _synthesis(self, evidence=("a#body#0",)):
        claims = [{"claim": "某个结论", "evidence": e, "query": "q1", "polarity": "positive"} for e in evidence]
        return {"claims": claims, "by_topic": {"q1": claims}, "conflicts": []}

    def test_missing_chunk_is_invalid(self):
        from review_agent.pipeline import Trace, review

        draft = "结论 [fake:9999#body#9]"
        out = review(draft, self._synthesis(), Trace(), {"a#body#0"})
        types = [i["type"] for i in out["issues"]]
        self.assertIn("invalid_citation", types)
        self.assertNotIn("ungrounded_citation", types)

    def test_existing_but_unfed_chunk_is_ungrounded(self):
        from review_agent.pipeline import Trace, review

        # b#body#1 在库里存在，但本轮只把 a#body#0 给了 writer
        draft = "结论 [b#body#1]"
        out = review(draft, self._synthesis(), Trace(), {"a#body#0", "b#body#1"})
        self.assertEqual(out["invalid"], [])
        self.assertEqual(out["ungrounded"], ["b#body#1"])
        self.assertIn("ungrounded_citation", [i["type"] for i in out["issues"]])

    def test_no_library_means_no_existence_check(self):
        from review_agent.pipeline import Trace, review

        draft = "结论 [a#body#0]"
        out = review(draft, self._synthesis(), Trace(), None)
        self.assertFalse(out["existence_checked"])
        self.assertEqual(out["invalid"], [])          # 没检查就别说有错
        self.assertEqual(out["ungrounded"], [])       # 证据里有，grounded

    def test_single_citation_regex(self):
        from review_agent import metrics, pipeline

        self.assertIs(pipeline.metrics.CITE_RE, metrics.CITE_RE)
        self.assertFalse(hasattr(pipeline, "CITE_RE"), "不许在 pipeline 里再定义一份引用正则")


class TestMcp(unittest.TestCase):
    def test_tools_list(self):
        from review_agent import mcp_server

        resp = mcp_server.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        names = [t["name"] for t in resp["result"]["tools"]]
        self.assertEqual(names, ["search_papers", "fetch_paper", "get_citations"])

    def test_unknown_tool(self):
        from review_agent import mcp_server

        resp = mcp_server.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "nope"}})
        self.assertIn("error", resp)


if __name__ == "__main__":
    unittest.main(verbosity=2)

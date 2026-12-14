"""两处"静默失败"的守卫：证据被切成坏 JSON、限流把 facet 判成失败。

这两类毛病都不会让程序崩，只会让报告里的数字看起来像模型的锅，
所以必须用单测钉住行为，而不是靠人眼复查。
"""
from __future__ import annotations

import json
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import config
from review_agent import llm, pipeline


def _claim(i: int, text_len: int = 400) -> dict:
    return {
        "claim": f"结论 {i} " + "很长的中文说明" * (text_len // 7),
        "evidence": f"arxiv:2401.{i:05d}#body#{i % 5}",
        "query": f"子问题 {i % 4}",
        "polarity": "positive",
    }


class TestEvidencePayload(unittest.TestCase):
    def test_truncation_never_breaks_json(self):
        claims = [_claim(i) for i in range(60)]
        text, dropped = pipeline._evidence_payload(claims, budget=3000)
        parsed = json.loads(text)  # 关键：被截断也必须是合法 JSON
        self.assertGreater(dropped, 0)
        self.assertEqual(len(parsed["claims"]), 60 - dropped)
        ids = {c["evidence"] for c in parsed["claims"]}
        self.assertTrue(ids <= {c["evidence"] for c in claims})

    def test_fits_everything_when_budget_allows(self):
        claims = [_claim(i) for i in range(40)]
        text, dropped = pipeline._evidence_payload(claims, budget=1_000_000)
        self.assertEqual(dropped, 0)
        parsed = json.loads(text)
        # 早先 12000 字符的硬截断会把后面几个子问题的证据整段吃掉
        self.assertEqual(len(parsed["claims"]), len(claims))
        self.assertEqual(
            {c["evidence"] for c in parsed["claims"]},
            {c["evidence"] for c in claims},
        )

    def test_payload_drops_reading_text(self):
        """只送四个字段：claim 原文动辄上千字，全塞进去会把后几条挤掉。"""
        text, _ = pipeline._evidence_payload([_claim(0)], budget=10_000)
        item = json.loads(text)["claims"][0]
        self.assertEqual(set(item), {"claim", "evidence", "query", "polarity"})

    def test_single_claim_always_included(self):
        text, dropped = pipeline._evidence_payload([_claim(0)], budget=1)
        self.assertEqual(dropped, 0)
        self.assertEqual(len(json.loads(text)["claims"]), 1)


class TestSupplementQueries(unittest.TestCase):
    def test_skips_sentinel(self):
        out = pipeline.supplement_queries(["全部子问题（总证据 <4 条）"], set())
        self.assertEqual(out, [])

    def test_at_most_two_and_no_duplicates(self):
        known = {"A (survey)"}
        out = pipeline.supplement_queries(["A", "B", "C", "D"], known)
        self.assertEqual(out, ["B (survey)", "C (survey)"])


class TestReadParallel(unittest.TestCase):
    def test_concurrency_capped(self):
        """线程数和 API 配额不是一回事：8 个查询、配额 2，同时在跑的读只能有 2 个。"""
        live = {"now": 0, "max": 0}
        lock = threading.Lock()

        def fake_read(query, retriever):
            with lock:
                live["now"] += 1
                live["max"] = max(live["max"], live["now"])
            time.sleep(0.02)
            with lock:
                live["now"] -= 1
            return {"query": query, "claims": [], "ms": 0, "tokens": 0, "papers": []}

        with mock.patch.object(pipeline, "read_one", side_effect=fake_read), \
             mock.patch.object(llm, "is_online", return_value=True), \
             mock.patch.object(config, "LLM_CONCURRENCY", 2):
            pipeline._SEM = None  # 让新的配额生效
            pipeline.read_parallel([f"q{i}" for i in range(8)], object(), pipeline.Trace())
            pipeline._SEM = None
        self.assertLessEqual(live["max"], 2)


class _Resp:
    def __init__(self, status: int, payload: dict | None = None):
        self.status_code = status
        self._payload = payload or {}
        self.text = json.dumps(self._payload)

    def json(self) -> dict:
        return self._payload


def _ok() -> _Resp:
    return _Resp(200, {"choices": [{"message": {"content": "ok"}}], "usage": {"total_tokens": 7}})


class TestLlmRetry(unittest.TestCase):
    def _settings(self):
        return (
            mock.patch.object(config, "LLM_BASE_URL", "http://x/v1"),
            mock.patch.object(config, "LLM_MODEL", "m"),
            mock.patch.object(config, "LLM_RETRIES", 3),
            mock.patch.object(config, "LLM_BACKOFF", 0.0),
        )

    def test_429_then_success(self):
        patches = self._settings()
        for p in patches:
            p.start()
        try:
            with mock.patch.object(llm.requests, "post", side_effect=[_Resp(429), _ok()]) as post:
                out = llm.chat([{"role": "user", "content": "hi"}])
            self.assertFalse(out["mock"])
            self.assertEqual(post.call_count, 2)
        finally:
            for p in patches:
                p.stop()

    def test_gives_up_after_retries(self):
        patches = self._settings()
        for p in patches:
            p.start()
        try:
            with mock.patch.object(llm.requests, "post", side_effect=[_Resp(503)] * 3) as post:
                with self.assertRaises(RuntimeError):
                    llm.chat([{"role": "user", "content": "hi"}])
            self.assertEqual(post.call_count, 3)
        finally:
            for p in patches:
                p.stop()

    def test_client_error_not_retried(self):
        patches = self._settings()
        for p in patches:
            p.start()
        try:
            with mock.patch.object(llm.requests, "post", side_effect=[_Resp(401)]) as post:
                with self.assertRaises(RuntimeError):
                    llm.chat([{"role": "user", "content": "hi"}])
            self.assertEqual(post.call_count, 1)  # 401 重试三次只是白烧配额
        finally:
            for p in patches:
                p.stop()


class TestRunSecondRound(unittest.TestCase):
    def test_second_round_reads_only_new_queries(self):
        """补检索只读新增的子问题；早先会把 4 条计划查询整批重跑一遍。"""
        calls: list[str] = []

        def fake_read(query, retriever):
            calls.append(query)
            claims = [] if "(survey)" not in query else [
                {"claim": f"补充结论 {i}", "evidence": "a#body#0", "polarity": "positive"} for i in range(4)
            ]
            return {"query": query, "claims": claims, "ms": 0, "tokens": 0, "papers": []}

        class _R:
            all_chunk_ids = {"a#body#0"}

        with mock.patch.object(pipeline, "read_one", side_effect=fake_read), \
             mock.patch.object(pipeline, "plan_queries", return_value=["q1", "q2", "q3", "q4"]), \
             mock.patch.object(llm, "is_online", return_value=False):
            out = pipeline.run("t", _R())

        self.assertEqual(out["rounds"], 2)
        self.assertEqual(len(calls), 6, calls)                 # 4 + 2，没有把旧的再读一遍
        self.assertEqual(len(calls), len(set(calls)))          # 每条查询只读一次
        self.assertEqual(len(out["supplemented"]), 2)
        self.assertTrue(all("(survey)" in q for q in out["supplemented"]))


if __name__ == "__main__":
    unittest.main()

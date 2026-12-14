"""抽检脚本的两个易错点：数字校验会把 chunk_id 里的数字算进去，分层汇总不能混。

第一次跑就是栽在 chunk_id 上——`[arxiv:2401.12345#body#3]` 让每条引用句都"含数字"，
机械校验全线判错、报了个 number_ok_rate = 0.0 的假数字。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.cite_audit import number_check, sentences_with, summarize  # noqa: E402


class TestNumberCheck(unittest.TestCase):
    def test_citation_digits_are_ignored(self):
        # chunk_id 里全是数字，剥掉之后这句其实没有数字
        self.assertIsNone(number_check(
            "该方法提升了准确率 [arxiv:2401.12345#body#3]", "no numbers here"))

    def test_real_number_must_appear(self):
        self.assertTrue(number_check("准确率提升 12%", "we observe a 12% gain"))
        self.assertFalse(number_check("准确率提升 12%", "we observe a 20% gain"))

    def test_multi_numbers(self):
        self.assertTrue(number_check("从 0.71 到 0.85", "improves from 0.71 to 0.85"))
        self.assertFalse(number_check("从 0.71 到 0.85", "improves from 0.71 to 0.83"))


class TestSentences(unittest.TestCase):
    def test_only_sentences_with_citation(self):
        draft = "第一句没有引用。第二句有 [a#body#0]。第三句也没有。"
        self.assertEqual(sentences_with(draft, "a#body#0"), ["第二句有 [a#body#0]。"])

    def test_missing_citation(self):
        self.assertEqual(sentences_with("无关句子。", "a#body#0"), [])


class TestSummarize(unittest.TestCase):
    def _item(self, grounded, verdict, number_ok=None):
        return {"grounded": grounded, "verdict": verdict, "number_ok": number_ok,
                "sentence": "s", "passage": "p", "facet": "T01-F0"}

    def test_strata_are_reported_separately(self):
        picked = [
            self._item(True, "supported", True),
            self._item(True, "partial", None),
            self._item(False, "unsupported", False),
            self._item(False, "unknown", None),
        ]
        res = summarize(picked)
        self.assertEqual(res["grounded"]["n"], 2)
        self.assertEqual(res["grounded"]["supported"], 0.5)
        self.assertEqual(res["ungrounded"]["unsupported"], 1.0)
        self.assertEqual(res["ungrounded"]["judged"], 1)   # unknown 不计入
        self.assertEqual(res["grounded"]["number_checked"], 1)
        self.assertEqual(res["overall"]["supported"], 0.3333)


if __name__ == "__main__":
    unittest.main()

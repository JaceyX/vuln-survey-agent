"""审稿门槛得真的能拦。五个注入变体全部点名、干净草稿零误报，才算"守卫沉默"而不是"守卫失灵"。

真实语料上这个门零触发，所以只能靠注入来证明它有效——这条用例就是那个证明。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.review_injection import _ids, build_cases, run  # noqa: E402


class ReviewInjectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid, cls.evidence, cls.outside = _ids()
        cls.rows = {r["case"]: r for r in run(build_cases(cls.valid, cls.evidence, cls.outside), cls.valid)}

    def test_clean_draft_has_no_false_positive(self):
        self.assertEqual(self.rows["clean"]["got"], [])

    def test_every_mutant_is_caught_with_expected_type(self):
        for case, row in self.rows.items():
            if case == "clean":
                continue
            self.assertTrue(row["ok"], f"{case} 期望 {row['expect']} 实际 {row['got']}")

    def test_invalid_and_ungrounded_are_distinguishable(self):
        self.assertEqual(self.rows["M1 编造 chunk_id"]["got"], ["invalid_citation"])
        self.assertEqual(self.rows["M2 引用真实但没给过 writer"]["got"], ["ungrounded_citation"])


if __name__ == "__main__":
    unittest.main()

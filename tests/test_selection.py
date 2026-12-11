"""挑选打分与语料内被引入度的单测。"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.selection_score import auc, in_degree, id_map, load_papers, score  # noqa: E402
class TestInDegree(unittest.TestCase):
    def test_counts_reference_by_arxiv_and_doi_and_ignores_self(self):
        papers = [
            {"paper_id": "a", "arxiv_id": "2401.00001", "doi": None, "fulltext": "x"},
            {"paper_id": "b", "arxiv_id": None, "doi": "10.1145/1234", "fulltext": "x"},
            {"paper_id": "c", "arxiv_id": "2401.00009", "doi": None,
             "fulltext": "we follow arXiv:2401.00001 and 10.1145/1234, also arXiv:2401.00001."},
            # 自引不计
            {"paper_id": "d", "arxiv_id": "2401.00002", "doi": None, "fulltext": "arXiv:2401.00002"},
        ]
        cnt = in_degree(papers)
        self.assertEqual(cnt["a"], 1)
        self.assertEqual(cnt["b"], 1)
        self.assertEqual(cnt.get("d", 0), 0)

    def test_id_map_lowercases(self):
        m = id_map([{"paper_id": "a", "arxiv_id": "2401.0000X", "doi": "10.1/ABC"}])
        self.assertIn("arxiv:2401.0000x", m)
        self.assertIn("doi:10.1/abc", m)

    def test_missing_fulltext_does_not_crash(self):
        papers = [{"paper_id": "a", "arxiv_id": "2401.00001", "fulltext": None},
                  {"paper_id": "b", "arxiv_id": None, "fulltext": "cites arXiv:2401.00001"}]
        self.assertEqual(in_degree(papers)["a"], 1)


class TestScore(unittest.TestCase):
    def test_strong_paper_scores_high(self):
        p = {
            "paper_id": "p", "doi": "10.1/x", "arxiv_id": None,
            "title": "Vulnerability detection with CodeBERT and CodeT5",
            "abstract": ("We propose a fuzzing-based detector for vulnerable code. " * 10
                         + "We evaluate F1 and precision on a benchmark dataset of 12000 samples. "
                         + "We release the code at github.com/x/y."),
            "fulltext": "Method approach transformer codebert codet5 recall",
        }
        total, checks = score(p)
        self.assertGreaterEqual(total, 5)
        self.assertEqual(checks["QA10_venue"], 1)

    def test_offtopic_paper_scores_low(self):
        p = {"paper_id": "q", "doi": None, "title": "A survey of cooking",
             "abstract": "Nothing here.", "fulltext": ""}
        total, _ = score(p)
        self.assertLessEqual(total, 1)


class TestAuc(unittest.TestCase):
    def test_perfect_and_chance(self):
        self.assertEqual(auc([3, 4], [0, 1]), 1.0)
        self.assertEqual(auc([1, 1], [1, 1]), 0.5)
        self.assertEqual(auc([0], [5]), 0.0)

    def test_empty_side_is_nan(self):
        self.assertNotEqual(auc([], [1]), auc([], [1]))  # nan != nan


class TestLoadCorpus(unittest.TestCase):
    def test_real_corpus_reads_all_lines(self):
        from scripts.selection_score import PAPERS
        if not PAPERS.exists():
            self.skipTest("语料不存在")
        papers = load_papers(PAPERS)
        self.assertGreater(len(papers), 1000)
        self.assertTrue(all("paper_id" in p for p in papers))


if __name__ == "__main__":
    unittest.main()

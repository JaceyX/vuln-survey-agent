"""模型复核脚本的两处解析逻辑：三值收敛、JSON 容错。

κ 那一段不测——它已经被 kappa.py 的注释与 llm_ias 的报告说明覆盖，
真正的风险在"模型回了个别的词，被静默当成不确定"这类地方。
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.llm_ias import parse  # noqa: E402


class TestParse(unittest.TestCase):
    def test_plain_json(self):
        out = parse('{"judgement": "留", "criterion": "③", "reason": "新方法"}')
        self.assertEqual((out["judgement"], out["criterion"]), ("留", "③"))

    def test_json_in_prose_is_extracted(self):
        out = parse('判断如下：\n{"judgement": "删", "criterion": "排除", "reason": "跑题"}\n以上。')
        self.assertEqual(out["judgement"], "删")

    def test_english_labels_collapse(self):
        self.assertEqual(parse('{"judgement": "include", "reason": "x"}')["judgement"], "留")
        self.assertEqual(parse('{"judgement": "exclude", "reason": "x"}')["judgement"], "删")

    def test_unknown_label_becomes_uncertain(self):
        # 模型偶尔答 "maybe"、"borderline"，不能当成留
        self.assertEqual(parse('{"judgement": "maybe", "reason": "x"}')["judgement"], "不确定")

    def test_broken_json_does_not_crash(self):
        self.assertEqual(parse("我觉得应该保留")["judgement"], "不确定")
        self.assertEqual(parse("{judgement: 留}")["judgement"], "不确定")

    def test_long_reason_is_trimmed(self):
        out = parse('{"judgement": "留", "reason": "' + "很长的理由" * 40 + '"}')
        self.assertLessEqual(len(out["reason"]), 60)


if __name__ == "__main__":
    unittest.main()
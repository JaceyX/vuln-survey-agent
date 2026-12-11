"""JSONL 读写：只按 "\\n" 切行。

坑：str.splitlines() 会把 U+2028（行分隔符）、U+0085 也当换行。PDF 抽出的文本里
真有这两个字符，结果一行 JSON 被劈成两半，报 "Unterminated string"。踩过一次，
全项目统一走这里，别再手写 read_text().splitlines()。
"""
from __future__ import annotations

import json
import os
from pathlib import Path


def read_jsonl(path: str | Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.split("\n") if line.strip()]


def write_jsonl(path: str | Path, rows: list[dict]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    os.replace(tmp, path)


def append_jsonl(path: str | Path, row: dict) -> None:
    path = Path(path)
    with path.open("a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")

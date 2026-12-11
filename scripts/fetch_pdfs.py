"""补全文：把 arXiv 论文的 PDF 下载下来抽文本，回填 papers.jsonl 再重建索引。

    python scripts/fetch_pdfs.py --limit 50     # 先跑 50 篇看失败率
    python scripts/build_index.py               # 回填后必须重建索引

两个工程细节（都是踩过坑加的）：
1. 抽出的文本先过 clean_text：PDF 的 ToUnicode 坏了会产出孤立代理项，
   直接写 utf-8 会 UnicodeEncodeError，把整个 papers.jsonl 写成 0 字节。
2. 全文先按 paper_id 追加到 fulltext.jsonl，最后合并成 papers.jsonl 原子替换。
   中途挂掉只丢最后几篇，不用重下 150 个 PDF。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import pdf
from review_agent.jsonl import read_jsonl


def _load_cache(path: Path) -> dict[str, dict]:
    return {item["paper_id"]: item for item in read_jsonl(path)}


def _atomic_write(path: Path, rows: list[dict]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    os.replace(tmp, path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--sleep", type=float, default=3.0, help="arXiv 限速，别低于 3s；已有本地 PDF 时不睡")
    args = ap.parse_args()

    papers_path = config.CORPUS / "papers.jsonl"
    papers = read_jsonl(papers_path)
    cache_path = config.CORPUS / "fulltext.jsonl"
    cache = _load_cache(cache_path)

    for paper in papers:
        if not paper.get("fulltext") and paper["paper_id"] in cache:
            paper["fulltext"] = cache[paper["paper_id"]]["fulltext"]
            paper["pages"] = cache[paper["paper_id"]].get("pages")

    targets = [p for p in papers if not p.get("fulltext") and p.get("pdf_url")][: args.limit]
    lacking = sum(1 for p in papers if not p.get("fulltext"))
    print(f"待补全文：{len(targets)} / 仍无全文 {lacking}")

    ok = fail = poor = reuse = 0
    with cache_path.open("a", encoding="utf-8", newline="\n") as cache_fh:
        for i, paper in enumerate(targets, 1):
            pid = paper["paper_id"].replace(":", "_").replace("/", "_")
            dest = config.RAW / "pdfs" / f"{pid}.pdf"
            try:
                downloaded = False
                if not dest.exists():
                    pdf.download(paper["pdf_url"], dest)
                    downloaded = True
                else:
                    reuse += 1
                text, pages = pdf.extract_text(dest)
                if pdf.is_text_poor(text):
                    poor += 1
                    print(f"[{i}/{len(targets)}] {paper['paper_id']} 文本过少（扫描版？），跳过")
                    continue
                paper["fulltext"] = text
                paper["pages"] = pages
                cache_fh.write(json.dumps({"paper_id": paper["paper_id"], "fulltext": text, "pages": pages}, ensure_ascii=False) + "\n")
                cache_fh.flush()
                ok += 1
                if i % 10 == 0:
                    print(f"[{i}/{len(targets)}] 成功 {ok}，失败 {fail}")
            except Exception as exc:
                fail += 1
                print(f"[{i}/{len(targets)}] {paper['paper_id']} 失败：{type(exc).__name__}: {exc}")
            if downloaded:
                time.sleep(args.sleep)   # 只在下新 PDF 时限速，复用本地文件不睡

    _atomic_write(papers_path, papers)
    print(f"完成：成功 {ok}（其中复用本地 {reuse}），扫描版 {poor}，失败 {fail}")
    print("下一步 python scripts/build_index.py --rebuild")


if __name__ == "__main__":
    main()

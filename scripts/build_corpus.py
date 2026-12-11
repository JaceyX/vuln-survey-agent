"""语料构建：arXiv + OpenAlex（+ 可选 NVD）→ 去重 → 切块 → 落 jsonl。

    # 先用小样本确认接口通
    python scripts/build_corpus.py --max 20
    # 正式跑（W1 目标 300 篇）
    python scripts/build_corpus.py --max 400

产物：
    data/corpus/papers.jsonl   论文级（去重后）
    data/corpus/chunks.jsonl   片段级（建索引用）
    data/corpus/stats.json     采集与去重统计（写报告直接引用）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import arxiv, openalex
from review_agent.chunk import chunk_paper
from review_agent.dedupe import dedupe
from review_agent.jsonl import read_jsonl
from review_agent.pdf import clean_text

DEFAULT_QUERIES = [
    "vulnerability detection",
    "large language model vulnerability",
    "automated program repair",
    "patch correctness",
    "code property graph",
    "static analysis false positive",
    "binary vulnerability",
    "CWE classification",
]


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    """原子写：先写 .tmp 再替换。写一半崩掉不会把已有语料清成 0 字节。"""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(json.dumps(r, ensure_ascii=False) for r in rows))
    os.replace(tmp, path)


def _apply_fulltext_cache(papers: list[dict]) -> int:
    """重跑采集时复用已下载的全文，别为了元数据把 150 个 PDF 再下一遍。"""
    cache_path = config.CORPUS / "fulltext.jsonl"
    if not cache_path.exists():
        return 0
    cache = {}
    for item in read_jsonl(cache_path):
        cache[item["paper_id"]] = item
    hit = 0
    for paper in papers:
        item = cache.get(paper["paper_id"])
        if item and not paper.get("fulltext"):
            paper["fulltext"] = clean_text(item["fulltext"])
            paper["pages"] = item.get("pages")
            hit += 1
    return hit


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=200, help="去重前最多采集多少篇")
    ap.add_argument("--years", type=int, default=5, help="只保留近 N 年")
    ap.add_argument("--queries", nargs="*", default=None)
    ap.add_argument("--openalex", action="store_true", help="同时采 OpenAlex（含被引排序）")
    ap.add_argument("--sort", default="relevance", choices=["relevance", "submittedDate"], help="arXiv 排序")
    ap.add_argument("--append", action="store_true", help="并入已有 papers.jsonl，而不是覆盖")
    args = ap.parse_args()

    queries = args.queries or DEFAULT_QUERIES
    per_query = max(10, args.max // len(queries))
    since = date.today() - timedelta(days=365 * args.years)

    raw: list[dict] = []
    if args.append:
        path = config.CORPUS / "papers.jsonl"
        if path.exists():
            old = read_jsonl(path)
            raw.extend(old)
            print(f"[append] 已有 {len(old)} 篇，本次在其基础上扩充")
    for q in queries:
        try:
            got = arxiv.search(q, max_results=per_query, sleep=3.0, sort_by=args.sort)
            raw.extend(got)
            print(f"[arxiv] {q!r}: {len(got)}")
        except Exception as exc:
            print(f"[arxiv] {q!r} 失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        if args.openalex:
            try:
                got = openalex.search(q, max_results=min(50, per_query), from_year=since.year)
                raw.extend(got)
                print(f"[openalex] {q!r}: {len(got)}")
            except Exception as exc:
                print(f"[openalex] {q!r} 失败：{type(exc).__name__}: {exc}", file=sys.stderr)

    # 年份过滤：缺年份的保留（后续人工核）
    filtered = [p for p in raw if not p.get("year") or p["year"] >= since.year]
    papers, stats = dedupe(filtered)
    reused = _apply_fulltext_cache(papers)
    for paper in papers:
        for field in ("title", "abstract", "fulltext"):
            if paper.get(field):
                paper[field] = clean_text(paper[field])

    chunks = []
    no_text = 0
    for paper in papers:
        body = paper.get("fulltext") or ""
        if not body:
            no_text += 1
        chunks.extend(c.as_record() for c in chunk_paper(paper))

    _write_jsonl(config.CORPUS / "papers.jsonl", papers)
    _write_jsonl(config.CORPUS / "chunks.jsonl", chunks)
    report = {
        **stats,
        "filtered_by_year": len(raw) - len(filtered),
        "chunks": len(chunks),
        "papers_without_fulltext": no_text,
        "fulltext_reused_from_cache": reused,
        "target": config.TARGET_PAPERS,
        "shortfall": max(0, config.TARGET_PAPERS - len(papers)),
    }
    (config.CORPUS / "stats.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["papers_without_fulltext"]:
        print("提示：没有全文的论文只切出摘要块。跑 scripts/fetch_pdfs.py 补全文后再切一次。")


if __name__ == "__main__":
    main()

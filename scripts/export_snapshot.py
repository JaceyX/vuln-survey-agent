"""导出 55 个 facet 的 top-20 检索结果，作为"可复算"证据。

    set RA_INDEX_NAME=bge_small
    set RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/export_snapshot.py

产物 data/outputs/snapshot_top20.json 里存三样东西：
1. facets：每个 facet 的 query、must_cite、按名次排好的 20 个 paper_id
2. papers：这些 id 的标题/年份/DOI（must 论文额外带 400 字摘要，便于别人独立判标注）
3. expect：本次口径下的 Recall@10 / Recall@20 / MRR

语料和索引都不入库（235MB 全文 + 43k 向量），但上面这份快照只有几百 KB，
克隆的人用 scripts/verify_snapshot.py 就能把 0.591 这种数字重算一遍，
不需要下载任何东西。这也把"指标是不是算出来的"变成可检查的事实。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever

KS = (1, 5, 10, 20)


def load_papers_meta(path: Path) -> dict[str, dict]:
    """按字节切行读摘要表：语料里有 3 行的摘要带 U+2028，按行切会把它们切断。"""
    meta: dict[str, dict] = {}
    if not path.exists():
        return meta
    for raw_line in path.read_bytes().split(b"\n"):
        raw_line = raw_line.strip()
        if not raw_line:
            continue
        try:
            paper = json.loads(raw_line.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            continue
        if paper.get("paper_id"):
            meta[paper["paper_id"]] = paper
    return meta


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=config.ROOT, capture_output=True, text=True, timeout=10,
        )
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--out", default=str(config.OUTPUTS / "snapshot_top20.json"))
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--mode", default="hybrid")
    ap.add_argument("--chunk-pool", type=int, default=2000)
    ap.add_argument("--agg", default="max", choices=["max", "top3"])
    ap.add_argument("--no-paper-fuse", action="store_true")
    ap.add_argument("--abstract-chars", type=int, default=400)
    args = ap.parse_args()

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    units = []
    for topic in topics:
        for facet in topic.get("facets", []):
            if facet.get("must_cite"):
                units.append((topic, facet))
    if not units:
        sys.exit("goldenset 里没有 must_cite 非空的 facet，先跑标注")
    print(f"{len(units)} 个 facet，索引 {config.INDEX_NAME}，embed {config.EMBED_MODEL}")

    retriever = Retriever()
    meta = load_papers_meta(config.CORPUS / "papers.jsonl")
    print(f"摘要表 {len(meta)} 篇")

    facets, need, rows = [], set(), []
    for i, (topic, facet) in enumerate(units, 1):
        must = list(facet["must_cite"])
        hits = retriever.search_papers(
            facet["query"], k=args.k, mode=args.mode,
            chunk_pool=args.chunk_pool, agg=args.agg,
            paper_fuse=not args.no_paper_fuse,
        )
        retrieved = metrics.dedupe_ids([h["paper_id"] for h in hits])
        need.update(retrieved)
        need.update(must)
        item = {
            "topic_id": topic["topic_id"],
            "facet_id": facet["facet_id"],
            "query": facet["query"],
            "must_cite": must,
            "retrieved": retrieved,
        }
        for k in KS:
            item[f"recall@{k}"] = metrics.recall_at_k(retrieved, must, k)
        item["mrr"] = metrics.mrr(retrieved, must)
        facets.append(item)
        rows.append({
            "topic_id": facet["facet_id"],
            "recall@10": item["recall@10"],
            "recall@20": item["recall@20"],
            "mrr": item["mrr"],
            "citations": {"total": 0, "pass_rate": None},
        })
        if i % 10 == 0 or i == len(units):
            print(f"  {i}/{len(units)} 完成")

    # must 之外的论文只留标题级信息，控制体积；must 带摘要，供别人独立判标注
    must_all = {pid for f in facets for pid in f["must_cite"]}
    papers = {}
    for pid in sorted(need):
        p = meta.get(pid, {})
        entry = {
            "title": p.get("title", ""),
            "year": p.get("year"),
            "doi": p.get("doi") or p.get("arxiv_id") or "",
        }
        if pid in must_all:
            entry["abstract"] = (p.get("abstract") or "")[: args.abstract_chars]
        papers[pid] = entry

    agg = metrics.aggregate(rows)
    snapshot = {
        "meta": {
            "generated": date.today().isoformat(),
            "commit": git_commit(),
            "index": config.INDEX_NAME,
            "embed_model": config.EMBED_MODEL,
            "mode": args.mode,
            "chunk_pool": args.chunk_pool,
            "k": args.k,
            "agg": args.agg,
            "paper_fuse": not args.no_paper_fuse,
            "corpus_papers": len(meta),
            "chunks": len(retriever.records),
        },
        "expect": {
            "facets": agg["topics"],
            "recall@10": agg["recall@10"],
            "recall@20": agg["recall@20"],
            "mrr": agg["mrr"],
        },
        "facets": facets,
        "papers": papers,
    }
    out = Path(args.out)
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1), encoding="utf-8")
    size_kb = out.stat().st_size / 1024
    print(json.dumps(snapshot["expect"], ensure_ascii=False))
    print(f"写了 {out}（{size_kb:.0f} KB，{len(papers)} 篇论文）")


if __name__ == "__main__":
    main()

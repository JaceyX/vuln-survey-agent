"""召回曲线：@20 只报一个点会把"排序差几名"和"根本没检索到"混成同一个数。

零召回归因表显示 9 个 facet 的 must 有一半落在 21–50 名，也就是说 0.591 这个数字
对截断线非常敏感。这里把 R@10/20/50/100 一起算出来，让读者自己看"这条线画在哪"。

    set RA_INDEX_NAME=bge_small & RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/recall_curve.py [--topics goldenset]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever

KS = (10, 20, 50, 100)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--depth", type=int, default=100)
    ap.add_argument("--chunk-pool", type=int, default=2000)
    ap.add_argument("--out", default=str(config.OUTPUTS / "recall_curve.md"))
    args = ap.parse_args()

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    units = [f for t in topics for f in t.get("facets", []) if f.get("must_cite")]
    retriever = Retriever()
    rows = []
    for i, facet in enumerate(units, 1):
        hits = retriever.search_papers(facet["query"], k=args.depth, mode="hybrid",
                                       chunk_pool=args.chunk_pool, paper_pool=args.depth)
        order = [h["paper_id"] for h in hits]
        row = {"facet": facet["facet_id"]}
        for k in KS:
            row[f"@{k}"] = metrics.recall_at_k(order, facet["must_cite"], k)
        row["mrr"] = metrics.mrr(order, facet["must_cite"])
        rows.append(row)
        if i % 10 == 0 or i == len(units):
            print(f"  {i}/{len(units)}")

    n = len(rows)
    summary = {f"recall@{k}": round(sum(r[f"@{k}"] for r in rows) / n, 4) for k in KS}
    summary["mrr"] = round(sum(r["mrr"] for r in rows) / n, 4)
    summary["zero_recall"] = {f"@{k}": sum(1 for r in rows if r[f"@{k}"] == 0) for k in KS}

    lines = [
        f"# 召回曲线（{args.topics}，{n} 个 facet，深度 {args.depth}）",
        "",
        "| 截断 | Recall | 零召回 facet 数 |",
        "|---|---|---|",
    ]
    for k in KS:
        lines.append(f"| top-{k} | {summary[f'recall@{k}']} | {summary['zero_recall'][f'@{k}']} |")
    lines += [
        f"| MRR（按 top-{args.depth}） | {summary['mrr']} | — |",
        "",
        "这张表的作用不是把数刷高：top-20 是评测口径（20 个位置分给 20 篇论文），"
        "不因为曲线更高就改口径。它说明的是另一件事——**差在截断线外几名**和**根本检索不到**"
        "是两类问题，前者靠排序/深度，后者只能靠语料或换问法。",
    ]
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

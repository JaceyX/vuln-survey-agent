"""facet 化前后的对照实验：同一批论文、同一索引，只换查询串。

    RA_INDEX_NAME=bge_small RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5 \
      python scripts/eval_facets.py --n 3

对照组：用主题名当查询（旧设计）
实验组：用 facet 的子查询（新设计）

⚠️ must 取 facet 候选前 N 篇，仍是机器挑的，只能证明"查询粒度"这一个变量，
不能当正式 Recall。正式指标要等 `facets[i].must_cite` 人工冻结。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--n", type=int, default=3, help="每个 facet 取候选前 N 篇当临时 must")
    ap.add_argument("--k", type=int, default=10)
    ap.add_argument("--mode", default="hybrid")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    root = config.ROOT / args.topics
    topics = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("T*.json"))]
    retriever = Retriever()
    print(f"索引 {config.INDEX_NAME} / embedder {config.EMBED_MODEL}\n")

    rows = []
    for topic in topics:
        for facet in topic.get("facets", []):
            must = [c["paper_id"] for c in facet.get("suggested", [])][: args.n]
            if not must:
                continue
            t0 = time.time()
            old = [h["paper_id"] for h in retriever.search_papers(topic["name"], k=args.k, mode=args.mode)]
            t_old = time.time() - t0
            t0 = time.time()
            new = [h["paper_id"] for h in retriever.search_papers(facet["query"], k=args.k, mode=args.mode)]
            t_new = time.time() - t0
            rows.append({
                "topic": topic["topic_id"],
                "facet": facet["facet_id"],
                "route": facet["route"],
                "old": metrics.recall_at_k(old, must, args.k),
                "new": metrics.recall_at_k(new, must, args.k),
                "t_old": round(t_old, 2),
                "t_new": round(t_new, 2),
            })

    if not rows:
        sys.exit("没有 facet 可评（先跑 scripts/scaffold_facets.py）")

    n = len(rows)
    avg_old = round(sum(r["old"] for r in rows) / n, 3)
    avg_new = round(sum(r["new"] for r in rows) / n, 3)
    print(f"facet 数 {n}，每 facet 临时 must {args.n} 篇，Recall@{args.k}（{args.mode}）")
    print(f"  旧（主题名当查询）：{avg_old:.3f}")
    print(f"  新（facet 子查询）  ：{avg_new:.3f}")
    gain = [r for r in rows if r["new"] > r["old"]]
    loss = [r for r in rows if r["new"] < r["old"]]
    print(f"  变好 {len(gain)} 个，变差 {len(loss)} 个，持平 {n - len(gain) - len(loss)} 个")

    print("\n提升最大的 5 个：")
    for r in sorted(rows, key=lambda r: -(r["new"] - r["old"]))[:5]:
        print(f"  {r['facet']} {r['route'][:14]:<16} {r['old']:.2f} -> {r['new']:.2f}")

    if args.out:
        lines = [
            "# facet 化前后对照（DRYRUN）",
            "",
            f"- 索引 `{config.INDEX_NAME}`，embedder `{config.EMBED_MODEL}`，模式 `{args.mode}`",
            f"- {n} 个 facet，每个取候选前 {args.n} 篇当临时 must（机器挑的，非标注）",
            f"- **旧（主题名当查询）Recall@{args.k} = {avg_old:.3f}；新（facet 子查询）= {avg_new:.3f}**",
            "",
            f"| facet | 路线 | 旧 | 新 |",
            "|---|---|---|---|",
        ]
        for r in rows:
            lines.append(f"| {r['facet']} | {r['route']} | {r['old']:.2f} | {r['new']:.2f} |")
        Path(args.out).write_text("\n".join(lines), encoding="utf-8")
        print(f"\n报告已写：{args.out}")


if __name__ == "__main__":
    main()

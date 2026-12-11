"""检索层干跑对比：同一批主题、同一套候选，比 sparse / dense / hybrid。

    python scripts/eval_dryrun.py --topics goldenset --modes sparse,dense,hybrid
    RA_INDEX_NAME=bge_small RA_EMBED_MODEL=bge-small-en-v1.5 python scripts/eval_dryrun.py

⚠️ 这里用的 must 是候选池前 N 篇，**不是人工标注**，只能用来比配置好坏，
不能当论文/简历里的 Recall。要报数必须先冻结 goldenset 的 must_cite。
"""
from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever


def facet_queries(topic: dict, max_facets: int = 3) -> list[str]:
    """把主题名 + note 里的路线词拆成子查询，模拟"查询规划"这一步。

    note 形如"LLM/大模型做漏洞检测，含 prompt、微调、agent 三种路线"，
    按 、，； 切开后拼回主题名，得到 "… detection 微调" 这类具体子查询。
    """
    name = topic.get("query") or topic.get("name", "")
    note = topic.get("note", "")
    parts = [p.strip(" ，。、；;") for p in re.split(r"[、，；;]", note)]
    parts = [p for p in parts if 2 <= len(p) <= 20]
    return [name] + [f"{name} {p}" for p in parts[:max_facets]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--modes", default="sparse,dense,hybrid")
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--n", type=int, default=5, help="每主题取候选池前 N 篇当临时 must")
    ap.add_argument("--out", default="")
    ap.add_argument("--rerank", default="", help="精排模型，如 fastembed:BAAI/bge-reranker-base；空=不精排")
    ap.add_argument("--chunk-pool", type=int, default=2000, help="片段级候选深度")
    ap.add_argument("--rerank-pool", type=int, default=100, help="送进精排的论文数")
    args = ap.parse_args()

    modes = [m.strip() for m in args.modes.split(",") if m.strip()]
    topics = metrics.load_goldenset(config.ROOT / args.topics)
    if not topics:
        sys.exit(f"{args.topics} 下没有主题 JSON")

    t0 = time.time()
    from review_agent.retrieval import get_reranker

    retriever = Retriever(reranker=get_reranker(args.rerank) if args.rerank else None)
    load_s = time.time() - t0
    print(f"索引 {config.INDEX_NAME} / embedder {config.EMBED_MODEL}，加载 {load_s:.1f}s")
    print(f"⚠️ DRYRUN：must 取候选前 {args.n} 篇，非人工标注，只用于比较配置\n")

    rows = []
    for mode in modes:
        per_topic = []
        for topic in topics:
            must = [c["paper_id"] for c in topic.get("candidates", [])][: args.n]
            query = topic.get("query") or topic.get("name", "")
            t0 = time.time()
            if mode.startswith("multi"):
                base = mode.split(":", 1)[1] if ":" in mode else "hybrid"
                hits = retriever.search_papers_multi(
                    facet_queries(topic), k=args.k, mode=base,
                    chunk_pool=min(args.chunk_pool, 600), rerank_pool=args.rerank_pool,
                )
            else:
                hits = retriever.search_papers(
                    query, k=args.k, mode=mode,
                    chunk_pool=args.chunk_pool, rerank_pool=args.rerank_pool,
                )
            dt = time.time() - t0
            ids = [h["paper_id"] for h in hits]
            per_topic.append({
                "topic_id": topic["topic_id"],
                "name": topic.get("name", ""),
                "recall": metrics.recall_at_k(ids, must, args.k),
                "mrr": metrics.mrr(ids, must),
                "seconds": round(dt, 2),
            })
        n = len(per_topic)
        rows.append({
            "mode": mode,
            "recall@%d" % args.k: round(sum(r["recall"] for r in per_topic) / n, 3),
            "mrr": round(sum(r["mrr"] for r in per_topic) / n, 3),
            "avg_s": round(sum(r["seconds"] for r in per_topic) / n, 2),
            "_detail": per_topic,
        })

    header = f"| 模式 | Recall@{args.k} | MRR | 平均耗时 |"
    print(header)
    print("|---|---|---|---|")
    for row in rows:
        print(f"| {row['mode']} | {row[f'recall@{args.k}']:.3f} | {row['mrr']:.3f} | {row['avg_s']}s |")

    print("\n每主题明细（hybrid 之外的模式也会列）：")
    for row in rows:
        worst = sorted(row["_detail"], key=lambda r: r["recall"])[:3]
        print(f"  {row['mode']}: 最差 " + "，".join(f"{w['topic_id']}={w['recall']:.2f}" for w in worst))

    if args.out:
        out = Path(args.out)
        lines = [
            "# 检索层干跑对比（DRYRUN，非正式指标）",
            "",
            f"- 索引：`{config.INDEX_NAME}`，embedder：`{config.EMBED_MODEL}`，dim 由索引决定",
            f"- 主题：{len(topics)} 个，每主题临时 must = 候选前 {args.n} 篇（机器挑的，有噪声）",
            f"- 指标：论文级 Recall@{args.k}（先取 {args.k * 8} 片段再去重到 {args.k} 篇）",
            "",
            header,
            "|---|---|---|---|",
        ]
        for row in rows:
            lines.append(f"| {row['mode']} | {row[f'recall@{args.k}']:.3f} | {row['mrr']:.3f} | {row['avg_s']}s |")
        lines += ["", "## 每主题 Recall", "", "| 主题 | " + " | ".join(r["mode"] for r in rows) + " |"]
        lines.append("|---|" + "---|" * len(rows))
        for i, topic in enumerate(topics):
            cells = " | ".join(f"{r['_detail'][i]['recall']:.2f}" for r in rows)
            lines.append(f"| {topic['topic_id']} {topic.get('name', '')[:28]} | {cells} |")
        lines += ["", "> 这不是可对外报的 Recall：must 集来自候选池，含 GNN 类噪声，且未冻结。"]
        out.write_text("\n".join(lines), encoding="utf-8")
        print(f"\n报告已写：{out}")


if __name__ == "__main__":
    main()

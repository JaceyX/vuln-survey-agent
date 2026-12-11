"""跑 20 个主题的评测：Recall@k / MRR / 引用核验。

    python scripts/eval_goldenset.py --topics goldenset --out data/outputs/eval.md

goldenset 里每条 JSON：
{
  "topic_id": "T01",
  "name": "LLM-based vulnerability detection",
  "must_cite": ["arxiv:2401.00001", "doi:10.1145/xxx"],
  "note": "标注口径：近五年、检测类，不含修复"
}
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.pipeline import run
from review_agent.retrieval import Retriever


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--out", default=str(config.OUTPUTS / "eval.md"))
    ap.add_argument("--no-pipeline", action="store_true", help="只跑检索评测，省模型调用")
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--mode", default="hybrid", help="hybrid | sparse | dense")
    ap.add_argument("--rerank", default="", help="精排模型，如 fastembed:BAAI/bge-reranker-base")
    ap.add_argument("--rerank-pool", type=int, default=40)
    ap.add_argument("--chunk-pool", type=int, default=2000, help="片段级候选深度，论文级约等于 chunk_pool/5 篇")
    ap.add_argument("--agg", default="max", choices=["max", "top3"], help="论文分数聚合方式")
    ap.add_argument("--facets", default="", help="只评这些 facet_id（一行一个），用于清洗后的子集")
    ap.add_argument("--no-paper-fuse", action="store_true", help="关掉论文级 BM25 融合（复现旧基线用）")
    args = ap.parse_args()

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    if not topics:
        sys.exit(f"{args.topics} 里没有 *.json，先放 20 个主题再跑")

    # 标注单位是 facet：只评 must_cite 非空的 facet，空 facet 直接跳过（不是 0 分）
    units = []
    for topic in topics:
        facets = [f for f in topic.get("facets", []) if f.get("must_cite")]
        if facets:
            for facet in facets:
                units.append((topic, facet))
        elif topic.get("must_cite"):
            units.append((topic, None))
    if not units:
        print(f"{args.topics} 里 {len(topics)} 个主题的 facets[*].must_cite 都还是空的。")
        print("先打开 goldenset/REVIEW.md 人工勾选，填完把 status 改成 frozen 再跑。")
        print("跳过评测退出（不产出任何数字，避免把 0 当成真实指标）。")
        return
    print(f"评测 {len(units)} 个 facet（来自 {len({t['topic_id'] for t, _ in units})} 个主题）")
    if args.facets:
        keep = {ln.strip() for ln in open(args.facets, encoding="utf-8") if ln.strip()}
        units = [(t, f) for t, f in units if f and f["facet_id"] in keep]
        print(f"按 --facets 过滤后 {len(units)} 个 facet")

    from review_agent.retrieval import get_reranker

    retriever = Retriever(reranker=get_reranker(args.rerank) if args.rerank else None)
    rows = []
    for topic, facet in units:
        query = facet["query"] if facet else topic["name"]
        must = facet["must_cite"] if facet else topic["must_cite"]
        unit = {
            "topic_id": f"{topic['topic_id']}/{facet['facet_id'].split('-')[-1]}" if facet else topic["topic_id"],
            "must_cite": must,
        }
        hits = retriever.search_papers(
            query, k=args.k, mode=args.mode,
            chunk_pool=args.chunk_pool,
            agg=args.agg,
            rerank_pool=args.rerank_pool if args.rerank else 0,
            paper_fuse=not args.no_paper_fuse,
        )
        retrieved = [h["paper_id"] for h in hits]
        topk_chunks = {h["chunk_id"] for h in hits}
        draft = ""
        issues: list[str] = []
        if not args.no_pipeline:
            res = run(query, retriever)
            draft = res["draft"]
            issues = [i["type"] for i in (res.get("review") or {}).get("issues", [])]
        # 存在性按整库判（见 Retriever.all_chunk_ids）；top20 只用来算"引用落没落在本次检索里"
        row = metrics.evaluate_topic(unit, retrieved, draft, retriever.all_chunk_ids)
        cited = metrics.CITE_RE.findall(draft)
        if cited:
            grounded = sum(1 for c in cited if c in topk_chunks) / len(cited)
            row["grounded_rate"] = round(grounded, 4)
            row["cited"] = len(cited)
        row["issues"] = issues
        rows.append(row)

    report = metrics.aggregate(rows)
    grounded = [r["grounded_rate"] for r in rows if r.get("cited")]
    report["citation_grounded_rate"] = round(sum(grounded) / len(grounded), 4) if grounded else None
    report["topics_no_citations"] = sum(1 for r in rows if "no_citations" in r.get("issues", []))
    report["topics_degraded"] = sum(1 for r in rows if r.get("issues"))
    lines = [
        "# 评测报告",
        "",
        f"- 主题数：{report.get('topics', 0)}",
        f"- Recall@10：{report.get('recall@10')}",
        f"- Recall@20：{report.get('recall@20')}",
        f"- MRR：{report.get('mrr')}",
        f"- 引用核验通过率：{report.get('citation_pass_rate')}",
        f"- 引用落在本次检索 top-k 内的比例：{report.get('citation_grounded_rate')}",
        f"- 整篇没挂引用的 facet 数：{report.get('topics_no_citations')}（审稿未通过：{report.get('topics_degraded')}）",
        "",
        "| 主题 | Recall@10 | Recall@20 | MRR | 引用通过率 |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['topic_id']} | {row['recall@10']} | {row['recall@20']} | {row['mrr']} | {row['citations']['pass_rate']} |"
        )
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"报告：{args.out}")


if __name__ == "__main__":
    main()

"""论文级精排：对 top-50 用 cross-encoder 重排，看能不能把卡在 21–50 名的 must 抬进 20 名。

动机来自归因表：9 个零召回 facet 的 18 条 must 里有 9 条排在 21–50 名，不是语料缺失。
早先的片段级精排是 −0.25，但那是拿"正文中段 300 词窗口 + 600 字符截断"去判，
判的是片段像不像 query，不是论文对不对题。这一版换成论文级：query 对 title+abstract，
候选只取 50 篇，输出只取 20。

    set RA_INDEX_NAME=bge_small & RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/ablation_paperrerank.py [--topics goldenset] [--candidates 50]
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
from review_agent.retrieval import Retriever, tokenize


def build_reranker(model_name: str):
    from fastembed.rerank.cross_encoder import TextCrossEncoder

    enc = TextCrossEncoder(model_name, threads=8)

    def score(query: str, docs: list[str]) -> list[float]:
        return [float(s) for s in enc.rerank(query, docs, batch_size=4)]

    return score


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset")
    ap.add_argument("--candidates", type=int, default=50)
    ap.add_argument("--model", default="BAAI/bge-reranker-base")
    ap.add_argument("--chunk-pool", type=int, default=2000)
    ap.add_argument("--paper-pool", type=int, default=100,
                    help="论文级融合深度，必须与主口径一致（100）；跟着 --candidates 走会把融合截短，基线被压低")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    units = [f for t in topics for f in t.get("facets", []) if f.get("must_cite")]
    retriever = Retriever()
    score = build_reranker(args.model)

    rows = []
    t_start = time.time()
    for i, facet in enumerate(units, 1):
        hits = retriever.search_papers(facet["query"], k=args.candidates, mode="hybrid",
                                       chunk_pool=args.chunk_pool, paper_pool=max(args.paper_pool, args.candidates))
        base = [h["paper_id"] for h in hits]
        # 论文级文本：标题 + 摘要前 1500 字符（cross-encoder 内部还有 512 token 上限，
        # 但对于"整篇在不在讲这个"这个判断，标题+摘要开头已经比正文中段可靠）
        docs = []
        for h in hits:
            meta = retriever.paper_meta_by_id.get(h["paper_id"], {})
            text = meta.get("title") or h.get("title", "")
            abstract = meta.get("abstract") or ""
            docs.append(f"{text}. {abstract[:1500]}")
        scores = score(facet["query"], docs)
        reranked = [pid for pid, _ in sorted(zip(base, scores), key=lambda kv: -kv[1])]

        row = {"facet": facet["facet_id"], "must": facet["must_cite"]}
        for tag, order in (("base", base[:20]), ("rerank", reranked[:20])):
            row[f"{tag}@10"] = metrics.recall_at_k(order, facet["must_cite"], 10)
            row[f"{tag}@20"] = metrics.recall_at_k(order, facet["must_cite"], 20)
            row[f"{tag}_mrr"] = metrics.mrr(order, facet["must_cite"])
        # 关心的是"base 在 21–50 名里有 must、精排能不能抬进来"
        row["lifted"] = row["rerank@20"] > row["base@20"]
        row["dropped"] = row["rerank@20"] < row["base@20"]
        rows.append(row)
        if i % 10 == 0 or i == len(units):
            print(f"  {i}/{len(units)}")

    n = len(rows)

    def mean(tag: str, key: str) -> float:
        return round(sum(r[f"{tag}{key}"] for r in rows) / n, 4)

    summary = {
        "facets": n,
        "base": {"recall@10": mean("base", "@10"), "recall@20": mean("base", "@20"),
                 "mrr": round(sum(r["base_mrr"] for r in rows) / n, 4), "zero": sum(1 for r in rows if r["base@20"] == 0)},
        "rerank": {"recall@10": mean("rerank", "@10"), "recall@20": mean("rerank", "@20"),
                   "mrr": round(sum(r["rerank_mrr"] for r in rows) / n, 4),
                   "zero": sum(1 for r in rows if r["rerank@20"] == 0)},
        "lifted": sum(1 for r in rows if r["lifted"]),
        "dropped": sum(1 for r in rows if r["dropped"]),
        "seconds": round(time.time() - t_start, 1),
    }
    out = Path(args.out or (config.OUTPUTS / ("ablation_paperrerank" + ("" if args.topics == "goldenset" else "_v2") + ".md")))
    lines = [
        f"# 论文级精排（{args.topics}，{n} 个 facet，候选 {args.candidates}）",
        "",
        "| 口径 | Recall@10 | Recall@20 | MRR | @20 零召回 |",
        "|---|---|---|---|---|",
        f"| 基线（hybrid + 论文级融合） | {summary['base']['recall@10']} | {summary['base']['recall@20']} | {summary['base']['mrr']} | {summary['base']['zero']} |",
        f"| **+ 论文级 cross-encoder 重排 top-{args.candidates}** | {summary['rerank']['recall@10']} | {summary['rerank']['recall@20']} | {summary['rerank']['mrr']} | {summary['rerank']['zero']} |",
        "",
        f"- 抬进 top-20：{summary['lifted']} 个 facet；被挤出去：{summary['dropped']} 个",
        f"- 耗时 {summary['seconds']} s（{args.candidates} 候选 × {n} facet，CPU）",
        "",
        "| facet | base@20 | rerank@20 | base MRR | rerank MRR |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        if r["lifted"] or r["dropped"]:
            lines.append(f"| {r['facet']} | {r['base@20']} | {r['rerank@20']} | {r['base_mrr']} | {r['rerank_mrr']} |")
    out.write_text("\n".join(lines), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"报告：{out}")


if __name__ == "__main__":
    main()

"""多查询融合：同一个子问题，两种人工措辞各检索一遍，RRF 合并。

    set RA_INDEX_NAME=bge_small & RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/ablation_multiquery.py

动机很直接：查询式 v1 → v2 是 7 涨 6 跌、42 不动——说明两种措辞各自会踩坏不同的 facet。
如果"踩坏"的原因是措辞把某些论文排到 20 名之外，那么在**不选版本**的前提下把两路结果
融合，应该同时拿到两边的正收益。如果融合不比任何单版好，那结论就是另一种：
这些 facet 靠改措辞救不回来（问题在语料/粒度，不在问法）。

融合用 RRF（只吃排名），与检索层其它融合保持同一套口径，不引入新参数。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever, rrf

KS = (10, 20)


def papers(hits: list[dict]) -> list[str]:
    return [h["paper_id"] for h in hits]


def load_pairs(src_v1: str, src_v2: str) -> list[dict]:
    v1 = {f["facet_id"]: f for t in metrics.load_goldenset(config.ROOT / src_v1) for f in t.get("facets", [])}
    v2 = {f["facet_id"]: f for t in metrics.load_goldenset(config.ROOT / src_v2) for f in t.get("facets", [])}
    out = []
    for fid, f1 in v1.items():
        f2 = v2.get(fid)
        if not f1.get("must_cite") or not f2:
            continue
        out.append({"facet_id": fid, "q1": f1["query"], "q2": f2["query"], "must": list(f1["must_cite"])})
    return sorted(out, key=lambda x: x["facet_id"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--v1", default="goldenset")
    ap.add_argument("--v2", default="goldenset_v2")
    ap.add_argument("--k", type=int, default=20)
    ap.add_argument("--chunk-pool", type=int, default=2000)
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 个（调试用）")
    ap.add_argument("--out", default=str(config.OUTPUTS / "ablation_multiquery.md"))
    args = ap.parse_args()

    pairs = load_pairs(args.v1, args.v2)
    if args.limit:
        pairs = pairs[: args.limit]
    print(f"{len(pairs)} 个 facet，两版措辞各检索一遍再融合")

    retriever = Retriever()
    rows = []
    for i, item in enumerate(pairs, 1):
        runs = {}
        for tag, query in (("v1", item["q1"]), ("v2", item["q2"])):
            runs[tag] = papers(retriever.search_papers(
                query, k=args.k, mode="hybrid", chunk_pool=args.chunk_pool, paper_fuse=True))
        fused = sorted(rrf([runs["v1"], runs["v2"]]).items(), key=lambda kv: -kv[1])
        runs["fused_both"] = [pid for pid, _ in fused[: args.k]]
        row = {"facet": item["facet_id"]}
        for tag in ("v1", "v2", "fused_both"):
            for k in (1, 5, *KS):
                row[f"{tag}@{k}"] = metrics.recall_at_k(runs[tag], item["must"], k)
            row[f"{tag}_mrr"] = metrics.mrr(runs[tag], item["must"])
        # 只有"任一路能召回、另一路没有"的 facet 才可能体现融合价值，单独计数
        row["only_v1"] = row["v1@20"] > 0 and row["v2@20"] == 0
        row["only_v2"] = row["v2@20"] > 0 and row["v1@20"] == 0
        rows.append(row)
        if i % 10 == 0 or i == len(pairs):
            print(f"  {i}/{len(pairs)}")

    def mean(tag: str, key: str) -> float:
        return round(sum(r[f"{tag}{key}"] for r in rows) / len(rows), 4)

    summary = {}
    for tag in ("v1", "v2", "fused_both"):
        summary[tag] = {
            "recall@10": mean(tag, "@10"),
            "recall@20": mean(tag, "@20"),
            "mrr": round(sum(r[f"{tag}_mrr"] for r in rows) / len(rows), 4),
            "zero_recall": sum(1 for r in rows if r[f"{tag}@20"] == 0),
        }
    special = [r for r in rows if r["only_v1"] or r["only_v2"]]
    # 基准取两路里更强的那一路：融合要证明自己"不比最好的单路差"才有意义，
    # 拿较弱的那一路当基准会把"丢掉了强路的命中"算成平手。
    best = {r["facet"]: max(r["v1@20"], r["v2@20"]) for r in rows}
    fusion_wins = [r["facet"] for r in rows if r["fused_both@20"] > best[r["facet"]]]
    fusion_loses = [r["facet"] for r in rows if r["fused_both@20"] < best[r["facet"]]]
    # 作弊上界：假装事先知道每个 facet 哪版措辞更好，逐条取 max。
    # 融合拿到的收益距这条线还有多远，就是"问法这一层"还能榨出多少的全部余量。
    oracle = {k: round(sum(max(r[f"v1{s}"], r[f"v2{s}"]) for r in rows) / len(rows), 4)
              for k, s in (("@10", "@10"), ("@20", "@20"))}
    oracle["mrr"] = round(sum(max(r["v1_mrr"], r["v2_mrr"]) for r in rows) / len(rows), 4)
    same_as_v2 = sum(1 for r in rows if r["fused_both@20"] == r["v2@20"])

    lines = [
        "# 多查询融合（v1 + v2 两版措辞）",
        "",
        f"- {len(rows)} 个 facet，各自用 v1 / v2 查询跑 hybrid + 论文级融合（chunk_pool {args.chunk_pool}），再用 RRF 合并两路论文排名取 top-20",
        "- 目的：不选版本、也不调参，看两种人工措辞能不能互补",
        "",
        "| 口径 | Recall@10 | Recall@20 | MRR | @20 零召回 |",
        "|---|---|---|---|---|",
    ]
    for tag, label in (("v1", "v1 单路"), ("v2", "v2 单路"), ("fused_both", "**两路 RRF 融合**")):
        s = summary[tag]
        lines.append(f"| {label} | {s['recall@10']} | {s['recall@20']} | {s['mrr']} | {s['zero_recall']} |")
    lines.append(f"| （作弊上界）逐 facet 取两路最优 | {oracle['@10']} | {oracle['@20']} | {oracle['mrr']} | — |")
    lines += [
        "",
        f"- 基准取两路中更强的一路：融合超过它 {len(fusion_wins)} 个 facet，低于它 {len(fusion_loses)} 个",
        f"- 融合在 {same_as_v2}/{len(rows)} 个 facet 上与 v2 单路同分 —— 它并没有「自动挑出更好的那版」，只是偶尔被 v1 拉一把",
        f"- 互补 facet（一路召回、另一路为 0）：{len(special)} 个 —— 这些是融合唯一能拿到净收益的地方",
        f"- 相对 v2 的净收益 {round(summary['fused_both']['recall@20'] - summary['v2']['recall@20'], 4)}（@20），距作弊上界的 {round(oracle['@20'] - summary['v2']['recall@20'], 4)} 只拿到约 "
        f"{round((summary['fused_both']['recall@20'] - summary['v2']['recall@20']) / max(oracle['@20'] - summary['v2']['recall@20'], 1e-9) * 100)}%",
        "",
    ]
    if fusion_loses:
        lines += ["融合相对更强单路丢分的地方：" + "、".join(fusion_loses), ""]
    if special:
        lines += ["| facet | v1@20 | v2@20 | 融合@20 |", "|---|---|---|---|"]
        for r in special:
            lines.append(f"| {r['facet']} | {r['v1@20']} | {r['v2@20']} | {r['fused_both@20']} |")

    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(
        json.dumps({"summary": summary, "fusion_wins": fusion_wins, "fusion_loses": fusion_loses, "rows": rows},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"summary": summary, "fusion_wins": fusion_wins, "fusion_loses": fusion_loses},
                     ensure_ascii=False, indent=2))
    print(f"报告：{args.out}")


if __name__ == "__main__":
    main()

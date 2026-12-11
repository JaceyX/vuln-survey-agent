"""消融实验：逐个关掉组件，看指标掉多少。

三组，成本差很多，分开跑：

1. `collapse`（离线，秒级）——结果级的去重/聚合值不值。
   三档对照，同一批 55 个 facet、同一份索引：
     raw       片段级 top-20 原样用（同一篇论文的相邻片段可以占多个位置）
     collapsed 按论文聚合、保留首次出现顺序（去重，但不叠论文级 BM25）
     fused     聚合 + 论文级 BM25 融合（当前主结果）
   关键在 raw：**位置是有限的**。不聚合时 20 个槽位里有几个被同一篇论文的相邻片段占掉，
   就是去重这一步的收益。注意不能先用 dedupe_ids 再算 recall——那等于偷偷去重了。

2. `rerank`（要 cross-encoder，慢）——精排值不值。
   同一批 facet，rerank_pool=0 vs 40，记 gain 与耗时，算每小时买多少 Recall@20。

3. `review`（要真实 LLM，最慢）——审稿回环值不值。
   只跑第一轮（plan → read → synthesize → write），**不做 review 回炉**，
   直接统计这批草稿的"整篇无引用数 / 无效引用数"。对比 v3 全量（回炉后 0 / 0），
   差值就是 reviewer 的贡献。必须用真实模型跑，MockLLM 的草稿引用天然合法，测不出东西。

用法：
  python scripts/ablation.py --mode collapse
  python scripts/ablation.py --mode rerank --facets 6
  python scripts/ablation.py --mode review --facets 10      # 需 RA_LLM_*
"""
from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import llm, metrics
from review_agent.pipeline import plan_queries, read_parallel, synthesize, write_review, Trace
from review_agent.retrieval import Retriever, get_reranker


def load_units(goldenset: Path) -> list[tuple[dict, dict]]:
    units = []
    for topic in metrics.load_goldenset(goldenset):
        for facet in topic.get("facets", []):
            if facet.get("must_cite"):
                units.append((topic, facet))
    return units


def pick(units: list[tuple[dict, dict]], n: int) -> list[tuple[dict, dict]]:
    """跨主题均匀取样，别让 6 个 facet 全落在同一个主题里。"""
    if n <= 0 or n >= len(units):
        return units
    step = len(units) / n
    return [units[int(i * step)] for i in range(n)]


def _recall_pos(retrieved_paper_ids: list[str], must: list[str], k: int) -> float:
    """按位置算 recall：不去重。第 k 名之后的论文不算命中。"""
    top = set(retrieved_paper_ids[:k])
    return sum(1 for pid in must if pid in top) / len(must) if must else 0.0


def _mrr_pos(retrieved_paper_ids: list[str], must: list[str]) -> float:
    must_set = set(must)
    for i, pid in enumerate(retrieved_paper_ids, start=1):
        if pid in must_set:
            return 1.0 / i
    return 0.0


def run_collapse(retriever: Retriever, units: list[tuple[dict, dict]], out: Path) -> None:
    rows = []
    t0 = time.time()
    for topic, facet in units:
        q = facet["query"]
        must = facet["must_cite"]

        raw = retriever.search(q, mode="hybrid", k=20)
        raw_ids = [h["paper_id"] for h in raw]
        distinct = len(set(raw_ids))
        dup_slots = 20 - distinct

        no_fuse = retriever.search_papers(q, k=20, mode="hybrid", chunk_pool=2000, paper_fuse=False)
        fused = retriever.search_papers(q, k=20, mode="hybrid", chunk_pool=2000, paper_fuse=True)

        rows.append({
            "facet": facet["facet_id"],
            "raw_r10": _recall_pos(raw_ids, must, 10),
            "raw_r20": _recall_pos(raw_ids, must, 20),
            "raw_mrr": _mrr_pos(raw_ids, must),
            "distinct": distinct,
            "dup_slots": dup_slots,
            "nofuse_r20": metrics.recall_at_k([h["paper_id"] for h in no_fuse], must, 20),
            "fused_r20": metrics.recall_at_k([h["paper_id"] for h in fused], must, 20),
        })

    n = len(rows)

    def avg(key):
        return round(sum(r[key] for r in rows) / n, 4)

    report = {
        "facets": n,
        "raw": {"r10": avg("raw_r10"), "r20": avg("raw_r20"), "mrr": avg("raw_mrr")},
        "collapsed_nofuse": {"r20": avg("nofuse_r20")},
        "fused": {"r20": avg("fused_r20")},
        "dup_slots_avg": round(st.mean(r["dup_slots"] for r in rows), 2),
        "dup_slots_median": st.median(r["dup_slots"] for r in rows),
        "facets_all_dup": sum(1 for r in rows if r["dup_slots"] > 0),
        "seconds": round(time.time() - t0, 1),
    }

    lines = [
        "# 消融一：结果级去重 / 论文级聚合",
        "",
        f"55 个 facet，同一份 `bge_small` 索引，chunk_pool 2000，top-20。耗时 {report['seconds']} 秒。",
        "",
        "| 配置 | Recall@10 | Recall@20 | MRR |",
        "|---|---|---|---|",
        f"| raw：片段级 top-20 原样用（不去重） | {report['raw']['r10']} | {report['raw']['r20']} | {report['raw']['mrr']} |",
        f"| collapsed：按论文去重（不叠论文级 BM25） | — | {report['collapsed_nofuse']['r20']} | — |",
        f"| fused：去重 + 论文级 BM25 融合（主结果） | — | {report['fused']['r20']} | — |",
        "",
        "## 去重这一步到底在干什么",
        "",
        f"片段级 top-20 平均只有 **{20 - report['dup_slots_avg']:.2f} 篇不同论文**，"
        f"即 **{report['dup_slots_avg']:.2f} 个槽位被同一篇论文的相邻片段占掉**（中位数 {report['dup_slots_median']:g}）。",
        f"55 个 facet 里有 **{report['facets_all_dup']} 个**存在槽位被占。",
        "",
        f"去重后 @20 从 {report['raw']['r20']} 提到 {report['collapsed_nofuse']['r20']}"
        f"（{report['collapsed_nofuse']['r20'] - report['raw']['r20']:+.4f}），"
        f"再叠论文级 BM25 到 {report['fused']['r20']}（{report['fused']['r20'] - report['raw']['r20']:+.4f}）。",
        "",
        "**怎么读**：raw 不是「更差的模型」，是「20 个位置被同一篇论文的 3 个片段吃掉」的必然结果。"
        "这一步零成本、零延迟，纯粹是排序单位的修正。",
        "",
        "## 逐 facet",
        "",
        "| facet | raw@20 | 去重@20 | 融合@20 | 不同论文数 | 被占槽位 |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['facet']} | {r['raw_r20']:.3f} | {r['nofuse_r20']:.3f} | {r['fused_r20']:.3f} "
            f"| {r['distinct']} | {r['dup_slots']} |"
        )
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "per_facet"}, ensure_ascii=False, indent=2))
    print(f"report -> {out}")


def run_rerank(units: list[tuple[dict, dict]], out: Path, pool: int = 40) -> None:
    """精排要挂在 Retriever 上（search_papers 用的是 self.reranker），所以这里单建一个带精排的实例。"""
    reranker = get_reranker("fastembed:BAAI/bge-reranker-base")
    plain = Retriever()
    ranked = Retriever(reranker=reranker)
    rows = []
    for topic, facet in units:
        q, must = facet["query"], facet["must_cite"]
        base = plain.search_papers(q, k=20, mode="hybrid", chunk_pool=2000, paper_fuse=True)
        t0 = time.time()
        rr = ranked.search_papers(
            q, k=20, mode="hybrid", chunk_pool=2000, paper_fuse=True, rerank_pool=pool
        )
        elapsed = time.time() - t0
        rows.append({
            "facet": facet["facet_id"],
            "base": metrics.recall_at_k([h["paper_id"] for h in base], must, 20),
            "rerank": metrics.recall_at_k([h["paper_id"] for h in rr], must, 20),
            "sec": elapsed,
        })
    n = len(rows)
    b = sum(r["base"] for r in rows) / n
    a = sum(r["rerank"] for r in rows) / n
    sec = sum(r["sec"] for r in rows)
    lines = [
        "# 消融二：cross-encoder 精排",
        "",
        f"{n} 个 facet（跨主题均匀取样），bge-reranker-base，候选池 {pool}，top-20。",
        "",
        "| 配置 | Recall@20 |", "|---|---|",
        f"| 不精排（主结果） | {b:.4f} |",
        f"| 精排 pool={pool} | {a:.4f} |",
        "",
        f"增益 **{a - b:+.4f}**，总耗时 {sec:.0f} 秒（{sec / n:.1f} 秒/facet）。",
        f"按 55 个 facet 外推约 {sec / n * 55 / 60:.1f} 分钟换 {a - b:+.3f}。",
        "",
        "| facet | 不精排 | 精排 | 耗时(s) |", "|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['facet']} | {r['base']:.3f} | {r['rerank']:.3f} | {r['sec']:.1f} |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"facets": n, "base": round(b, 4), "rerank": round(a, 4),
                      "gain": round(a - b, 4), "sec_per_facet": round(sec / n, 1)}, ensure_ascii=False, indent=2))
    print(f"report -> {out}")


def run_review(retriever: Retriever, units: list[tuple[dict, dict]], out: Path) -> None:
    """只跑首轮，不进审稿回环。统计首轮草稿的引用状况——reviewer 的贡献就是这里的差值。"""
    if not llm.is_online():
        sys.exit("review 消融必须用真实模型：先设 RA_LLM_BASE_URL / RA_LLM_MODEL / RA_LLM_API_KEY")

    rows = []
    for i, (topic, facet) in enumerate(units, 1):
        q = facet["query"]
        trace = Trace()
        queries = plan_queries(q, trace)
        readings = read_parallel(queries, retriever, trace)
        syn = synthesize(readings, trace)
        draft = write_review(q, syn, trace)["draft"]
        cited = metrics.CITE_RE.findall(draft)
        valid = retriever.all_chunk_ids
        invalid = [c for c in cited if c not in valid]
        missing_conflict = bool(syn.get("conflicts")) and "冲突" not in draft
        rows.append({
            "facet": facet["facet_id"],
            "citations": len(cited),
            "invalid": len(invalid),
            "no_citations": len(cited) == 0,
            "conflicts": len(syn.get("conflicts", [])),
            "missing_conflict": missing_conflict,
            "chars": len(draft),
            "tokens": trace.tokens,
        })
        print(f"[{i}/{len(units)}] {facet['facet_id']}: cites={len(cited)} invalid={len(invalid)} "
              f"conflict={len(syn.get('conflicts', []))} miss={missing_conflict}", flush=True)

    n = len(rows)
    no_cite = sum(1 for r in rows if r["no_citations"])
    inv = sum(1 for r in rows if r["invalid"])
    miss = sum(1 for r in rows if r["missing_conflict"])
    lines = [
        "# 消融三：去掉审稿回环（只跑首轮）",
        "",
        f"{n} 个 facet，DeepSeek 真实模型，不做 review、不回炉。",
        "",
        "| 指标 | 首轮（无 reviewer） | v3 全量（有 reviewer） |",
        "|---|---|---|",
        f"| 整篇无引用 facet | {no_cite} / {n} | 0 / 55 |",
        f"| 存在无效引用的 facet | {inv} / {n} | 0 / 55 |",
        f"| 冲突未呈现 facet | {miss} / {n} | 0 / 55 |",
        "",
        "| facet | 引用数 | 无效 | 冲突数 | 冲突未呈现 | 字数 | token |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['facet']} | {r['citations']} | {r['invalid']} | {r['conflicts']} "
                     f"| {'是' if r['missing_conflict'] else '否'} | {r['chars']} | {r['tokens']} |")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"facets": n, "no_citations": no_cite, "with_invalid": inv,
                      "missing_conflict": miss}, ensure_ascii=False, indent=2))
    print(f"report -> {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="collapse", choices=["collapse", "rerank", "review"])
    ap.add_argument("--topics", default=str(config.ROOT / "goldenset"))
    ap.add_argument("--facets", type=int, default=0, help="只跑前 n 个（跨主题均匀取样）；0 = 全量")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    units = load_units(Path(args.topics))
    picked = pick(units, args.facets)
    print(f"{args.mode}: {len(picked)} facet(s)")

    retriever = Retriever()
    out = Path(args.out) if args.out else config.OUTPUTS / f"ablation_{args.mode}.md"
    if args.mode == "collapse":
        run_collapse(retriever, picked, out)
    elif args.mode == "rerank":
        run_rerank(picked, out)
    else:
        run_review(retriever, picked, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
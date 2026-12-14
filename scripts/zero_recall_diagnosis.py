"""零召回归因：把"问的概念和摘要写的对象对不上"这句话换成可核对的计数。

对每个 @20 零召回的 facet，逐条追它的 must 论文，问四个问题：
1. 这篇论文在语料里吗？（不在 = 采集问题，检索再强也没用）
2. 有全文还是只有摘要？（只有摘要 = 证据粒度问题）
3. 在本次查询的完整排名里排第几？（21–50 名 = 差一口气，100 名之外 = 真的不像）
4. 查询词有多少落在这篇论文的标题+摘要里？（覆盖率 0 = 词表根本不重叠）

    set RA_INDEX_NAME=bge_small & RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/zero_recall_diagnosis.py [--topics goldenset_v2] [--depth 200]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever, tokenize

STOP = set("the a an of for and or to in on with by from is are be as at into via using based".split())


def content_words(text: str) -> set[str]:
    return {t for t in tokenize(text) if len(t) > 2 and t not in STOP}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--topics", default="goldenset_v2")
    ap.add_argument("--depth", type=int, default=200, help="名次追踪深度")
    ap.add_argument("--chunk-pool", type=int, default=2000)
    ap.add_argument("--out", default=str(config.OUTPUTS / "zero_recall.md"))
    args = ap.parse_args()

    topics = metrics.load_goldenset(config.ROOT / args.topics)
    units = []
    for t in topics:
        for f in t.get("facets", []):
            if f.get("must_cite"):
                units.append(f)
    retriever = Retriever()

    # 每篇论文有没有摘要之外的片段：用来区分"只有摘要"和"有全文"
    fulltext = Counter()
    for rec in retriever.records:
        cid = rec.get("chunk_id", "")
        pid, _, rest = cid.partition("#")
        if pid and rest and not rest.startswith("abstract"):
            fulltext[pid] += 1

    rows, zero = [], []
    for facet in units:
        hits = retriever.search_papers(facet["query"], k=args.depth, mode="hybrid",
                                       chunk_pool=args.chunk_pool, paper_pool=args.depth)
        order = [h["paper_id"] for h in hits]
        r20 = metrics.recall_at_k(order, facet["must_cite"], 20)
        if r20 > 0:
            continue
        zero.append(facet["facet_id"])
        q_words = content_words(facet["query"])
        for pid in facet["must_cite"]:
            meta = retriever.paper_meta_by_id.get(pid, {})
            text = f"{meta.get('title', '')} {meta.get('abstract', '')}"
            p_words = content_words(text)
            rank = order.index(pid) + 1 if pid in order else None
            if not meta:
                bucket = "未收录"
            elif rank is None:
                bucket = "进不了前 %d" % args.depth
            elif rank <= 50:
                bucket = "21–50 名"
            elif rank <= 100:
                bucket = "51–100 名"
            else:
                bucket = "101+ 名"
            rows.append({
                "facet": facet["facet_id"],
                "query": facet["query"],
                "paper": pid,
                "title": (meta.get("title") or "")[:90],
                "in_corpus": bool(meta),
                "fulltext_chunks": fulltext.get(pid, 0),
                "rank": rank,
                "bucket": bucket,
                "query_word_cover": round(len(q_words & p_words) / len(q_words), 3) if q_words else None,
                "sample_unmatched": sorted(q_words - p_words)[:6],
            })
        print(f"  {facet['facet_id']}: {len(facet['must_cite'])} must 已归因")

    buckets = Counter(r["bucket"] for r in rows)
    cover0 = sum(1 for r in rows if (r["query_word_cover"] or 0) == 0)
    lines = [
        f"# 零召回归因（{args.topics}，深度 {args.depth}）",
        "",
        f"- 零召回 facet：**{len(zero)}** 个，共 {len(rows)} 条 must 论文",
        f"- 归因分布：" + "、".join(f"{k} {v} 篇" for k, v in buckets.most_common()),
        f"- 查询词与该论文标题+摘要**零重叠**：{cover0}/{len(rows)} 篇（词表对不上，BM25 与向量都很难救）",
        "",
        "| facet | must 论文 | 在语料 | 全文片段数 | 本次名次 | 归因 | 查询词覆盖 | 未被覆盖的词 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            f"| {r['facet']} | {r['title']} | {'✅' if r['in_corpus'] else '❌'} | {r['fulltext_chunks']} | "
            f"{r['rank'] if r['rank'] else '—'} | {r['bucket']} | {r['query_word_cover']} | {', '.join(r['sample_unmatched'])} |"
        )
    lines += [
        "",
        "怎么读这张表：**未收录**说明必须扩大采集或换检索源；**进不了前 200** + 查询词覆盖低，说明问法和论文用词是两套语言，"
        "改措辞能救一部分（v2 已救回 3 个）；**21–50 名**才是真正「差一口气」的，值得动排序。",
    ]
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(
        json.dumps({"topics": args.topics, "depth": args.depth, "zero_facets": zero,
                    "buckets": dict(buckets), "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"零召回 {len(zero)} 个 facet；归因 {dict(buckets)}；报告 {args.out}")


if __name__ == "__main__":
    main()

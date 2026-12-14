"""Milvus 分支的第一次实跑：把本地 bge_small 索引灌进 milvus-lite，比对检索结果。

    pip install pymilvus milvus-lite
    set RA_MILVUS_URI=milvus_smoke.db
    set RA_INDEX_NAME=bge_small & set RA_EMBED_MODEL=fastembed:BAAI/bge-small-en-v1.5
    python scripts/milvus_smoke.py --facets 10

为什么不是"再写一遍接口"：LocalStore 与 MilvusStore 同接口，代码早就在，
但从没在真库上跑过——这类"写了没跑"的分支，第一次跑一定会掉一层皮
（字段长度、metric 差异、ORM API 版本），必须拿同一批向量 + 同一批查询对拍。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.store import LocalStore, MilvusStore


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--collection", default="vuln_review_chunks")
    ap.add_argument("--batch", type=int, default=2000)
    ap.add_argument("--facets", type=int, default=10)
    ap.add_argument("--rebuild", action="store_true")
    ap.add_argument("--out", default=str(config.OUTPUTS / "milvus_smoke.md"))
    args = ap.parse_args()

    local = LocalStore(config.INDEX_NAME).load()
    dim = int(local.vectors.shape[1])
    print(f"本地索引 {len(local.records)} 条，dim={dim}")

    store = MilvusStore(collection=args.collection, dim=dim)
    if args.rebuild:
        try:
            store.utility.drop_collection(args.collection)
            print("已删除旧 collection")
        except Exception as exc:  # noqa: BLE001
            print(f"删旧 collection 跳过：{exc}")
        store.collection = None

    fresh = not store.utility.has_collection(args.collection)
    store.load()
    if fresh:
        t = 0
        for start in range(0, len(local.records), args.batch):
            sl = slice(start, start + args.batch)
            recs = local.records[sl]
            vecs = local.vectors[sl]
            cols = [
                [r["chunk_id"] for r in recs],
                [r["paper_id"] for r in recs],
                [r["section"] for r in recs],
                [r["text"][:60000] for r in recs],
                [int(r.get("year") or 0) for r in recs],
                [bool(r.get("is_survey", False)) for r in recs],
                [v.tolist() for v in vecs],
            ]
            store.collection.insert(cols)
            t += len(recs)
            print(f"  插入 {t}/{len(local.records)}", flush=True)
        store.collection.flush()
        store.collection.load()
        print("插入完成")
    else:
        print("复用已有 collection")

    topics = metrics.load_goldenset(config.ROOT / "goldenset")
    units = [(tp, f) for tp in topics for f in tp.get("facets", []) if f.get("must_cite")][: args.facets]
    from review_agent.embed import get_embedder

    embedder = get_embedder(config.EMBED_MODEL)
    rows, overlaps = [], []
    for i, (topic, facet) in enumerate(units, 1):
        vec = embedder.encode([facet["query"]])[0]
        a = local.search(vec, k=20)
        b = store.search(vec, k=20)
        ids_a, ids_b = [h["chunk_id"] for h in a], [h["chunk_id"] for h in b]
        inter = len(set(ids_a) & set(ids_b))
        overlaps.append(inter / 20)
        rows.append({
            "facet": facet["facet_id"],
            "recall@20_local": metrics.recall_at_k([h["paper_id"] for h in a], facet["must_cite"], 20),
            "recall@20_milvus": metrics.recall_at_k([h["paper_id"] for h in b], facet["must_cite"], 20),
            "overlap@20": round(inter / 20, 4),
        })
        print(f"[{i}/{len(units)}] {rows[-1]}")

    def mean(key: str) -> float:
        return round(sum(r[key] for r in rows) / len(rows), 4)

    summary = {
        "chunks": len(local.records),
        "dim": dim,
        "facets": len(rows),
        "mean_overlap@20": round(sum(overlaps) / len(overlaps), 4),
        "recall@20_local": mean("recall@20_local"),
        "recall@20_milvus": mean("recall@20_milvus"),
    }
    lines = [
        "# Milvus 分支实跑",
        "",
        f"- milvus-lite（`{config.MILVUS_URI}`），collection `{args.collection}`，{summary['chunks']} 条 × dim {dim}",
        f"- HNSW + COSINE，ef=64，top-20；与 LocalStore（暴力内积）在 {len(rows)} 个 facet 上对拍",
        "",
        "| 指标 | 值 |",
        "|---|---|",
        f"| 两边 top-20 的 chunk 重合率（均值） | {summary['mean_overlap@20']} |",
        f"| Recall@20 LocalStore | {summary['recall@20_local']} |",
        f"| Recall@20 Milvus | {summary['recall@20_milvus']} |",
        "",
        "重合率不到 1.0 是预期的：HNSW 是近似检索，暴力内积是精确检索，同一批向量排序会有出入。",
        "关键看 Recall@20 没有系统性下降——那才说明索引层没写错。",
        "",
        "| facet | Local | Milvus | 重合 |",
        "|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['facet']} | {r['recall@20_local']} | {r['recall@20_milvus']} | {r['overlap@20']} |")
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    Path(args.out).with_suffix(".json").write_text(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"报告：{args.out}")


if __name__ == "__main__":
    main()

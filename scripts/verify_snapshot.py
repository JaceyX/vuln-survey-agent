"""只用快照复算指标：不需要语料、索引、向量库、任何模型。

    python scripts/verify_snapshot.py

它把 data/outputs/snapshot_top20.json 里存好的 top-20 名次重新算一遍 Recall@k / MRR，
和文件里的 expect 对齐后打印。这一步的意义是把"0.591 是不是真的"变成一个
克隆下来 3 秒内可以自己验证的事实，而不是一句写在 README 里的话。

同时做三项完整性检查：
- 每个 must_cite 都能在 papers 里查到标题（没有悬空 id）
- retrieved 没有重复 id（论文级去重真的做了）
- 逐 facet 存的 recall@k / mrr 与按名次重算的结果一致（防止手改过数字）
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from review_agent import metrics

KS = (1, 5, 10, 20)
TOL = 1e-9


def check(snapshot: dict, tol: float = TOL) -> tuple[list[str], dict]:
    """返回（问题列表，重算后的聚合值）。纯函数，方便单测直接喂构造好的快照。"""
    problems: list[str] = []
    rows = []
    for facet in snapshot.get("facets", []):
        fid = facet.get("facet_id", "?")
        retrieved = facet.get("retrieved", [])
        must = facet.get("must_cite", [])
        if len(retrieved) != len(set(retrieved)):
            problems.append(f"{fid}: retrieved 里有重复 paper_id（去重没做）")
        for pid in must:
            if pid not in snapshot.get("papers", {}):
                problems.append(f"{fid}: must 论文 {pid} 不在 papers 里")
        for k in KS:
            want = facet.get(f"recall@{k}")
            got = metrics.recall_at_k(retrieved, must, k)
            if want is not None and abs(got - want) > tol:
                problems.append(f"{fid}: recall@{k} 存的是 {want}，重算是 {got}")
        want_mrr = facet.get("mrr")
        got_mrr = metrics.mrr(retrieved, must)
        if want_mrr is not None and abs(got_mrr - want_mrr) > tol:
            problems.append(f"{fid}: mrr 存的是 {want_mrr}，重算是 {got_mrr}")
        rows.append({
            "topic_id": fid,
            "recall@10": metrics.recall_at_k(retrieved, must, 10),
            "recall@20": metrics.recall_at_k(retrieved, must, 20),
            "mrr": got_mrr,
            "citations": {"total": 0, "pass_rate": None},
        })
    agg = metrics.aggregate(rows) if rows else {}
    expect = snapshot.get("expect", {})
    for key in ("facets", "recall@10", "recall@20", "mrr"):
        if key not in expect:
            continue
        want, got = expect[key], agg.get(key if key != "facets" else "topics")
        if want is None or got is None:
            continue
        if abs(want - got) > tol:
            problems.append(f"聚合 {key}: expect 写的是 {want}，重算是 {got}")
    return problems, agg


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot", default="data/outputs/snapshot_top20.json")
    ap.add_argument("--verbose", action="store_true", help="逐 facet 打印")
    args = ap.parse_args()

    path = Path(args.snapshot)
    if not path.exists():
        sys.exit(f"没有 {path}；先在完整环境里跑 scripts/export_snapshot.py")
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    meta = snapshot.get("meta", {})
    problems, agg = check(snapshot)

    print(f"快照：{path}（{meta.get('generated')}，commit {meta.get('commit')}）")
    print(f"口径：{meta.get('mode')} + chunk_pool={meta.get('chunk_pool')}，top-{meta.get('k')}，"
          f"论文级融合={meta.get('paper_fuse')}，索引={meta.get('index')}")
    print(f"规模：{meta.get('corpus_papers')} 篇语料 → {meta.get('chunks')} 个片段")
    print()
    print(f"facet 数      {agg.get('topics')}")
    print(f"Recall@10     {agg.get('recall@10')}")
    print(f"Recall@20     {agg.get('recall@20')}")
    print(f"MRR           {agg.get('mrr')}")

    if args.verbose:
        print()
        for facet in snapshot["facets"]:
            print(f"{facet['facet_id']:<10} R@10={facet['recall@10']:.4f} "
                  f"R@20={facet['recall@20']:.4f} MRR={facet['mrr']:.4f}  {facet['query'][:60]}")

    print()
    if problems:
        print(f"校验失败，{len(problems)} 处不一致：")
        for line in problems[:30]:
            print("  -", line)
        sys.exit(1)
    print("校验通过：逐 facet 名次、去重、must 覆盖、聚合值四项全对。")


if __name__ == "__main__":
    main()

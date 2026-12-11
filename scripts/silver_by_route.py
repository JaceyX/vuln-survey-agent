"""silver 集上的分路线拆解：哪种路线最难召回，用于决定下一步补什么。"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from review_agent import metrics
from review_agent.retrieval import Retriever, get_reranker

root = config.ROOT / "goldenset_silver"
topics = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("T*.json"))]
retriever = Retriever(reranker=get_reranker("fastembed:BAAI/bge-reranker-base"))

rows = []
for topic in topics:
    for facet in topic.get("facets", []):
        if not facet.get("must_cite"):
            continue
        hits = retriever.search_papers(facet["query"], k=20, mode="hybrid", rerank_pool=40)
        ids = [h["paper_id"] for h in hits]
        rows.append({
            "route": facet["route"],
            "r10": metrics.recall_at_k(ids, facet["must_cite"], 10),
            "r20": metrics.recall_at_k(ids, facet["must_cite"], 20),
        })

by_route = defaultdict(list)
for r in rows:
    by_route[r["route"]].append(r)

print(f"| 路线 | facet 数 | Recall@10 | Recall@20 |")
print("|---|---|---|---|")
for route, items in sorted(by_route.items(), key=lambda kv: -len(kv[1])):
    n = len(items)
    print(f"| {route} | {n} | {sum(i['r10'] for i in items)/n:.2f} | {sum(i['r20'] for i in items)/n:.2f} |")
print(f"\n合计 {len(rows)} 个 facet")

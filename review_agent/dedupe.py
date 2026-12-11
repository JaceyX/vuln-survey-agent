"""去重：arxiv_id / doi / 归一化标题三键任一相同即合并。

合并原则：保留字段最全的一条为 canonical，其余 id 记入 sources 列表，
这样"同一篇论文被算三条证据"这种指标虚高不会发生。
"""
from __future__ import annotations

import re
from typing import Iterable

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_title(title: str) -> str:
    return _NON_ALNUM.sub(" ", (title or "").lower()).strip()


def _keys(paper: dict) -> set[str]:
    keys: set[str] = set()
    if paper.get("arxiv_id"):
        # 版本号不算新 id：2405.001v2 与 2405.001 是同一篇
        aid = re.sub(r"v\d+$", "", str(paper["arxiv_id"]).lower().strip())
        keys.add("arxiv:" + aid)
    if paper.get("doi"):
        doi = str(paper["doi"]).lower().replace("https://doi.org/", "")
        keys.add("doi:" + doi)
    title = normalize_title(paper.get("title", ""))
    if len(title) > 12:
        keys.add("title:" + title)
    return keys


def _score(paper: dict) -> int:
    """信息完整度打分，决定谁当 canonical。"""
    fields = ("title", "abstract", "fulltext", "year", "doi", "arxiv_id", "venue")
    return sum(1 for f in fields if paper.get(f)) * 10 + len(paper.get("authors") or [])


def dedupe(papers: Iterable[dict]) -> tuple[list[dict], dict]:
    papers = list(papers)
    total_in = len(papers)
    buckets: list[dict] = []          # {"keys": set, "paper": dict}
    merged = 0
    for paper in papers:
        keys = _keys(paper)
        hit = None
        for bucket in buckets:
            if keys & bucket["keys"]:
                hit = bucket
                break
        if hit is None:
            paper.setdefault("sources", [])
            src = paper.get("source")
            if src and src not in paper["sources"]:
                paper["sources"].append(src)
            buckets.append({"keys": set(keys), "paper": paper})
            continue

        merged += 1
        bucket_paper = hit["paper"]
        hit["keys"] |= keys
        keep_new = _score(paper) > _score(bucket_paper)
        canon, other = (paper, bucket_paper) if keep_new else (bucket_paper, paper)
        for field, value in other.items():
            if field in ("sources", "source"):
                continue
            if not canon.get(field) and value:
                canon[field] = value
        sources = set(canon.get("sources") or [])
        for src in (other.get("sources") or []) + [other.get("source")]:
            if src:
                sources.add(src)
        canon["sources"] = sorted(sources)
        if keep_new:
            hit["paper"] = canon

    out = [b["paper"] for b in buckets]
    stats = {
        "input": total_in,
        "output": len(out),
        "merged": merged,
        "dedupe_rate": round(merged / total_in, 4) if total_in else 0.0,
    }
    return out, stats

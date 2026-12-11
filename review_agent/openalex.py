"""OpenAlex 采集：拿元数据与被引数，用于挖"关键论文"和构建引文关系。

免费额度友好：加 mailto 进 polite pool（policy 里写）。无 key。
"""
from __future__ import annotations

import time

import requests

API = "https://api.openalex.org/works"
MAILTO = "xjc202603@outlook.com"


def _to_paper(work: dict) -> dict:
    doi = (work.get("doi") or "").replace("https://doi.org/", "")
    abstract = work.get("abstract_inverted_index")
    abs_text = ""
    if abstract:
        # OpenAlex 用倒排索引存摘要，这里还原成正常文本
        positions: list[tuple[int, str]] = []
        for word, idxs in abstract.items():
            positions.extend((i, word) for i in idxs)
        abs_text = " ".join(w for _, w in sorted(positions))
    return {
        "paper_id": "doi:" + doi if doi else "openalex:" + str(work.get("id", "")).rsplit("/", 1)[-1],
        "doi": doi or None,
        "title": work.get("title") or "",
        "abstract": abs_text,
        "authors": [
            a.get("author", {}).get("display_name", "")
            for a in (work.get("authorships") or [])
        ],
        "published": work.get("publication_date") or "",
        "year": work.get("publication_year"),
        "venue": (work.get("primary_location") or {}).get("source", {}).get("display_name")
        if (work.get("primary_location") or {}).get("source")
        else None,
        "cited_by_count": work.get("cited_by_count", 0),
        "referenced_works": [r.rsplit("/", 1)[-1] for r in (work.get("referenced_works") or [])],
        "concepts": [c.get("display_name") for c in (work.get("concepts") or [])][:8],
        "source": "openalex",
    }


def search(
    query: str,
    max_results: int = 200,
    from_year: int = 2020,
    per_page: int = 100,
    sleep: float = 0.2,
) -> list[dict]:
    papers: list[dict] = []
    cursor = "*"
    while len(papers) < max_results:
        params = {
            "search": query,
            "filter": f"from_publication_date:{from_year}-01-01",
            "per-page": min(per_page, max_results - len(papers)),
            "cursor": cursor,
            "mailto": MAILTO,
        }
        resp = requests.get(API, params=params, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results") or []
        if not results:
            break
        papers.extend(_to_paper(w) for w in results)
        cursor = (data.get("meta") or {}).get("next_cursor")
        if not cursor:
            break
        time.sleep(sleep)
    return papers[:max_results]


def top_cited(papers: list[dict], n: int = 20) -> list[dict]:
    """按被引数取 Top-N，用于标注关键论文集时的候选池。"""
    return sorted(papers, key=lambda p: p.get("cited_by_count") or 0, reverse=True)[:n]

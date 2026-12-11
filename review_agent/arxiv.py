"""arXiv 采集：Atom feed 解析，只依赖 requests + 标准库 xml。

用法：
    papers = search("LLM vulnerability detection", max_results=100)
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET

import requests

API = "https://export.arxiv.org/api/query"
NS = {
    "a": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def _parse_entry(entry) -> dict:
    raw_id = entry.findtext("a:id", default="", namespaces=NS)
    arxiv_id = raw_id.rsplit("/abs/", 1)[-1]
    # 去掉版本号：1508.04627v2 与 1508.04627 是同一篇，否则去重会漏
    arxiv_id = re.sub(r"v\d+$", "", arxiv_id)
    pdf_url = ""
    for link in entry.findall("a:link", NS):
        if link.get("title") == "pdf":
            pdf_url = link.get("href", "")
    published = entry.findtext("a:published", default="", namespaces=NS)
    return {
        "paper_id": "arxiv:" + arxiv_id,
        "arxiv_id": arxiv_id,
        "title": " ".join((entry.findtext("a:title", default="", namespaces=NS) or "").split()),
        "abstract": " ".join((entry.findtext("a:summary", default="", namespaces=NS) or "").split()),
        "authors": [a.findtext("a:name", default="", namespaces=NS) for a in entry.findall("a:author", NS)],
        "published": published,
        "year": int(published[:4]) if published[:4].isdigit() else None,
        "categories": [c.get("term") for c in entry.findall("a:category", NS)],
        "pdf_url": pdf_url,
        "doi": entry.findtext("arxiv:doi", default="", namespaces=NS) or None,
        "source": "arxiv",
    }


def search(
    query: str,
    max_results: int = 100,
    page_size: int = 100,
    categories: str = "cs.CR",
    sleep: float = 3.0,
    sort_by: str = "relevance",
) -> list[dict]:
    """按关键词检索。categories 传空串表示不限分类；sort_by 可换 submittedDate 取新文章。"""
    papers: list[dict] = []
    start = 0
    while len(papers) < max_results:
        size = min(page_size, max_results - len(papers))
        search_query = f"all:{query}"
        if categories:
            search_query = f"cat:{categories} AND all:{query}"
        params = {
            "search_query": search_query,
            "start": start,
            "max_results": size,
            "sortBy": sort_by,
            "sortOrder": "descending",
        }
        resp = requests.get(API, params=params, timeout=60)
        resp.raise_for_status()
        root = ET.fromstring(resp.text)
        entries = root.findall("a:entry", NS)
        if not entries:
            break
        papers.extend(_parse_entry(e) for e in entries)
        start += len(entries)
        if len(entries) < size:
            break
        time.sleep(sleep)  # arXiv 明确要求 3s 间隔，不遵守会被封
    return papers[:max_results]
